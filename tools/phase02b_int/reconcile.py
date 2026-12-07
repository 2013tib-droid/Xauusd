"""Pairwise diagnostics on like-width bars. All gaps are calendar-neutral."""
from statistics import StatisticsError, correlation

from xauusd.data_pipeline.schema import MINUTE, floor, intervals, utc


def index(bars, frame, start, end):
    result = {}
    conflicts, duplicates = set(), set()
    for row in bars:
        stamp = utc(row["bar_start_utc"])
        if row["timeframe_minutes"] != frame or floor(stamp, frame) != stamp:
            raise ValueError("reconciliation requires comparable interval widths")
        if not start <= stamp < end:
            continue
        if stamp in result:
            (duplicates if result[stamp] == row else conflicts).add(stamp)
        else:
            result[stamp] = row
    return result, conflicts, duplicates


def reconcile(left, right, frame, start, end, *, price_threshold, left_calendar=None,
              right_calendar=None):
    start, end = utc(start), utc(end)
    if (frame not in (1, 5, 15) or start >= end or floor(start, frame) != start
            or floor(end, frame) != end or price_threshold <= 0):
        raise ValueError("aligned reconciliation window and positive threshold required")
    step = frame * MINUTE
    grid = set(intervals(start, end, step))
    a, ac, ad = index(left, frame, start, end)
    b, bc, bd = index(right, frame, start, end)
    both = set(a) & set(b)
    union = set(a) | set(b)
    comparable = {t for t in both - ac - bc if a[t]["grid_complete"] and b[t]["grid_complete"]}
    differences, spread_deltas, returns_a, returns_b = {}, {}, [], []
    for stamp in sorted(comparable):
        x, y = a[stamp], b[stamp]
        differences[stamp.isoformat()] = x["bid_close"] - y["bid_close"]
        if x["spread_close"] is not None and y["spread_close"] is not None:
            spread_deltas[stamp.isoformat()] = x["spread_close"] - y["spread_close"]
        prev = stamp - step
        if prev in comparable:
            returns_a.append(float(x["bid_close"] / a[prev]["bid_close"] - 1))
            returns_b.append(float(y["bid_close"] / b[prev]["bid_close"] - 1))
    try:
        corr = correlation(returns_a, returns_b)
    except StatisticsError:
        corr = None

    def carry(bars, conflicts):
        return sorted(t for t, row in bars.items() if t - step in bars
                      and t not in conflicts and t - step not in conflicts
                      and row["grid_complete"] and bars[t - step]["grid_complete"]
                      and all(row[f"bid_{s}"] == bars[t - step]["bid_close"]
                              for s in ("open", "high", "low", "close")))

    def calendar_delta():
        if left_calendar is None or right_calendar is None:
            return None
        return [{"bar_start_utc": t, "left": left_calendar[t], "right": right_calendar[t]}
                for t in sorted(grid & left_calendar.keys() & right_calendar.keys())
                if left_calendar[t] != right_calendar[t]]

    return {
        "intersection": sorted(both), "union": sorted(union),
        "coverage_overlap": len(both) / len(union) if union else None,
        "left_missing": sorted(grid - a.keys()), "right_missing": sorted(grid - b.keys()),
        "left_only": sorted(set(a) - set(b)), "right_only": sorted(set(b) - set(a)),
        "left_conflicts": sorted(ac), "right_conflicts": sorted(bc),
        "left_duplicates": sorted(ad), "right_duplicates": sorted(bd),
        "paired_return_count": len(returns_a), "return_correlation": corr,
        "bid_close_differences": differences, "spread_close_differences": spread_deltas,
        "price_outliers": [t for t, delta in differences.items() if abs(delta) >= price_threshold],
        "left_potential_carry_forward": carry(a, ac), "right_potential_carry_forward": carry(b, bc),
        "calendar_discrepancies": calendar_delta(),
    }
