"""Reverse control: prove the assertions actually catch a wrong value.

This is NOT part of the test suite. It deliberately asserts an incorrect
expectation and verifies that an AssertionError is raised, demonstrating the
assertions are not vacuous.
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from intel_normalize import normalize_date, normalize_publisher


def check_wrong_fails(label, fn):
    try:
        fn()
    except AssertionError:
        print(f"[OK] {label}: incorrect expectation correctly raised AssertionError")
        return True
    raise SystemExit(f"[FAIL] {label}: incorrect expectation did NOT fail (test would be vacuous)")


def wrong_inferred_year():
    # Correct value is 2025-12-30 (crawl 2026-01-05). Assert the wrong year.
    r = normalize_date("发布时间：12-30", {}, "2026-01-05")
    assert r.date == date(2026, 12, 30), "should be 2025-12-30"


def wrong_missing_date():
    # Correct behavior is None + need_manual_date. Assert the crawl date.
    r = normalize_date("no date", {}, "2026-11-10")
    assert r.date == date(2026, 11, 10), "should be None"


def wrong_publisher():
    r = normalize_publisher("示例市科创局", "来源")
    assert r.canonical_name == "错误的规范名", "should be canonical sci bureau"


if __name__ == "__main__":
    ok1 = check_wrong_fails("inferred-year", wrong_inferred_year)
    ok2 = check_wrong_fails("missing-date-not-crawl", wrong_missing_date)
    ok3 = check_wrong_fails("publisher-alias", wrong_publisher)
    print(f"reverse-control: {sum([ok1, ok2, ok3])}/3 checks confirmed")
