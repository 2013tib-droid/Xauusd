"""Verified M15 CSV bridge for the approved loaders."""
import csv
import io
import json

from xauusd.data_pipeline.export import HEADER, STAMP
from xauusd.data_pipeline.schema import MINUTE, SIDES, utc

from .adapters import digest
from .publication import PRODUCTION, verify


def engine_csv(dataset, *, timeframe=15, synthetic_fixture=False, trusted_sha256=None, expected_version=None):
    manifest = verify(dataset, trusted_sha256=trusted_sha256, expected_version=expected_version)
    details = manifest["dataset"]
    allowed = (manifest["namespace"] == PRODUCTION or
               (synthetic_fixture and details["identity"]["synthetic"] is True))
    if not allowed:
        raise ValueError("engine CSV requires a qualified publication or explicit synthetic fixture")
    if timeframe not in (1, 15):
        raise ValueError("engine CSV supports M15 input and optional M1 execution input")
    name = f"M{timeframe}.jsonl"
    data = (dataset / name).read_bytes()
    if digest(data) != details["output_checksums"][name]:
        raise ValueError("bar checksum changed during engine load")
    bars = [json.loads(line) for line in data.splitlines()]
    if not bars:
        raise ValueError("no engine bars available")
    step = timeframe * MINUTE
    cursor = utc(details["requested_coverage"]["start_inclusive"])
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(HEADER)
    for bar in bars:
        if (utc(bar["bar_start_utc"]) != cursor or utc(bar["bar_end_utc"]) != cursor + step
                or bar["timeframe_minutes"] != timeframe or not bar["interval_closed"]
                or not bar["grid_complete"]):
            raise ValueError("engine load requires an uninterrupted, closed UTC grid")
        writer.writerow([cursor.strftime(STAMP), *(bar[f"bid_{side}"] for side in SIDES), ""])
        cursor += step
    if cursor != utc(details["requested_coverage"]["as_of_exclusive"]):
        raise ValueError("engine load requires aligned full-window coverage")
    return output.getvalue()
