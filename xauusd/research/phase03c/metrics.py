"""Trade metrics and account metrics have separate denominators."""

from collections import defaultdict
from datetime import timedelta
from math import hypot, isclose, isfinite, sqrt
from statistics import mean, stdev

from ..market import utc


def average(values):
    return mean(values) if values else None


def finite_number(value):
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


def trade_metrics(trades):
    trades = list(trades)
    seen = set()
    for t in trades:
        opened, closed = utc(t["opened"]), utc(t["closed"])
        required = ("net", "risk", "executable_gross", "slippage", "commission", "mae", "mfe")
        if (closed < opened or not all(finite_number(t[k]) for k in required)
                or t["risk"] <= 0 or min(t["slippage"], t["commission"], t["mfe"]) < 0
                or t["mae"] > 0):
            raise ValueError("invalid closed trade")
        gross, spread = t["gross"], t["spread"]
        if ((gross is None) != (spread is None)
                or (gross is not None and (not all(map(finite_number, (gross, spread)))
                    or not isclose(gross - spread, t["executable_gross"], abs_tol=1e-8)))
                or not isclose(t["executable_gross"] - t["slippage"] - t["commission"],
                               t["net"], abs_tol=1e-8)):
            raise ValueError("unreconciled trade costs")
        trade_id = t.get("trade_id")
        identity = ("id", trade_id) if trade_id is not None else ("row", tuple(sorted(t.items())))
        if identity in seen:
            raise ValueError("duplicate closed trade")
        seen.add(identity)
    trades.sort(key=lambda row: row["closed"])
    net = [t["net"] for t in trades]
    wins, losses = [n for n in net if n > 0], [n for n in net if n < 0]
    streak = maximum = 0
    for n in net:
        streak = streak + 1 if n < 0 else 0
        maximum = max(maximum, streak)

    def total(key):
        return sum(t[key] for t in trades) if all(t[key] is not None for t in trades) else None

    result = dict(
        trades=len(net), net_pnl=sum(net), gross_pnl=total("executable_gross"),
        midpoint_gross_pnl=total("gross"),
        win_rate=len(wins) / len(net) if net else None,
        average_win=average(wins), average_loss=average(losses),
        expectancy_usd=average(net), expectancy_r=average([t["net"] / t["risk"] for t in trades]),
        profit_factor=sum(wins) / -sum(losses) if losses else None,
        profit_factor_status="DEFINED" if losses else ("UNBOUNDED" if wins else "UNDEFINED"),
        consecutive_losses=maximum, spread=total("spread"), slippage=total("slippage"),
        commission=total("commission"), average_mae=average([t["mae"] for t in trades]),
        average_mfe=average([t["mfe"] for t in trades]),
        excursion_resolutions=sorted({t["excursion_resolution"] for t in trades}),
        mean_trade_seconds=average([(t["closed"] - t["opened"]).total_seconds() for t in trades]),
    )
    if any(not isfinite(v) for v in result.values() if type(v) in (int, float)):
        raise ValueError("trade metrics overflow")
    return result


def observed_intraday_drawdown(marks):
    """Within-UTC-day drawdown on ordered observed marks, with a daily reset."""
    day = peak = previous = None
    depth = None
    for stamp, equity in marks:
        stamp = utc(stamp)
        if not finite_number(equity) or (previous is not None and stamp < previous):
            raise ValueError("invalid or out-of-order intraday mark")
        if stamp.date() != day:
            day, peak = stamp.date(), equity
        peak = max(peak, equity)
        if peak > 0:
            depth = max(depth or 0, 1 - equity / peak)
        previous = stamp
    if depth is not None and not isfinite(depth):
        raise ValueError("intraday drawdown overflow")
    return depth


def equity_metrics(marks, *, periods_per_year=365):
    """Marks are consecutive calendar-day equity observations, including a starting anchor."""
    marks = [(utc(t), e) for t, e in marks]
    if (not finite_number(periods_per_year) or periods_per_year <= 0
            or any(not finite_number(e) for _, e in marks)
            or any(b.date() - a.date() != timedelta(days=1) or a.time() != b.time()
                   for (a, _), (b, _) in zip(marks, marks[1:]))):
        raise ValueError("expected finite equity and consecutive daily marks at the same UTC time")
    returns = [b / a - 1 if a > 0 else None for (_, a), (_, b) in zip(marks, marks[1:])]
    if any(r is not None and not isfinite(r) for r in returns):
        raise ValueError("daily return overflow")
    sharpe = sortino = drawdown = duration = None
    if returns and all(r is not None for r in returns):
        volatility = stdev(returns) if len(returns) > 1 else 0
        downside = hypot(*(min(r, 0) / sqrt(len(returns)) for r in returns))
        sharpe = mean(returns) * sqrt(periods_per_year) / volatility if volatility else None
        sortino = mean(returns) * sqrt(periods_per_year) / downside if downside else None
    if marks and marks[0][1] > 0:
        peak_at, peak = marks[0]
        drawdown = duration = 0
        in_drawdown = False
        for stamp, equity in marks[1:]:
            duration = max(duration, (stamp - peak_at).days if equity < peak or in_drawdown else 0)
            in_drawdown = equity < peak
            if not in_drawdown:
                peak_at, peak = stamp, equity
            drawdown = max(drawdown, 1 - equity / peak)
    if any(v is not None and not isfinite(v) for v in (sharpe, sortino, drawdown)):
        raise ValueError("daily equity metrics overflow")
    return dict(daily_returns=[(t.isoformat(), r) for (t, _), r in zip(marks[1:], returns)],
                sharpe=sharpe, sortino=sortino, max_drawdown=drawdown, drawdown_days=duration)


def exposure(intervals, start, end):
    """Union of overlapping position intervals clipped to a wall-clock horizon."""
    start, end = utc(start), utc(end)
    if end <= start:
        raise ValueError("exposure requires a positive horizon")
    active = timedelta()
    cursor = start
    for first, last in sorted((utc(a), utc(b)) for a, b in intervals):
        if last < first:
            raise ValueError("inverted exposure interval")
        a, b = max(first, cursor), min(last, end)
        if b > a:
            active += b - a
            cursor = b
    return active / (end - start)


def breakdown(trades):
    dimensions = ("strategy", "timeframe", "regime", "session", "direction")
    results = {}
    for dimension in dimensions:
        groups = defaultdict(list)
        for row in trades:
            groups[row[dimension]].append(row)
        results[dimension] = {key: trade_metrics(rows) for key, rows in sorted(groups.items())}
    return results
