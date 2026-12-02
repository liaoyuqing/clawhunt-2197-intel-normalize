"""Emit a machine-readable AC case matrix log (docs/checks/ac-cases.log).

Fields: AC, case_id, raw, fetched_at, expected, actual, source, result.
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from intel_normalize import normalize_date, normalize_publisher
from tests.test_dates import CASES as DATE_CASES
from tests.test_publishers import HIT_CASES as PUB_CASES


def fmt(value):
    return "None" if value is None else value.isoformat()


def main():
    total = 0
    passed = 0
    print("# Date case matrix (AC1: >=40 cases, all correct)")
    for cid, raw, meta, fetched, expected_date, expected_source in DATE_CASES:
        r = normalize_date(raw, meta, fetched)
        ok = (r.date == expected_date and r.source == expected_source)
        total += 1
        passed += 1 if ok else 0
        print(f"AC1|{cid}|raw={raw!r}|fetched={fetched}|expect={fmt(expected_date)}|"
              f"actual={fmt(r.date)}|source={r.source}|{'PASS' if ok else 'FAIL'}")
    print(f"# AC1 summary: {passed}/{total} date cases passed")
    print("# Publisher case matrix (deliverable: >=15 cases)")
    ptotal = 0
    ppassed = 0
    for cid, raw, source, expected in PUB_CASES:
        r = normalize_publisher(raw, source)
        ok = (r.canonical_name == expected and r.publisher_unverified is False)
        ptotal += 1
        ppassed += 1 if ok else 0
        print(f"PUB|{cid}|raw={raw!r}|expect={expected}|actual={r.canonical_name}|"
              f"unverified={r.publisher_unverified}|{'PASS' if ok else 'FAIL'}")
    print(f"# PUB summary: {ppassed}/{ptotal} publisher cases passed")
    print("# AC3: missing date -> None + need_manual_date, crawl date never used")
    for fetched in ["2026-11-10", "2026-01-05"]:
        r = normalize_date("no date", {}, fetched)
        ok = r.date is None and r.need_manual_date is True
        print(f"AC3|fetched={fetched}|actual_date={fmt(r.date)}|need_manual_date={r.need_manual_date}|"
              f"{'PASS' if ok else 'FAIL'}")
    if passed < 40 or ppassed < 15:
        raise SystemExit("AC matrix failed minimum counts")


if __name__ == "__main__":
    main()
