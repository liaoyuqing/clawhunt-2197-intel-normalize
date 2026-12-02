"""Unit tests for normalize_date. 45 explicit cases + helper checks."""
from __future__ import annotations

from datetime import date

import pytest

from intel_normalize import normalize_date


# (id, raw, page_meta, fetched_at, expected_date, expected_source)
CASES = [
    # A. full numeric dates in body
    ("A01", "2026-11-03", {}, "2026-12-01", date(2026, 11, 3), "body"),
    ("A02", "2026/11/03", {}, "2026-12-01", date(2026, 11, 3), "body"),
    ("A03", "2026.11.03", {}, "2026-12-01", date(2026, 11, 3), "body"),
    ("A04", "2026年11月3日", {}, "2026-12-01", date(2026, 11, 3), "body"),
    ("A05", "2025-01-01", {}, "2026-01-01", date(2025, 1, 1), "body"),
    ("A06", "2024-12-31", {}, "2025-01-01", date(2024, 12, 31), "body"),
    ("A07", "2023/07/09", {}, "2023-08-01", date(2023, 7, 9), "body"),
    ("A08", "2022.02.28", {}, "2022-03-01", date(2022, 2, 28), "body"),
    ("A09", "2026-1-5", {}, "2026-02-01", date(2026, 1, 5), "body"),
    ("A10", "根据通报，2021年6月1日发布", {}, "2021-07-01", date(2021, 6, 1), "body"),
    # B. Chinese numeral years
    ("B01", "二〇二六年十一月三日", {}, "2026-12-01", date(2026, 11, 3), "body"),
    ("B02", "二〇二五年十二月三十一日", {}, "2026-01-05", date(2025, 12, 31), "body"),
    ("B03", "二零二四年一月一日", {}, "2024-02-01", date(2024, 1, 1), "body"),
    ("B04", "一九九九年十二月三十一日", {}, "2000-01-05", date(1999, 12, 31), "body"),
    ("B05", "二〇二六年三月十五日", {}, "2026-04-01", date(2026, 3, 15), "body"),
    ("B06", "二〇二六年十月十日", {}, "2026-11-01", date(2026, 10, 10), "body"),
    ("B07", "二〇二六年二月二十日", {}, "2026-03-01", date(2026, 2, 20), "body"),
    ("B08", "二〇二六年六月三十日", {}, "2026-07-01", date(2026, 6, 30), "body"),
    # C. numeric month-day, missing year -> infer from fetched_at
    ("C01", "发布时间：11-03", {}, "2026-11-10", date(2026, 11, 3), "body"),
    ("C02", "发布时间：12-30", {}, "2026-01-05", date(2025, 12, 30), "body"),
    ("C03", "发布时间：11-20", {}, "2026-11-10", date(2025, 11, 20), "body"),
    ("C04", "01-01", {}, "2026-06-15", date(2026, 1, 1), "body"),
    ("C05", "12-31", {}, "2026-12-31", date(2026, 12, 31), "body"),
    ("C06", "10/05", {}, "2026-10-04", date(2025, 10, 5), "body"),
    ("C07", "07-04", {}, "2026-07-04", date(2026, 7, 4), "body"),
    ("C08", "08-15", {}, "2025-08-14", date(2024, 8, 15), "body"),
    # D. Chinese month-day, missing year
    ("D01", "十一月三日", {}, "2026-11-10", date(2026, 11, 3), "body"),
    ("D02", "十二月三十一日", {}, "2026-01-01", date(2025, 12, 31), "body"),
    ("D03", "十月十日", {}, "2026-10-05", date(2025, 10, 10), "body"),
    # E. page metadata
    ("E01", "", {"article:published_time": "2025-01-05T08:00:00"}, "2026-01-01", date(2025, 1, 5), "meta"),
    ("E02", "", {"PubDate": "Mon, 06 Oct 2025 09:00:00 GMT"}, "2026-01-01", date(2025, 10, 6), "meta"),
    ("E03", "", {"article:published_time": "2024-03-15"}, "2026-01-01", date(2024, 3, 15), "meta"),
    ("E04", "no date in body", {"PubDate": "2023-12-25"}, "2026-01-01", date(2023, 12, 25), "meta"),
    ("E05", "", {"article:published_time": "2022年8月8日"}, "2026-01-01", date(2022, 8, 8), "meta"),
    # F. date inside URL path
    ("F01", "", {"url": "https://portal.example.test/2024/03/15/news-1.html"}, "2026-01-01", date(2024, 3, 15), "url"),
    ("F02", "", {"url": "https://portal.example.test/2021/07/09/x"}, "2026-01-01", date(2021, 7, 9), "url"),
    ("F03", "", {"url": "https://portal.example.test/2023/12/31/a"}, "2026-01-01", date(2023, 12, 31), "url"),
    ("F04", "", {"canonical_url": "https://portal.example.test/2020/01/02/y"}, "2026-01-01", date(2020, 1, 2), "url"),
    ("F05", "", {"canonical_url": "https://portal.example.test/2026/11/03"}, "2026-12-01", date(2026, 11, 3), "url"),
    # G. missing -> need_manual_date (never crawl date)
    ("G01", "no date here", {}, "2026-11-10", None, "none"),
    ("G02", "", {}, "2026-11-10", None, "none"),
    ("G03", "仅有无年份的页码 第 3 页", {}, "2026-11-10", None, "none"),
    ("G04", None, None, None, None, "none"),
    # H. precedence body > meta > url
    ("H01", "2026-05-05", {"article:published_time": "2020-01-01"}, "2026-06-01", date(2026, 5, 5), "body"),
    ("H02", "no date", {"article:published_time": "2020-01-01", "url": "https://x.test/2019/02/02/a"}, "2026-06-01", date(2020, 1, 1), "meta"),
    ("H03", "", {"article:published_time": "", "PubDate": "Tue, 01 Jan 2019 00:00:00 GMT"}, "2026-06-01", date(2019, 1, 1), "meta"),
]


@pytest.mark.parametrize("cid,raw,meta,fetched,expected_date,expected_source", CASES, ids=[c[0] for c in CASES])
def test_normalize_date_cases(cid, raw, meta, fetched, expected_date, expected_source):
    result = normalize_date(raw, meta, fetched)
    assert result.date == expected_date, f"{cid}: expected {expected_date}, got {result.date}"
    assert result.source == expected_source, f"{cid}: expected source {expected_source}, got {result.source}"


def test_case_count_is_at_least_40():
    assert len(CASES) >= 40


@pytest.mark.parametrize("cid,raw,meta,fetched,expected_date,expected_source", CASES, ids=[c[0] for c in CASES])
def test_need_manual_date_flag(cid, raw, meta, fetched, expected_date, expected_source):
    result = normalize_date(raw, meta, fetched)
    if expected_date is None:
        assert result.need_manual_date is True
        assert result.date is None
    else:
        assert result.need_manual_date is False
        assert result.date is not None


@pytest.mark.parametrize("fetched", ["2026-11-10", "2026-01-05", "2025-03-01", "2024-12-31"])
def test_missing_date_never_uses_crawl_date(fetched):
    """When nothing is found the crawl date must NOT be substituted."""
    result = normalize_date("no real date", {}, fetched)
    assert result.date is None
    assert result.need_manual_date is True
    crawl = date.fromisoformat(fetched)
    assert result.date != crawl


def test_missing_year_inference_not_after_fetch():
    """Inferred year must never produce a date later than the crawl date."""
    for month, day, fetched in [
        (12, 30, date(2026, 1, 5)),
        (11, 20, date(2026, 11, 10)),
        (3, 1, date(2025, 2, 28)),
        (1, 1, date(2024, 6, 1)),
    ]:
        result = normalize_date(f"{month:02d}-{day:02d}", {}, fetched)
        assert result.date is not None
        assert result.date <= fetched


def test_three_tuple_unpacking():
    d, conf, src = normalize_date("2026-11-03", {}, "2026-12-01")
    assert d == date(2026, 11, 3)
    assert isinstance(conf, float)
    assert src == "body"


def test_meta_month_day_without_year_does_not_infer():
    """AC2 hardening: meta is an absolute timestamp; a bare month-day in meta
    must NOT be year-inferred (it should fall through to need_manual_date)."""
    r = normalize_date("", {"article:published_time": "11-03"}, "2026-11-10")
    assert r.date is None
    assert r.need_manual_date is True


def test_url_requires_full_ymd():
    """AC2 hardening: URL path must carry a full Y-M-D, never a bare month-day."""
    r = normalize_date("", {"url": "https://portal.example.test/11/03/a.html"}, "2026-11-10")
    assert r.date is None
    assert r.need_manual_date is True


# Chinese compound numerals: tens + ones must parse correctly (not "二十"->2).
@pytest.mark.parametrize("raw,expected", [
    ("十一月二十三日", date(2026, 11, 23)),
    ("十二月三十一日", date(2025, 12, 31)),
    ("十月十五日", date(2026, 10, 15)),
])
def test_chinese_compound_numerals(raw, expected):
    r = normalize_date(raw, {}, "2026-12-01")
    assert r.date == expected, f"{raw}: got {r.date}"


# Leap-year 02-29 edge cases:
# crawl 2024-06-01 (leap) -> 2024-02-29 valid; crawl 2025-06-01 -> falls back to 2024-02-29.
@pytest.mark.parametrize("fetched,expected", [
    ("2024-06-01", date(2024, 2, 29)),
    ("2025-06-01", date(2024, 2, 29)),
])
def test_leap_day_resolves_to_real_leap_year(fetched, expected):
    r = normalize_date("02-29", {}, fetched)
    assert r.date == expected
    assert r.date <= date.fromisoformat(fetched)


def test_leap_day_non_leap_fallback_marks_need_manual():
    """crawl 2023-06-01: 2023 and 2022 are both non-leap -> no such date,
    must return empty + need_manual_date (not a silent wrong date)."""
    r = normalize_date("02-29", {}, "2023-06-01")
    assert r.date is None
    assert r.need_manual_date is True