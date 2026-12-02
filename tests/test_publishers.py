"""Unit tests for normalize_publisher. 17 cases."""
from __future__ import annotations

import pytest

from intel_normalize import normalize_publisher


CANON_SCI = "示例市科技创新局（虚构）"
CANON_DATA = "示例省数据发展中心（虚构）"
CANON_NEW = "示例新区产业促进会（虚构）"
CANON_MARKET = "示例市市场监督管理局（虚构）"
CANON_STAT = "示例市统计信息中心（虚构）"
CANON_CLOUD = "示例云谷数字技术研究院（虚构）"


# (id, raw, source, expected_canonical)
HIT_CASES = [
    ("P01", "示例市科创局", "任意来源", CANON_SCI),
    ("P02", "示例市科技创新局", "任意来源", CANON_SCI),
    ("P03", "示例市科学技术创新局", "任意来源", CANON_SCI),
    ("P04", "示例市科创局办公室", "任意来源", CANON_SCI),
    ("P05", "示例市科技创新局综合处", "任意来源", CANON_SCI),
    ("P06", "示例省数据中心", "任意来源", CANON_DATA),
    ("P07", "示例省数据发展中心数据资源部", "任意来源", CANON_DATA),
    ("P08", "示例新区产促会", "任意来源", CANON_NEW),
    ("P09", "示例新区产业促进会秘书处", "任意来源", CANON_NEW),
    ("P10", "示例市市场监管局", "任意来源", CANON_MARKET),
    ("P11", "示例市市场监督管理局办公室", "任意来源", CANON_MARKET),
    ("P12", "示例市统计中心", "任意来源", CANON_STAT),
    ("P13", "示例云谷研究院", "任意来源", CANON_CLOUD),
    ("P14", "示例云谷数字技术研究院科研部", "任意来源", CANON_CLOUD),
    ("P15", " 示例市科创局 ", "任意来源", CANON_SCI),
]


@pytest.mark.parametrize("cid,raw,source,expected", HIT_CASES, ids=[c[0] for c in HIT_CASES])
def test_alias_hit(cid, raw, source, expected):
    result = normalize_publisher(raw, source)
    assert result.canonical_name == expected, f"{cid}: got {result.canonical_name!r}"
    assert result.publisher_unverified is False
    assert result.matched_alias == expected


def test_alias_hit_count_at_least_15():
    assert len(HIT_CASES) >= 15


def test_miss_falls_back_to_source():
    result = normalize_publisher("某未知机构", "示例来源报")
    assert result.canonical_name == "示例来源报"
    assert result.publisher_unverified is True
    assert result.matched_alias is None


def test_miss_without_source_falls_back_to_raw():
    result = normalize_publisher("某未知机构")
    assert result.canonical_name == "某未知机构"
    assert result.publisher_unverified is True
    assert result.matched_alias is None


def test_miss_does_not_invent_canonical():
    result = normalize_publisher("完全无关的名字", "来源甲")
    assert result.canonical_name == "来源甲"
    assert result.publisher_unverified is True
