from collections import Counter
from datetime import timedelta
from decimal import ROUND_HALF_EVEN
from itertools import groupby
from statistics import median

from .calendar import ACTIVE, CLOSURES
from .schema import CANDLE, FRAMES, MINUTE, QUANTUM, SIDES, SPREADS, floor, intervals, utc
from .storage import parquet, read_table


def ohlc(values):
    return values[0], max(values), min(values), values[-1]


def combine_ohlc(minutes, prefix):
    return (minutes[0][f"{prefix}_open"], max(m[f"{prefix}_high"] for m in minutes),
            min(m[f"{prefix}_low"] for m in minutes), minutes[-1][f"{prefix}_close"])


def spread_stats(values):
    if not values:
        return (None,) * 6
    return (values[0], values[-1], min(values), max(values),
            (sum(values) / len(values)).quantize(QUANTUM, rounding=ROUND_HALF_EVEN), median(values).quantize(QUANTUM, rounding=ROUND_HALF_EVEN))


def candle(run, start, frame, minutes, spreads):
    end = start + frame * MINUTE
    calendar = {t: run.calendar.state(t) for t in intervals(start, end, MINUTE)}
    counts = Counter(calendar.values())
    known = not counts["unknown_schedule"]
    expected = sum(counts[k] for k in ACTIVE) if known else None
    seen = {m["bar_start_utc"] for m in minutes}
    observed_active = sum(calendar[stamp] in ACTIVE for stamp in seen)
    flags = set().union(*(m["quality_flags"] for m in minutes))
    complete = None
    if not known:
        flags.add("calendar_unverified")
    else:
        complete = observed_active == expected and len(seen) == expected and expected > 0
    if start < run.start or end > run.end:
        flags.add("partial_cutoff")
        complete = False
    if counts["dst_transition"]:
        flags.add("dst_transition")
    if any(counts[k] for k in CLOSURES):
        flags.add("scheduled_closure")
    if complete is False:
        flags.add("partial_candle")
    ask = combine_ohlc(minutes, "ask") if minutes[0]["ask_open"] is not None else (None,) * 4
    bid = combine_ohlc(minutes, "bid")
    tick_count = sum(m["tick_count"] for m in minutes) if spreads else None
    return {
        "bar_start_utc": start, "bar_end_utc": end,
        "available_at_utc": end + timedelta(seconds=run.latency),
        "provider": run.store.provider, "instrument": run.store.instrument,
        "timeframe_minutes": frame,
        **dict(zip((f"bid_{s}" for s in SIDES), bid)),
        **dict(zip((f"ask_{s}" for s in SIDES), ask)),
        **dict(zip((f"spread_{s}" for s in SPREADS), spread_stats(spreads))),
        "tick_count": tick_count, "expected_m1_count": expected,
        "observed_m1_count": len(seen), "coverage_ratio": observed_active / expected if expected else None,
        "is_complete": complete, "quality_flags": sorted(flags), "dataset_version": run.version,
    }


def minute_payload(start, rows, kind):
    flags = sorted(set().union(*(r["quality_flags"] for r in rows)))
    if kind == "m1":
        bid = [rows[0][f"bid_{s}"] for s in SIDES]
        ask, spreads, count = [None] * 4, [], None
    else:
        bid = ohlc([r["bid"] for r in rows])
        ask = ohlc([r["ask"] for r in rows])
        spreads, count = [r["spread"] for r in rows], len(rows)
    return ({"bar_start_utc": start, "quality_flags": flags, "tick_count": count,
             **{f"bid_{s}": v for s, v in zip(SIDES, bid)},
             **{f"ask_{s}": v for s, v in zip(SIDES, ask)}}, spreads)


def aggregate_day(run, records, frames=FRAMES):
    minutes = [minute_payload(start, list(rows), run.store.kind)
               for start, rows in groupby(records, lambda r: floor(r["timestamp_utc"], 1))]
    for frame in frames:
        result = []
        for start, group in groupby(minutes, lambda pair: floor(pair[0]["bar_start_utc"], frame)):
            group = list(group)
            result.append(candle(run, start, frame, [minute for minute, _ in group],
                                 [spread for _, samples in group for spread in samples]))
        yield frame, result


def aggregate(run):
    files = []
    for entry in run.load("validated")["files"]:
        day = utc(entry["day"])
        rows = read_table(run.store.root, entry).to_pylist()
        for frame, candles in aggregate_day(run, rows):
            path = run.path("processed", day, f"{day:%d}.parquet", frame)
            files.append({**parquet(path, run.store.root, candles, CANDLE),
                          "timeframe": frame, "day": entry["day"]})
    files.sort(key=lambda file: (file["timeframe"], file["day"]))
    return run.save("processed", files)
