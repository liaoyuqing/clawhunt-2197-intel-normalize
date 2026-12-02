"""Publisher-name normalization against a YAML alias dictionary.

normalize_publisher(raw, source) -> PublisherResult

The YAML dictionary maps many written forms (short name, full name, name
with a department suffix) to one canonical name. On a hit the canonical name
is returned with publisher_unverified=False. On a miss the function falls back
to the supplied source name (never inventing a match) and marks
publisher_unverified=True so downstream can flag it for review.

All example names are fictional. This module is a pure library.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Mapping, NamedTuple, Optional

try:
    import yaml
except ImportError as exc:  # pragma: no cover - import guard
    raise RuntimeError("PyYAML is required for normalize_publisher") from exc

_ALIAS_PATH = Path(__file__).with_name("resources") / "publisher_aliases.yaml"

_DEPT_SUFFIXES = (
    "办公室", "综合处", "综合办公室", "宣传部", "新闻中心",
    "信息中心", "政务公开办公室", "政务公开办", "政策法规处",
    "发展规划处", "运行管理处", "秘书处", "科研部", "数据资源部",
    "信息处", "资源部", "部", "处",
)


class PublisherResult(NamedTuple):
    """Result of normalize_publisher."""

    canonical_name: str
    publisher_unverified: bool
    matched_alias: Optional[str]


def _norm(text: str) -> str:
    """NFKC-normalize, strip, and drop internal whitespace for matching."""
    if text is None:
        return ""
    t = unicodedata.normalize("NFKC", str(text)).strip()
    t = re.sub(r"\s+", "", t)
    return t


def _clean_display(text: str) -> str:
    """Trim outer whitespace; keep the original script for display."""
    if text is None:
        return ""
    return str(text).strip()


def load_alias_dict(path: Optional[Path] = None) -> dict:
    """Load a YAML alias dictionary into a normalized lookup map.

    Robustness: a missing or malformed dictionary file must NOT crash the
    caller. On any load error an empty lookup is returned, so
    normalize_publisher degrades gracefully to the source fallback with
    publisher_unverified=True instead of raising.
    """
    p = path or _ALIAS_PATH
    try:
        with open(p, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except (OSError, yaml.YAMLError):
        return {"lookup": {}, "canonicals": []}
    entries = data.get("publishers", data) or {}
    lookup = {}
    canonicals = []
    if isinstance(entries, list):
        for item in entries:
            canonical = _clean_display(item.get("canonical", ""))
            if not canonical:
                continue
            canonicals.append(canonical)
            lookup[_norm(canonical)] = canonical
            for alias in item.get("aliases", []) or []:
                lookup[_norm(alias)] = canonical
    elif isinstance(entries, Mapping):
        for alias, canonical in entries.items():
            canonical = _clean_display(canonical)
            canonicals.append(canonical)
            lookup[_norm(canonical)] = canonical
            lookup[_norm(alias)] = canonical
    return {"lookup": lookup, "canonicals": canonicals}


_DICT = load_alias_dict()


def _strip_dept(name: str):
    """Yield the name with a trailing department suffix removed (if any)."""
    for suffix in _DEPT_SUFFIXES:
        if name.endswith(suffix) and len(name) > len(suffix):
            yield name[: -len(suffix)]


def _match(name: str, lookup: Mapping[str, str]) -> Optional[str]:
    if not name:
        return None
    if name in lookup:
        return lookup[name]
    for base in _strip_dept(name):
        if base in lookup:
            return lookup[base]
    # Last resort: longest alias wholly contained in the written form (e.g.
    # "据示例市科创局消息"). Deterministic: longest match wins; ties are
    # resolved by canonical name so the result is stable across runs.
    best = None
    best_len = 0
    for alias, canonical in lookup.items():
        if alias and alias in name:
            if len(alias) > best_len or (len(alias) == best_len and best is not None and canonical < best):
                best = canonical
                best_len = len(alias)
    return best


def normalize_publisher(raw, source=None) -> PublisherResult:
    """Normalize a publisher name.

    Public signature is (raw, source), matching the specification.

    raw: name as written (may include a department suffix).
    source: source/publication name to fall back to on a miss.

    Returns PublisherResult(canonical_name, publisher_unverified, matched_alias).
    """
    lookup = _DICT["lookup"]
    raw_norm = _norm(raw)
    canonical = _match(raw_norm, lookup)
    if canonical is not None:
        return PublisherResult(canonical, False, canonical)
    fallback = _clean_display(source) or _clean_display(raw)
    return PublisherResult(fallback, True, None)
