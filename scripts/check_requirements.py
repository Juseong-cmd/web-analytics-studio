"""Confirm one traceability entry per baseline requirement."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "docs/requirements"
PATTERN = re.compile(r"^\| (REQ-[A-Z]+-\d{3}) \|", re.MULTILINE)
STATUS = {"Proposed", "Approved", "In Progress", "Implemented", "Verified", "Blocked", "Deferred"}


def ids(body):
    matches = PATTERN.findall(body)
    if not matches or len(set(matches)) != len(matches):
        raise SystemExit("Missing or duplicate requirement IDs")
    return set(matches)


def main():
    baseline = (ROOT / "baseline.md").read_text(encoding="utf-8")
    trace = (ROOT / "traceability.md").read_text(encoding="utf-8")
    baseline_ids, trace_ids = ids(baseline), ids(trace)
    if baseline_ids != trace_ids:
        raise SystemExit(f"Requirement mismatch: {sorted(baseline_ids ^ trace_ids)}")
    for line in trace.splitlines():
        if not line.startswith("| REQ-"):
            continue
        identifier, status, _, _, _, evidence = (item.strip() for item in line.strip("|").split("|"))
        if status not in STATUS or (status == "Verified" and evidence in {"", "—"}):
            raise SystemExit(f"Invalid traceability entry: {identifier}")
    print(f"{len(trace_ids)} requirements tracked")


if __name__ == "__main__":
    main()
