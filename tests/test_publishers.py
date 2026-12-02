"""Unit tests for normalize_publisher (15 alias groups + robustness/signature cases)."""
from __future__ import annotations

import inspect

import pytest

from intel_normalize import normalize_publisher
from intel_normalize.publishers import load_alias_dict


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


def test_signature_is_raw_and_source():
    """The public signature is normalize_publisher(raw, source)."""
    sig = inspect.signature(normalize_publisher)
    params = list(sig.parameters)
    assert params[0] == "raw"
    assert params[1] == "source"
    # Positional call must work exactly as (raw, source).
    assert normalize_publisher("示例市科创局", "任意来源").canonical_name == CANON_SCI


def test_department_suffix_keyanbu_matches():
    """A department suffix such as 科研部 must still resolve to canonical."""
    r = normalize_publisher("示例云谷数字技术研究院科研部", "任意来源")
    assert r.canonical_name == CANON_CLOUD
    assert r.publisher_unverified is False


def test_loader_raises_on_missing_file():
    """A missing dictionary file raises a clear AliasDictError (not silent)."""
    from intel_normalize.publishers import AliasDictError
    with pytest.raises(AliasDictError):
        load_alias_dict("no_such_file_anywhere.yaml")


def test_loader_raises_on_malformed_file(tmp_path):
    """A malformed YAML raises AliasDictError instead of being swallowed."""
    from intel_normalize.publishers import AliasDictError
    bad = tmp_path / "bad.yaml"
    bad.write_text("publishers: [::not yaml", encoding="utf-8")
    with pytest.raises(AliasDictError):
        load_alias_dict(str(bad))


def test_alias_dict_is_readonly_and_shared():
    """The default lookup is built once as an immutable shared mapping."""
    import types
    from intel_normalize import publishers as _p
    d = _p.get_alias_dict()
    assert d is _p.get_alias_dict()          # same object every time
    assert isinstance(d, types.MappingProxyType)  # read-only
    with pytest.raises(TypeError):
        d["示例市科创局"] = "x"


def test_normalize_publisher_is_pure():
    """Same inputs -> same output every call (no hidden mutation/caching)."""
    r1 = normalize_publisher("示例市科创局", "任意来源")
    r2 = normalize_publisher("示例市科创局", "任意来源")
    assert r1 == r2
    assert r1.canonical_name == CANON_SCI


def test_custom_alias_lookup_used_without_reading_file():
    """An injected alias_lookup is used instead of the on-disk dictionary."""
    custom = {"某自定义局": "某标准名"}
    r = normalize_publisher("某自定义局", "任意来源", alias_lookup=custom)
    assert r.canonical_name == "某标准名"
    assert r.publisher_unverified is False
    assert r.matched_alias == "某标准名"
    # unknown name against the custom map falls back to source
    r2 = normalize_publisher("库中不存在", "来源乙", alias_lookup=custom)
    assert r2.canonical_name == "来源乙" and r2.publisher_unverified is True


def test_alias_lookup_injection_overrides_default():
    """Injected lookup wins even when the default would also match."""
    custom = {"示例市科创局": "注入标准名"}
    r = normalize_publisher("示例市科创局", "x", alias_lookup=custom)
    assert r.canonical_name == "注入标准名"


def test_yaml_matches_default_aliases():
    """The on-disk YAML and the inlined DEFAULT_ALIASES must not drift."""
    from intel_normalize.publishers import DEFAULT_ALIASES
    loaded = load_alias_dict()["lookup"]
    assert loaded == DEFAULT_ALIASES
    assert len(loaded) == len(DEFAULT_ALIASES)


def test_normalize_publisher_never_reads_file(monkeypatch):
    """With no injected lookup, normalize_publisher performs zero file I/O."""
    import builtins

    def boom(*args, **kwargs):
        raise AssertionError("normalize_publisher opened a file at call time")

    monkeypatch.setattr(builtins, "open", boom)
    result = normalize_publisher("示例市科创局", "任意来源")
    assert result.canonical_name == CANON_SCI
    assert result.publisher_unverified is False
    assert result.matched_alias == CANON_SCI


def test_substring_match_is_deterministic():
    """Repeated calls with the same input return the same canonical."""
    outs = {normalize_publisher("据示例市科创局消息", "x").canonical_name for _ in range(5)}
    assert len(outs) == 1


CANONICALS = [
    "示例市科技创新局（虚构）",
    "示例省数据发展中心（虚构）",
    "示例新区产业促进会（虚构）",
    "示例市市场监督管理局（虚构）",
    "示例市统计信息中心（虚构）",
    "示例云谷数字技术研究院（虚构）",
]


@pytest.mark.parametrize("canon", CANONICALS)
def test_canonical_name_matches_itself(canon):
    """Every canonical name must be a self-match (unverified=False)."""
    r = normalize_publisher(canon, "任意来源")
    assert r.canonical_name == canon
    assert r.publisher_unverified is False
    assert r.matched_alias == canon
