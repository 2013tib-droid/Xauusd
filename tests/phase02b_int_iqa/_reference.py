"""Referensi independen untuk audit Phase 02B-INT IQA.

Modul ini sengaja TIDAK mengimpor apa pun dari ``tools.phase02b_int`` atau
``xauusd.data_pipeline.aggregate``. Hasil yang diharapkan dihitung dari prinsip
pertama (iterasi grid UTC, bukan groupby), supaya kesalahan yang sama tidak
tersalin ke dua sisi perbandingan.
"""
import random
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_EVEN, Decimal

MIN = timedelta(minutes=1)
Q8 = Decimal("0.00000001")


def grid_floor(ts, frame):
    midnight = datetime(ts.year, ts.month, ts.day, tzinfo=UTC)
    minutes = int((ts - midnight).total_seconds() // 60)
    return midnight + timedelta(minutes=(minutes // frame) * frame)


def grid_ceil(ts, frame):
    base = grid_floor(ts, frame)
    return base if base == ts else base + frame * MIN


def _median(values):
    ordered = sorted(values)
    n = len(ordered)
    mid = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    return mid.quantize(Q8, rounding=ROUND_HALF_EVEN)


def reference_bars(records, kind, start, as_of, frame):
    """Bar [b, b+frame) untuk setiap b di grid UTC yang sepenuhnya di dalam [start, as_of)."""
    out = []
    cursor = grid_ceil(start, frame)
    while cursor + frame * MIN <= as_of:
        end = cursor + frame * MIN
        members = [r for r in records if cursor <= r["timestamp_utc"] < end
                   and r["timestamp_utc"] >= start
                   and (kind == "tick" or r["timestamp_utc"] + MIN <= as_of)]
        cursor_next = end
        if members:
            minutes = sorted({grid_floor(r["timestamp_utc"], 1) for r in members})
            bar = {"bar_start_utc": cursor, "bar_end_utc": end, "available_at_utc": end,
                   "timeframe_minutes": frame, "observed_m1_count": len(minutes),
                   "expected_m1_count": frame, "grid_complete": len(minutes) == frame}
            if kind == "tick":
                for side in ("bid", "ask"):
                    vals = [r[side] for r in members]
                    bar.update({f"{side}_open": vals[0], f"{side}_high": max(vals),
                                f"{side}_low": min(vals), f"{side}_close": vals[-1]})
                spreads = [r["ask"] - r["bid"] for r in members]
                bar.update(spread_open=spreads[0], spread_close=spreads[-1],
                           spread_min=min(spreads), spread_max=max(spreads),
                           spread_mean=(sum(spreads) / len(spreads)).quantize(
                               Q8, rounding=ROUND_HALF_EVEN),
                           spread_median=_median(spreads), tick_count=len(members))
                vols = {"tick_volume": None, "trade_volume": None}
            else:
                for side in ("bid", "ask"):
                    if any(r[f"{side}_open"] is None for r in members):
                        bar.update(dict.fromkeys(f"{side}_{k}" for k in
                                                 ("open", "high", "low", "close")))
                        continue
                    bar.update({f"{side}_open": members[0][f"{side}_open"],
                                f"{side}_high": max(r[f"{side}_high"] for r in members),
                                f"{side}_low": min(r[f"{side}_low"] for r in members),
                                f"{side}_close": members[-1][f"{side}_close"]})
                bar.update(dict.fromkeys(f"spread_{k}" for k in
                                         ("open", "close", "min", "max", "mean", "median")))
                bar["tick_count"] = None
                vols = {}
                for key in ("tick_volume", "trade_volume"):
                    vals = [r[key] for r in members]
                    vols[key] = (sum(vals) if bar["grid_complete"]
                                 and all(v is not None for v in vals) else None)
            bar.update(vols)
            bar["is_complete"] = None if bar["grid_complete"] else False
            bar["constituents"] = [[r["raw_file_id"], r["source_sequence"]] for r in members]
            out.append(bar)
        cursor = cursor_next
    return out


def project(bar, keys):
    return {k: bar[k] for k in keys}


def random_ticks(seed, start, minutes, *, gap_prob=0.15, boundary=True):
    """Tick acak dengan sisipan tepat di batas interval (end-1ms dan end)."""
    rng = random.Random(seed)
    rows = []
    t_ms = 0
    stop = minutes * 60_000
    mid = Decimal("2000.00")
    while t_ms < stop:
        minute = t_ms // 60_000
        if rng.random() < gap_prob and t_ms % 60_000 == 0:
            t_ms += 60_000 * rng.randint(1, 7)
            continue
        mid += Decimal(rng.randint(-30, 30)) / 100
        spread = Decimal(rng.randint(0, 40)) / 100
        rows.append((t_ms, mid, mid + spread))
        step = rng.choice([1, 1, 37, 999, 4_000, 15_000, 59_999])
        nxt = t_ms + step
        if boundary and (nxt // 60_000) != minute:
            edge = (minute + 1) * 60_000
            if rows[-1][0] < edge - 1:
                mid += Decimal("0.01")
                rows.append((edge - 1, mid, mid + spread))
            nxt = edge
        t_ms = nxt
    base = int(start.timestamp() * 1000)
    return [(base + ms, bid, ask) for ms, bid, ask in rows]


def tick_csv(ticks):
    lines = ["epoch_ms,bid,ask,bid_volume,ask_volume"]
    lines += [f"{ms},{bid:.2f},{ask:.2f},1,1" for ms, bid, ask in ticks]
    return "\n".join(lines) + "\n"


def random_m1(seed, start, minutes, *, gap_prob=0.1, paired=True, volumes=True):
    rng = random.Random(seed)
    rows = []
    price = Decimal("2000.00")
    for j in range(minutes):
        if rng.random() < gap_prob:
            continue
        o = price
        c = o + Decimal(rng.randint(-50, 50)) / 100
        h = max(o, c) + Decimal(rng.randint(0, 30)) / 100
        lo = min(o, c) - Decimal(rng.randint(0, 30)) / 100
        price = c
        row = {"ts": start + j * MIN, "bid": (o, h, lo, c)}
        if paired:
            s = Decimal(rng.randint(5, 40)) / 100
            row["ask"] = (o + s, h + s, lo + s, c + s)
        row["tick_volume"] = rng.randint(1, 500) if volumes else None
        rows.append(row)
    return rows


def m1_csv(rows, paired=True):
    header = "timestamp,open,high,low,close"
    if paired:
        header += ",ask_open,ask_high,ask_low,ask_close"
    lines = [header]
    for r in rows:
        cells = [r["ts"].isoformat(), *(f"{v:.2f}" for v in r["bid"])]
        if paired:
            cells += [f"{v:.2f}" for v in r["ask"]]
        lines.append(",".join(cells))
    return "\n".join(lines) + "\n"
