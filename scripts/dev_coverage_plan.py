"""PVA-01: metadata-only planning for independent Dev coverage evidence.

This never invokes MT5, reads price CSVs or supporting evidence artifacts, modifies
the acquisition plan, or grants authority. A fully mapped metadata inventory is
not qualified data and is not a COMPLETE acquisition.
"""

import argparse
import json
from pathlib import Path
import sys

from scripts.hdr2_evidence import clock_for, contains, digest, interval, unique_object
from scripts.mt5_history_export import DEV_START, DEV_END, jobs


def _require_reference(entry, artifacts):
    if not isinstance(entry, dict) or entry.get("evidence") not in artifacts:
        raise ValueError("Missing supporting metadata reference")


def inventory(evidence, *, chunk_minutes, kinds):
    """List the exact Dev job keys needing independent coverage or clock metadata."""
    if type(chunk_minutes) is not int or not 60 <= chunk_minutes <= 1440:
        raise ValueError("Dev chunk size must be 60–1440 integer minutes")
    if kinds not in (["m1"], ["tick"], ["m1", "tick"]):
        raise ValueError("Invalid Dev job kinds")
    if not isinstance(evidence, dict) or type(evidence.get("schema")) is not int or evidence["schema"] != 1:
        raise ValueError("Evidence schema is not 1")
    if not isinstance(evidence.get("identity"), dict) or not evidence["identity"]:
        raise ValueError("Evidence identity metadata missing")
    if not isinstance(evidence.get("revision"), str) or not evidence["revision"].strip():
        raise ValueError("Evidence revision missing")
    artifacts = evidence.get("artifacts")
    if not isinstance(artifacts, dict) or not all(
            digest(key) and isinstance(name, str) and name.strip()
            and "/" not in name and "\\" not in name and name not in {".", ".."}
            for key, name in artifacts.items()):
        raise ValueError("Invalid supporting artifact metadata")
    if len({name.casefold() for name in artifacts.values()}) != len(artifacts):
        raise ValueError("Duplicated artifact filename")
    coverage = evidence.get("coverage", {})
    if not isinstance(coverage, dict):
        raise ValueError("Invalid coverage metadata")
    plan = {"action": "acquire", "start": DEV_START.isoformat(), "end": DEV_END.isoformat(),
            "chunk_minutes": chunk_minutes, "kinds": kinds}
    work = list(jobs(plan))
    unexpected = set(coverage) - {key for key, *_ in work}
    if unexpected:
        raise ValueError("Coverage keys outside the exact Dev job inventory")
    for entry in coverage.values():
        _require_reference(entry, artifacts)
        if type(entry.get("row_count")) is not int or entry["row_count"] <= 0 or not digest(entry.get("sha256")):
            raise ValueError("Invalid independent coverage metadata extent")

    # Accept only metadata explicitly scoped to Dev. Do not silently clip other partitions.
    for field in ("clock", "closures"):
        entries = evidence.get(field, [])
        if not isinstance(entries, list):
            raise ValueError("Invalid interval metadata")
        previous = None
        for entry in entries:
            _require_reference(entry, artifacts)
            start, end = interval(entry)
            if not DEV_START <= start < end <= DEV_END:
                raise ValueError("Evidence interval outside Dev")
            if field == "clock":
                if previous is not None and start < previous:
                    raise ValueError("Overlapping or unsorted clock metadata")
                previous = end
                if entry.get("season") not in {"summer", "winter"}:
                    raise ValueError("Invalid clock season")
                for name in ("source_offset_minutes", "request_offset_minutes"):
                    if type(entry.get(name)) is not int or abs(entry[name]) > 14 * 60:
                        raise ValueError("Invalid clock offset metadata")
        if field == "clock" and entries and {e["season"] for e in entries} != {"summer", "winter"}:
            raise ValueError("Both historical clock seasons are required in metadata")

    missing_coverage, missing_clock, closures = [], [], []
    covered = 0
    for key, _, start, end in work:
        if any(contains(entry, start, end) for entry in evidence.get("closures", [])):
            if key in coverage:
                raise ValueError("Conflicting closure and observed coverage metadata")
            closures.append(key)
            continue
        if clock_for(evidence, start, end) is None:
            missing_clock.append(key)
        if key not in coverage:
            missing_coverage.append(key)
        else:
            covered += 1

    return {
        "status": "METADATA_GAPS" if missing_coverage or missing_clock else "METADATA_MAPPED_UNVERIFIED",
        "partition": "development", "window_utc": [plan["start"], plan["end"]],
        "chunk_minutes": chunk_minutes, "kinds": list(kinds), "jobs": len(work),
        "coverage_metadata_present": covered, "dated_closure_metadata": len(closures),
        "missing_coverage": missing_coverage, "missing_clock": missing_clock,
        "artifact_content_verified": False, "independence_verified": False, "qualified": False,
        "acquisition_performed": False, "authorization_granted": False,
    }


def _reject_constant(value):
    raise ValueError("Nonfinite JSON constant not allowed")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-metadata", type=Path, required=True,
                        help="Dev-only evidence JSON metadata, not market data or supporting artifacts")
    parser.add_argument("--chunk-minutes", type=int, required=True)
    parser.add_argument("--kinds", required=True, nargs="+", choices=("m1", "tick"))
    args = parser.parse_args(argv)
    try:
        if args.evidence_metadata.suffix.lower() != ".json":
            raise ValueError("Only explicit JSON metadata is supported")
        doc = json.loads(args.evidence_metadata.read_text(encoding="utf-8"),
                         object_pairs_hook=unique_object, parse_constant=_reject_constant)
        result = inventory(doc, chunk_minutes=args.chunk_minutes, kinds=args.kinds)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f"DITOLAK: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 3 if result["status"] == "METADATA_GAPS" else 0


if __name__ == "__main__":
    raise SystemExit(main())
