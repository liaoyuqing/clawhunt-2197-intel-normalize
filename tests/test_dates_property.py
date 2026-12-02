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
