"""Publication-date normalization.

normalize_date(raw, page_meta, fetched_at) -> DateResult

The result is a 3-tuple (date, confidence, source) that also exposes a
need_manual_date property which is True exactly when no date could be
determined. Callers must therefore never silently substitute the crawl date.

Resolution order:
1. body text (raw)
2. page metadata (article:published_time then PubDate)
3. a date embedded in the page URL (page_meta["url"] / ["canonical_url"])

When a date has no year (e.g. "发布时间：11-03"), the year is inferred from
fetched_at with one hard rule: the inferred date must never be later than
fetched_at. If that would happen, one year is subtracted.

This module is a pure library: no network, no filesystem, no globals mutated.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from email.utils import parsedate_to_datetime
from typing import Mapping, NamedTuple, Optional, Union

FetchedAt = Union[date, datetime, str, None]

CONF_BODY_FULL = 0.95
CONF_BODY_INFERRED = 0.70
CONF_META_FULL = 0.85
CONF_META_INFERRED = 0.65
CONF_URL_FULL = 0.80
CONF_URL_INFERRED = 0.60
CONF_NONE = 0.0

_CN_YEAR_DIGITS = {
    "〇": 0, "零": 0, "一": 1, "二": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}
_CN_NUM_CHARS = set(_CN_YEAR_DIGITS) | {"十"}

_RE_NUM_FULL = re.compile(
    r"(?<!\d)(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})\s*日?"
)
_RE_CN_FULL = re.compile(
    r"([〇零一二三四五六七八九]{2,4})\s*年\s*"
    r"([一二三四五六七八九十\d]{1,3})\s*月\s*"
    r"([一二三四五六七八九十\d]{1,3})\s*日"
)

_RE_NUM_MD = re.compile(r"(?<![\d])(\d{1,2})\s*[-/月]\s*(\d{1,2})\s*日?")
_RE_CN_MD = re.compile(
    r"([一二三四五六七八九十]{1,3})\s*月\s*([一二三四五六七八九十]{1,3})\s*日"
)

_RE_URL_YMD_SEP = re.compile(r"/(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[/?#]|$)")
_RE_URL_YMD_COMPACT = re.compile(r"/(\d{4})(\d{2})(\d{2})(?:[/?#]|$)")


class DateResult(NamedTuple):
    """Result of normalize_date.

    Unpacks as (date, confidence, source). need_manual_date is a derived
    property so the tuple stays a faithful 3-tuple.
    """

    date: Optional[date]
    confidence: float
    source: str

    @property
    def need_manual_date(self) -> bool:
        return self.date is None


def _cn_num(token: str) -> int:
    """Parse a Chinese numeral in the range used for months/days."""
    if token.isdigit():
        return int(token)
    if not token or any(ch not in _CN_NUM_CHARS for ch in token):
        raise ValueError("not a chinese numeral: %r" % (token,))
    if "十" in token:
        left, _, right = token.partition("十")
        tens = _CN_YEAR_DIGITS[left] if left else 1
        ones = _cn_num(right) if right else 0
        return tens * 10 + ones
    return int("".join(str(_CN_YEAR_DIGITS[ch]) for ch in token))


def _cn_year(token: str) -> int:
    if token.isdigit():
        return int(token)
    if any(ch not in _CN_YEAR_DIGITS for ch in token):
        raise ValueError("not a chinese year: %r" % (token,))
    return int("".join(str(_CN_YEAR_DIGITS[ch]) for ch in token))


def _try_date(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _coerce_fetched(fetched_at: FetchedAt) -> Optional[date]:
    """Return a date for fetched_at, or None when it cannot be read."""
    if fetched_at is None:
        return None
    if isinstance(fetched_at, datetime):
        return fetched_at.date()
    if isinstance(fetched_at, date):
        return fetched_at
    if isinstance(fetched_at, str):
        text = fetched_at.strip()
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
        if m:
            return _try_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return None


def _resolve_missing_year(month: int, day: int, fetched: Optional[date]) -> Optional[date]:
    """Infer a year for a month-day using fetched_at as the ceiling.

    The inferred date is guaranteed to be <= fetched. If fetched_at is
    unknown the year cannot be inferred and None is returned (never guess).

    Leap-year edge: an impossible month-day such as "02-29" is resolved by
    trying the crawl year, then the previous year. If neither is a leap year
    (e.g. crawl 2023-06-01 -> 2023 and 2022 are both non-leap) the date simply
    does not exist and None is returned. normalize_date then reports
    need_manual_date=True, so the caller is explicitly told to fix it rather
    than receiving a silent wrong date.
    """
    if fetched is None:
        return None
    candidate = _try_date(fetched.year, month, day)
    if candidate is not None and candidate <= fetched:
        return candidate
    return _try_date(fetched.year - 1, month, day)


def _extract_body(raw: Optional[str], fetched: Optional[date], allow_md: bool = True):
    """Extract a date from text.

    allow_md controls whether a bare month-day (which requires year inference
    from fetched_at) is permitted. Metadata/URL paths pass allow_md=False so
    they only accept an explicit, absolute date and never rely on inference.
    """
    if not raw or not isinstance(raw, str):
        return None, None
    m = _RE_NUM_FULL.search(raw)
    if m:
        d = _try_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d is not None:
            return d, CONF_BODY_FULL
    m = _RE_CN_FULL.search(raw)
    if m:
        try:
            d = _try_date(_cn_year(m.group(1)), _cn_num(m.group(2)), _cn_num(m.group(3)))
        except ValueError:
            d = None
        if d is not None:
            return d, CONF_BODY_FULL
    if allow_md:
        m = _RE_NUM_MD.search(raw)
        if m:
            d = _resolve_missing_year(int(m.group(1)), int(m.group(2)), fetched)
            if d is not None:
                return d, CONF_BODY_INFERRED
        m = _RE_CN_MD.search(raw)
        if m:
            try:
                d = _resolve_missing_year(_cn_num(m.group(1)), _cn_num(m.group(2)), fetched)
            except ValueError:
                d = None
            if d is not None:
                return d, CONF_BODY_INFERRED
    return None, None


def _extract_meta(page_meta: Optional[Mapping], fetched: Optional[date]):
    if not page_meta:
        return None, None
    for key in ("article:published_time", "PubDate"):
        raw_value = page_meta.get(key)
        if not raw_value or not isinstance(raw_value, str):
            continue
        value = raw_value.strip()
        # Meta values are absolute timestamps: do NOT infer a year (allow_md=False).
        d, conf = _extract_body(value, fetched, allow_md=False)
        if d is not None:
            return d, CONF_META_FULL
        try:
            dt = parsedate_to_datetime(value)
            if dt is not None:
                return dt.date(), CONF_META_FULL
        except (TypeError, ValueError):
            pass
    return None, None


def _extract_url(page_meta: Optional[Mapping], fetched: Optional[date]):
    if not page_meta:
        return None, None
    url = page_meta.get("url") or page_meta.get("canonical_url")
    if not url or not isinstance(url, str):
        return None, None
    m = _RE_URL_YMD_SEP.search(url) or _RE_URL_YMD_COMPACT.search(url)
    if m:
        d = _try_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d is not None:
            return d, CONF_URL_FULL
    return None, None


def normalize_date(raw, page_meta=None, fetched_at=None) -> DateResult:
    """Normalize a publication date.

    Returns (date, confidence, source) as a DateResult. When no date is found
    date is None and need_manual_date is True. The crawl date is never used
    as a substitute for a missing publication date.
    """
    fetched = _coerce_fetched(fetched_at)
    d, conf = _extract_body(raw, fetched)
    if d is not None:
        return DateResult(d, conf, "body")
    d, conf = _extract_meta(page_meta, fetched)
    if d is not None:
        return DateResult(d, conf, "meta")
    d, conf = _extract_url(page_meta, fetched)
    if d is not None:
        return DateResult(d, conf, "url")
    return DateResult(None, CONF_NONE, "none")
