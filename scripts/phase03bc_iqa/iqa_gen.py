"""Independently constructed synthetic market fixtures (no candidate helpers).

A seeded one-minute mid path is aggregated into M1/M5/M15/H1 bid and ask bars
with a constant spread. Executable open quotes equal the bar open. Nothing here
is calibrated to, or derived from, historical XAUUSD data.
"""
from datetime import datetime, timedelta, timezone
from random import Random

from xauusd.research.market import Candle, OHLC, Quote

UTC = timezone.utc
SPREAD = 0.05


def minute_path(seed, minutes, *, start=2000.0, vol=0.35, drift=0.0, regime_every=0):
    rng = Random(seed)
    price, out = start, []
    for i in range(minutes):
        if regime_every and i % regime_every == 0:
            drift = rng.choice((-0.06, 0.0, 0.06))
        path = [price]
        for _ in range(3):
            price = round(price + drift / 3 + rng.gauss(0, vol / 1.7), 2)
            path.append(price)
        out.append((path[0], max(path), min(path), path[-1]))
        price = round(path[-1] + rng.gauss(0, 0.02), 2)
    return out


def bars(path, start, minutes, *, spread=SPREAD):
    result = []
    for i in range(0, len(path) - len(path) % minutes, minutes):
        chunk = path[i:i + minutes]
        o, h, l, c = chunk[0][0], max(r[1] for r in chunk), min(r[2] for r in chunk), chunk[-1][3]
        t = start + timedelta(minutes=i)
        close = t + timedelta(minutes=minutes)
        bid = OHLC(o, h, l, c)
        ask = OHLC(round(o + spread, 2), round(h + spread, 2), round(l + spread, 2), round(c + spread, 2))
        result.append(Candle(t, close, close, bid, ask))
    return result


def legacy_events(candles):
    """03B replay stream: close at T published before the open quote at T."""
    rows = []
    for b in candles:
        rows.append(((b.opens_at, 1), Quote(b.opens_at, b.bid.open, b.ask.open)))
        rows.append(((b.available_at, 0), b))
    return [e for _, e in sorted(rows, key=lambda r: r[0])]


def start_of(day=4, month=3, year=2024, hour=0):
    return datetime(year, month, day, hour, tzinfo=UTC)


def wf_inputs(path, start, tf, *, spread=SPREAD, tick_seconds=(0, 15, 30, 45), with_m1=False):
    """Walk-forward Input rows: strategy candles, optional M1 bars, and ticks.

    Each minute's four path points become ticks at 0/15/30/45 s, so execution
    coverage never exceeds the 60 s tick gap. Candles are aggregated from the
    identical path, so candle and tick views of the market are consistent.
    """
    from xauusd.research.phase03c.walk_forward import Input
    rows = []
    for b in bars(path, start, tf, spread=spread):
        rows.append(Input(b, b.available_at))
    if with_m1:
        for b in bars(path, start, 1, spread=spread):
            rows.append(Input(b, b.available_at))
    for i, (o, h, l, c) in enumerate(path):
        t0 = start + timedelta(minutes=i)
        pts = (o, h, l, c) if i % 2 else (o, l, h, c)
        for sec, p in zip(tick_seconds, pts):
            if with_m1 and sec:
                continue  # M1 mode: only minute-opening quotes are executable
            t = t0 + timedelta(seconds=sec)
            rows.append(Input(Quote(t, p, round(p + spread, 2)), t))
    return rows
