"""Emit a JSON envelope containing the exact engine CSV and its audit."""
import argparse
from pathlib import Path

from xauusd.data_pipeline.storage import json_bytes

from .adapter import prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("--dataset-version", required=True)
    parser.add_argument("--calendar-sha256", required=True)
    parser.add_argument("--frame", type=int, choices=(5, 15), default=15)
    args = parser.parse_args()
    try:
        handoff = prepare(
            args.dataset, expected_dataset_version=args.dataset_version,
            evidence=args.evidence.read_bytes(), source=args.source.read_bytes(),
            expected_calendar_sha256=args.calendar_sha256, frame=args.frame,
        )
    except (ValueError, KeyError, OSError) as error:
        parser.exit(1, f"{error}\n")
    print(json_bytes({"csv": handoff.csv_bytes.decode("ascii"), "audit": handoff.audit,
                      "audit_sha256": handoff.audit_sha256}).decode("ascii"))


if __name__ == "__main__":
    main()
