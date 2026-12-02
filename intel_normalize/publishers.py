"""Publisher-name normalization against a YAML alias dictionary.

normalize_publisher(raw, source, alias_lookup=None) -> PublisherResult

The YAML dictionary maps many written forms (short name, full name, name
with a department suffix) to one canonical name. The canonical name itself is
also a self-match alias. On a hit the canonical name is returned with
publisher_unverified=False. On a miss the function falls back to the supplied
source name and marks publisher_unverified=True.

The default lookup is inlined as an immutable constant
(DEFAULT_ALIASES = types.MappingProxyType({...})), so module import performs no
file I/O and no deserialization; normalize_publisher reads a fixed, immutable
mapping with no filesystem access and no global mutation. The alias_lookup
argument lets callers inject their own mapping instead of the default, which
keeps the function pure and testable. load_alias_dict() is an explicit loader
for operators who want to swap the dictionary (it is not called at import
time); a missing or malformed dictionary file raises a clear AliasDictError
rather than being swallowed.

All example names are fictional. This module is a pure library.
"""

from __future__ import annotations

import re
import types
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


class AliasDictError(RuntimeError):
    """Raised when the alias dictionary cannot be loaded."""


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

    Every canonical name is registered as a self-match alias, so calling
    normalize_publisher with the canonical text returns it with
    publisher_unverified=False. Raises AliasDictError on a missing or
    malformed file instead of silently swallowing the failure.
    """
    p = Path(path) if path else _ALIAS_PATH
    try:
        with open(p, "r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except OSError as exc:
        raise AliasDictError(f"cannot read alias dictionary: {p} ({exc})") from exc
    except yaml.YAMLError as exc:
        raise AliasDictError(f"malformed alias dictionary: {p} ({exc})") from exc
    entries = data.get("publishers", data) or {}
    lookup = {}
    canonicals = []
    if isinstance(entries, list):
        for item in entries:
            canonical = _clean_display(item.get("canonical", ""))
            if not canonical:
                continue
            canonicals.append(canonical)
            lookup[_norm(canonical)] = canonical  # canonical is a self-match
            for alias in item.get("aliases", []) or []:
                lookup[_norm(alias)] = canonical
    elif isinstance(entries, Mapping):
        for alias, canonical in entries.items():
            canonical = _clean_display(canonical)
            canonicals.append(canonical)
            lookup[_norm(canonical)] = canonical
            lookup[_norm(alias)] = canonical
    return {"lookup": lookup, "canonicals": canonicals}


# Inlined immutable default lookup: the six fictional canonical names and every
# alias are expanded below as an explicit mapping. Module import therefore does
# NO file I/O and NO deserialization. load_alias_dict() stays available as an
# explicit loader for operators who want to swap the dictionary, but it is not
# called at import time.
DEFAULT_ALIASES: Mapping[str, str] = types.MappingProxyType(
    {
        _norm("示例市科技创新局（虚构）"): "示例市科技创新局（虚构）",
        _norm("示例市科创局"): "示例市科技创新局（虚构）",
        _norm("示例市科技创新局"): "示例市科技创新局（虚构）",
        _norm("示例市科学技术创新局"): "示例市科技创新局（虚构）",
        _norm("示例市科创局办公室"): "示例市科技创新局（虚构）",
        _norm("示例市科技创新局综合处"): "示例市科技创新局（虚构）",
        _norm("示例省数据发展中心（虚构）"): "示例省数据发展中心（虚构）",
        _norm("示例省数据中心"): "示例省数据发展中心（虚构）",
        _norm("示例省数据发展中心"): "示例省数据发展中心（虚构）",
        _norm("示例省数据发展中心数据资源部"): "示例省数据发展中心（虚构）",
        _norm("示例新区产业促进会（虚构）"): "示例新区产业促进会（虚构）",
        _norm("示例新区产促会"): "示例新区产业促进会（虚构）",
        _norm("示例新区产业促进会"): "示例新区产业促进会（虚构）",
        _norm("示例新区产业促进会秘书处"): "示例新区产业促进会（虚构）",
        _norm("示例市市场监督管理局（虚构）"): "示例市市场监督管理局（虚构）",
        _norm("示例市市场监管局"): "示例市市场监督管理局（虚构）",
        _norm("示例市市场监督管理局"): "示例市市场监督管理局（虚构）",
        _norm("示例市市场监督管理局办公室"): "示例市市场监督管理局（虚构）",
        _norm("示例市市场监管"): "示例市市场监督管理局（虚构）",
        _norm("示例市统计信息中心（虚构）"): "示例市统计信息中心（虚构）",
        _norm("示例市统计中心"): "示例市统计信息中心（虚构）",
        _norm("示例市统计信息中心"): "示例市统计信息中心（虚构）",
        _norm("示例市统计信息中心信息处"): "示例市统计信息中心（虚构）",
        _norm("示例云谷数字技术研究院（虚构）"): "示例云谷数字技术研究院（虚构）",
        _norm("示例云谷研究院"): "示例云谷数字技术研究院（虚构）",
        _norm("示例云谷数字技术研究院"): "示例云谷数字技术研究院（虚构）",
        _norm("示例云谷数字技术研究院科研部"): "示例云谷数字技术研究院（虚构）",
    }
)


def get_alias_dict() -> Mapping[str, str]:
    """Return the shared read-only inlined default alias lookup."""
    return DEFAULT_ALIASES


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
    # "据示例市科创局消息"). Deterministic: longest match wins; ties resolve
    # by canonical name so the result is stable across runs.
    best = None
    best_len = 0
    for alias, canonical in lookup.items():
        if alias and alias in name:
            if len(alias) > best_len or (len(alias) == best_len and best is not None and canonical < best):
                best = canonical
                best_len = len(alias)
    return best


def normalize_publisher(raw, source=None, alias_lookup=None) -> PublisherResult:
    """Normalize a publisher name.

    Public signature is (raw, source, alias_lookup); the first two match the
    specification. alias_lookup defaults to the read-only module lookup.

    raw: name as written (may include a department suffix).
    source: source/publication name to fall back to on a miss.
    alias_lookup: optional injected mapping; when given it is used instead of
        the default and no dictionary file is read.

    Returns PublisherResult(canonical_name, publisher_unverified, matched_alias).
    """
    lookup = DEFAULT_ALIASES if alias_lookup is None else alias_lookup
    raw_norm = _norm(raw)
    canonical = _match(raw_norm, lookup)
    if canonical is not None:
        return PublisherResult(canonical, False, canonical)
    fallback = _clean_display(source) or _clean_display(raw)
    return PublisherResult(fallback, True, None)
