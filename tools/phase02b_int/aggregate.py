"""Causal UTC interval aggregation without session or liquidity assumptions."""
from itertools import groupby

from xauusd.data_pipeline.aggregate import combine_ohlc, ohlc, spread_stats
from xauusd.data_pipeline.schema import MINUTE, SIDES, SPREADS, floor, utc


def minute_payload(group, kind):
    if kind == "m1":
        return dict(group[0]), []
    prices = {f"{side}_{key}": value for side in ("bid", "ask")
              for key, value in zip(SIDES, ohlc([row[side] for row in group]))}
    return {**prices, "tick_volume": None, "trade_volume": None}, [
        row["spread"] for row in group]


def aggregate(records, kind, start, as_of, frame):
    start, as_of = utc(start), utc(as_of)
    if start >= as_of or frame not in (1, 5, 15) or kind not in ("tick", "m1"):
        raise ValueError("invalid aggregation window, kind or frame")
    if kind == "m1" and start != floor(start, 1):
        raise ValueError("M1 aggregation requires minute-aligned coverage start")
    keys = [(row["timestamp_utc"], row["source_sequence"]) for row in records]
    if any(left >= right for left, right in zip(keys, keys[1:])):
        raise ValueError("non-increasing source timestamp and sequence")
    selected = [row for row in records if start <= row["timestamp_utc"] < as_of
                and (kind == "tick" or row["timestamp_utc"] + MINUTE <= as_of)]
    interval = lambda row: floor(row["timestamp_utc"], frame)
    bars = []
    for beginning, group in groupby(selected, interval):
        end = beginning + frame * MINUTE
        if beginning < start or end > as_of:
            continue
        members = list(group)
        if kind == "m1" and len({row["timestamp_utc"] for row in members}) != len(members):
            raise ValueError("duplicate source M1 constituent")
        minutes = [minute_payload(list(rows), kind) for _, rows in
                   groupby(members, lambda row: floor(row["timestamp_utc"], 1))]
        payloads = [item for item, _ in minutes]
        spreads = [sample for _, values in minutes for sample in values]
        prices = {}
        for side in ("bid", "ask"):
            values = (combine_ohlc(payloads, side)
                      if all(row[f"{side}_open"] is not None for row in payloads)
                      else (None,) * 4)
            prices.update(zip((f"{side}_{key}" for key in SIDES), values))
        count = len(minutes)
        grid_complete = count == frame
        # A dense minute grid does not establish complete tick capture or source quality.
        bars.append({
            **prices, **dict(zip((f"spread_{key}" for key in SPREADS), spread_stats(spreads))),
            "bar_start_utc": beginning, "bar_end_utc": end, "available_at_utc": end,
            "timeframe_minutes": frame, "interval_closed": True,
            "expected_m1_count": frame, "observed_m1_count": count,
            "grid_complete": grid_complete, "is_complete": None if grid_complete else False,
            "expected_tick_count": None, "tick_count": len(members) if kind == "tick" else None,
            **{key: (sum(row[key] for row in payloads)
                     if grid_complete and all(row[key] is not None for row in payloads) else None)
               for key in ("tick_volume", "trade_volume")},
            "constituents": [[row["raw_file_id"], row["source_sequence"]] for row in members],
        })
    return bars
