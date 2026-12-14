"""Replay verified daily partitions through the existing diagnostic bar logic."""
from collections import Counter
from datetime import UTC, datetime, timedelta
from itertools import groupby
import json
from pathlib import Path
from types import SimpleNamespace

from xauusd.data_pipeline.aggregate import aggregate_day
from xauusd.data_pipeline.calendar import ACTIVE
from xauusd.data_pipeline.schema import floor, intervals

from .partition import epoch, ordered_ticks
from .storage import drive_sha


def replay(root, catalog, calendar, *, max_rows_15m, admission, resolver=None):
    """Yield diagnostic bars and gap counts in 15-minute UTC blocks."""
    start, end = epoch(catalog["start_utc"]), epoch(catalog["end_exclusive_utc"])
    origin = datetime(1970, 1, 1, tzinfo=UTC)
    run = SimpleNamespace(start=origin + timedelta(milliseconds=start),
                          end=origin + timedelta(milliseconds=end), latency=0,
                          store=SimpleNamespace(kind="tick", provider="jforex", instrument="XAUUSD"),
                          calendar=calendar, version=catalog["version"])
    if type(max_rows_15m) is not int or max_rows_15m < 1:
        raise ValueError("An explicit positive memory bound is required")
    ticks = ordered_ticks(root, catalog["partitions"], start, end, admission=admission, resolver=resolver)
    groups = iter(groupby(ticks, lambda row: floor(row["timestamp_utc"], 15)))
    current = next(groups, None)
    for begin in intervals(run.start, run.end, timedelta(minutes=15)):
        rows = []
        if current and current[0] == begin:
            for row in current[1]:
                if len(rows) == max_rows_15m:
                    raise ValueError("Diagnostic replay block exceeds the row limit")
                rows.append(row)
            current = next(groups, None)
        minutes = {floor(row["timestamp_utc"], 1) for row in rows}
        gaps = Counter()
        for minute in intervals(begin, begin + timedelta(minutes=15), timedelta(minutes=1)):
            state = calendar.state(minute)
            if minute in minutes:
                gaps["observed"] += 1
                if state not in ACTIVE and state != "unknown_schedule":
                    gaps["unexpected_observed"] += 1
            elif state in ACTIVE:
                gaps["active_missing"] += 1
            elif state == "unknown_schedule":
                gaps["unknown_missing"] += 1
            else:
                gaps["scheduled_closed_missing"] += 1
        yield dict(aggregate_day(run, rows, frames=(1, 5, 15))), gaps
    if current is not None:
        raise ValueError("Unexpected replay coverage")


def diagnostic(args, calendar):
    catalog_path = args.partition_catalog.resolve(strict=True)
    encoded = catalog_path.read_bytes()
    if drive_sha(encoded) != args.partition_catalog_sha256:
        raise ValueError("Trusted diagnostic catalog digest mismatch")
    catalog = json.loads(encoded)
    if catalog["schema"] != 1 or catalog["purpose"] != "diagnostic-only":
        raise ValueError("Unknown diagnostic catalog schema or purpose")
    root = Path(args.data_root).resolve(strict=True)
    if args.cache_bytes is None or args.system_volume is None:
        raise ValueError("Explicit system volume and replay cache budget required")
    from .storage import Admission

    admission = Admission(args.system_volume, root, root, 0, args.cache_bytes)
    counts = Counter()
    gaps = Counter()
    for frames, block_gaps in replay(root, catalog, calendar, max_rows_15m=args.max_rows_15m,
                                    admission=admission):
        counts.update({frame: len(bars) for frame, bars in frames.items()})
        gaps.update(block_gaps)
    return {"diagnostic_only": True, "catalog_sha256": args.partition_catalog_sha256,
            "bars": dict(counts), "gaps": dict(gaps)}
