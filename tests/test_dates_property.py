"""Property-based tests for year inference (AC2)."""
from __future__ import annotations

from datetime import date, timedelta

from hypothesis import given, settings, strategies as st

from intel_normalize import normalize_date


@settings(max_examples=500, deadline=None)
@given(
    day_offset=st.integers(min_value=0, max_value=3650),
    month=st.integers(min_value=1, max_value=12),
    day=st.integers(min_value=1, max_value=28),
)
def test_inferred_year_never_after_fetch(day_offset, month, day):
    """For any month-day and crawl date, inferred date <= crawl date."""
    fetched = date(2020, 1, 1) + timedelta(days=day_offset)
    raw = f"{month:02d}-{day:02d}"
    result = normalize_date(raw, {}, fetched.isoformat())
    if result.date is not None:
        assert result.date <= fetched, (raw, fetched, result.date)
        assert result.date.month == month
        assert result.date.day == day


@settings(max_examples=300, deadline=None)
@given(
    year=st.integers(min_value=1990, max_value=2030),
    month=st.integers(min_value=1, max_value=12),
    day=st.integers(min_value=1, max_value=28),
)
def test_full_date_roundtrip(year, month, day):
    raw = f"{year:04d}-{month:02d}-{day:02d}"
    result = normalize_date(raw, {}, "2030-12-31")
    assert result.date == date(year, month, day)
    assert result.source == "body"



@settings(max_examples=400, deadline=None)
@given(
    day_offset=st.integers(min_value=0, max_value=3650),
    month=st.integers(min_value=1, max_value=12),
    day=st.integers(min_value=1, max_value=31),
)
def test_any_month_day_inference_bounded_or_manual(day_offset, month, day):
    """For ANY month-day (incl. 02-29 and the 31st), the result is either a
    real date <= fetched, or None with need_manual_date=True."""
    fetched = date(2019, 1, 1) + timedelta(days=day_offset)
    raw = '%02d-%02d' % (month, day)
    r = normalize_date(raw, {}, fetched.isoformat())
    if r.date is not None:
        assert r.date <= fetched, (raw, fetched, r.date)
        assert (r.date.month, r.date.day) == (month, day)
    else:
        assert r.need_manual_date is True


@settings(max_examples=200, deadline=None)
@given(year=st.integers(min_value=2000, max_value=2030), month=st.integers(min_value=1, max_value=12))
def test_leap_day_never_invents_nonexistent_date(year, month):
    """Feb 29 must resolve only to an actual leap year, else need_manual_date."""
    r = normalize_date('02-29', {}, '%04d-06-01' % year)
    if r.date is not None:
        assert (r.date.month, r.date.day) == (2, 29)
        y = r.date.year
        assert (y % 4 == 0 and y % 100 != 0) or y % 400 == 0
