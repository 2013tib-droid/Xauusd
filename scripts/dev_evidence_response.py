"""Reconcile private PVA-01 JSON metadata snapshots offline. No artifact access."""

import argparse
import json
from pathlib import Path
import sys

from scripts.dev_coverage_plan import _reject_constant, inventory, request_template
from scripts.hdr2_evidence import contains, interval, unique_object
from scripts.mt5_history_export import jobs


def _canonical(value):
    # Preserve JSON type distinctions (in particular True vs 1).
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _unchanged(old, new):
    if _canonical(old) != _canonical(new):
        raise ValueError("Request, identity, revision, plan or prior metadata changed")


def _check_intervals(before, after, field, windows):
    previous = {_canonical(entry) for entry in before.get(field, [])}
    current = {_canonical(entry) for entry in after.get(field, [])}
    if (not previous <= current or len(previous) != len(before.get(field, []))
            or len(current) != len(after.get(field, []))):
        raise ValueError(f"Removed or duplicate {field} metadata")
    boundaries = dict(windows)
    for entry in after.get(field, []):
        if _canonical(entry) in previous:
            continue
        start, end = interval(entry)
        if field == "closures":
            # New closures may group adjacent requested chunks, never portions.
            while start < end and start in boundaries:
                start = boundaries[start]
            if start != end:
                raise ValueError("Closure outside exact requested windows")
        elif not any(start <= a and b <= end for a, b in windows):
            raise ValueError(f"{field} does not cover a requested job")


def reconcile(baseline, worksheet, response):
    """Compare #141's full CLI output with a cumulative metadata snapshot."""
    for doc in (baseline, worksheet, response):
        _canonical(doc)
        if not isinstance(doc, dict):
            raise ValueError("Expected JSON objects")
    plan = {name: worksheet[name] for name in ("chunk_minutes", "kinds")}
    original = inventory(baseline, **plan)
    template = request_template(baseline, original)
    _unchanged({**original, "request_template": template}, worksheet)
    if set(response) != {"chunk_minutes", "kinds", "metadata"}:
        raise ValueError("Expected plan and metadata")
    _unchanged(plan, {name: response[name] for name in plan})
    updated = response["metadata"]
    if not isinstance(updated, dict):
        raise ValueError("Expected metadata object")
    for field in ("identity", "revision"):
        _unchanged(baseline[field], updated[field])
    result = inventory(updated, **plan)
    for field in ("artifacts", "coverage"):
        for key, value in baseline.get(field, {}).items():
            _unchanged(value, updated.get(field, {}).get(key))

    requested = set(original["missing_coverage"])
    if set(updated.get("coverage", {})) - set(baseline.get("coverage", {})) - requested:
        raise ValueError("Unexpected coverage key")
    start, end = original["window_utc"]
    work = list(jobs(dict(plan, action="acquire", start=start, end=end)))
    clock = set(original["missing_clock"])
    if set(result["missing_clock"]) - clock:
        raise ValueError("Previously mapped clock became ambiguous")
    for field, keys in (("closures", requested), ("clock", clock)):
        windows = {(a, b) for key, _, a, b in work if key in keys}
        _check_intervals(baseline, updated, field, windows)

    missing = set(result["missing_coverage"]) | set(result["missing_clock"])
    closed = [key for key, _, a, b in work if key in requested and
              any(contains(entry, a, b) for entry in updated.get("closures", []))]
    remaining_clock = set(result["missing_clock"]) | set(closed)
    return {
        **result,
        "coverage_mapped": sorted(requested & updated.get("coverage", {}).keys()),
        "closure_mapped": closed,
        "clock_mapped": sorted(clock - remaining_clock),
        "requests_mapped": sorted((requested | clock) - missing),
        "independent_review_required": True,
        "pva_01": "OPEN",
    }


def _read(path):
    if path.suffix.lower() != ".json":
        raise ValueError("Only JSON metadata is allowed")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object,
                      parse_constant=_reject_constant)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "worksheet", "response"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = reconcile(_read(args.baseline), _read(args.worksheet), _read(args.response))
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as error:
        print(f"DITOLAK: {error}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 3 if result["status"] == "METADATA_GAPS" else 0


if __name__ == "__main__":
    raise SystemExit(main())
