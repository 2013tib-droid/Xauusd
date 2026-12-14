"""Harness dua jalur replay (03B candle dan 03C M1) dengan input identik per batas."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from xauusd.research.config import load_config
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.phase03c.execution import Replay
from xauusd.research.replay import Execution
from xauusd.research.risk import NewsStatus

UTC = timezone.utc
CFG = replace(load_config(), max_hold_minutes=240)
T0 = datetime(2024, 3, 5, 10, tzinfo=UTC)
SPREAD = 0.2


def clear(_):
    return NewsStatus.CLEAR


def signal(side, at):
    class Sig:
        entry_at = timestamp = at
        direction = "LONG" if side == 1 else "SHORT"
        session_end = None
        feature_snapshot = {"atr": 2.0}
        strategy_id = source_strategy_id = "S01"
        regime, timeframe, config_hash = "TRENDING", "M15", "dqa-closure-iqa"
    return Sig()


def candle(t, minutes, o, h, l, c, *, complete=True, delay=0):
    close = t + timedelta(minutes=minutes)
    return Candle(t, close, close + timedelta(seconds=delay), OHLC(o, h, l, c),
                  OHLC(o + SPREAD, h + SPREAD, l + SPREAD, c + SPREAD), complete=complete)


class Path:
    """Satu jalur replay; minutes=15 -> Execution 03B, minutes=1 -> Replay 03C M1."""

    def __init__(self, minutes, side, *, calendar=None, entry=T0, cfg=CFG):
        self.minutes, self.side, self.cfg = minutes, side, cfg
        self.step = timedelta(minutes=minutes)
        q = Quote(entry, 2000.0, 2000.0 + SPREAD)
        if minutes == 1:
            self.r = Replay(cfg, 15, "S01", initial_equity=10_000.0, news=clear,
                            calendar=calendar, resolution="M1")
            self.r.pending = signal(side, entry)
            self.r.feed(q)
            self.plan = self.r.position.plan
        else:
            self.r = Execution(cfg, minutes, 10_000.0, clear, calendar)
            self.r.on_quote(q, signal(side, entry))
            self.plan = self.r.positions[0].plan

    def quote(self, q):
        if self.minutes == 1:
            self.r.feed(q)
        else:
            self.r.on_quote(q, None)

    def bar(self, c):
        if self.minutes == 1:
            self.r.feed_minute(c)
        else:
            self.r.on_candle(c)

    @property
    def exits(self):
        return [e for e in self.r.events if e["event"] == "EXIT"]

    @property
    def pnl(self):
        return self.r.balance - 10_000.0

    @property
    def open(self):
        return (self.r.position is not None) if self.minutes == 1 else bool(self.r.positions)
