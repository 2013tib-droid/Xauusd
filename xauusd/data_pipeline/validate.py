from collections import Counter, defaultdict
from datetime import timedelta
from math import isfinite

from .calendar import CLOSURES
from .schema import SIDES, SOURCE_M1, TICK, utc
from .storage import parquet, read_table, write_json

M1_PAYLOAD = tuple(f"bid_{side}" for side in SIDES)


def structural(row, kind):
    flags = list(row["quality_flags"])
    ts = row["timestamp_utc"]
    if ts is None or ts.utcoffset() != timedelta(0):
        flags.append("invalid_timestamp")
    if kind == "m1" and ts and (ts.second or ts.microsecond):
        flags.append("timestamp_misalignment")
    fields = ("bid", "ask") if kind == "tick" else M1_PAYLOAD
    values = [row[k] for k in fields]
    if any(p is None or not p.is_finite() for p in values):
        return [*flags, "non_finite_price"]
    if min(values) <= 0:
        flags.append("non_positive_price")
    if kind == "tick":
        if row["ask"] < row["bid"] or row["spread"] != row["ask"] - row["bid"]:
            flags.append("invalid_spread")
        if any(s is not None and (not isfinite(s) or s < 0)
               for s in (row["bid_size"], row["ask_size"])):
            flags.append("invalid_quote_size")
    else:
        o, h, low, c = values
        if not low <= min(o, c) <= max(o, c) <= h:
            flags.append("invalid_ohlc")
    return flags


def clean(rows, kind, calendar):
    groups = defaultdict(list)
    for row in rows:
        identity = ((row["raw_file_id"].split(":", 1)[0], row["source_sequence"])
                    if kind == "tick" else row["timestamp_utc"])
        groups[identity].append(row)
    accepted, issues, counts = [], [], Counter()
    for candidates in groups.values():
        row = candidates[0]
        flags = set(structural(row, kind))
        if len(candidates) > 1:
            counts["duplicates"] += len(candidates) - 1
            if kind == "m1":
                conflict = any(other[field] != row[field]
                               for other in candidates[1:] for field in M1_PAYLOAD)
            else:
                conflict = any(other != row for other in candidates[1:])
            if conflict:
                flags.add("conflicting_duplicate")
                counts["conflicts"] += 1
        for candidate in candidates[1:]:
            flags.update(structural(candidate, kind))
        if flags:
            for flag in flags:
                counts[flag] += len(candidates)
            for candidate in candidates:
                # JSON forbids non-finite sizes. Keep the original bytes in raw.
                clean_row = {key: repr(value) if isinstance(value, float) and not isfinite(value)
                             else value for key, value in candidate.items()}
                issues.append({**clean_row, "quality_flags": sorted(flags)})
            continue
        if calendar.state(row["timestamp_utc"]) in CLOSURES:
            row = {**row, "quality_flags": ["unexpected_closed_session_activity"]}
            counts["unexpected_closed_session_activity"] += 1
        accepted.append(row)
    accepted.sort(key=lambda r: (r["timestamp_utc"], r["raw_file_id"], r["source_sequence"]))
    counts["quarantine"] = len(issues)
    return accepted, issues, counts


def validate(run):
    schema = TICK if run.store.kind == "tick" else SOURCE_M1
    normal = run.load("normalized")
    by_day = defaultdict(list)
    for entry in normal["files"]:
        by_day[entry["day"]].append(entry)
    files, counts = [], Counter()
    for day, entries in sorted(by_day.items()):
        rows = []
        for entry in entries:
            table = read_table(run.store.root, entry)
            if table.schema != schema:
                raise ValueError(f"normalized schema mismatch: {entry['path']}")
            rows.extend(table.to_pylist())
        valid, issues, daily = clean(rows, run.store.kind, run.calendar)
        counts.update(daily)
        if issues:
            write_json(run.base("quarantine") / "validate" / f"{day[:10]}.json", issues)
        if valid:
            path = run.path("validated", utc(day), f"{day[8:10]}.parquet")
            files.append({**parquet(path, run.store.root, valid, schema), "day": day})
    return run.save("validated", files, counts=dict(counts))


def asof(candles, evaluation_times):
    """Point-in-time lookup of completed higher timeframe observations."""
    available = sorted((c for c in candles if c["is_complete"] is True),
                       key=lambda c: c["available_at_utc"])
    index = 0
    last = None
    previous = None
    for time in evaluation_times:
        if previous is not None and time < previous:
            raise ValueError("evaluation times must be sorted")
        while index < len(available) and available[index]["available_at_utc"] <= time:
            last = available[index]
            index += 1
        previous = time
        yield last
