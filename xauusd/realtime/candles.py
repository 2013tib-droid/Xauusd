"""Causal M1 finalization and exact M1 partitions for M5, M15 and H1."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from xauusd.research.market import Candle, OHLC, grid_floor

from .gates import Session
from .models import MarketEvent, TIMEFRAMES

MINUTE = timedelta(minutes=1)


@dataclass
class Minute:
    first: MarketEvent | None = None
    last: MarketEvent | None = None
    bid_high: float = 0.0
    bid_low: float = float("inf")
    ask_high: float = 0.0
    ask_low: float = float("inf")

    def add(self, quote):
        if self.first is None or quote.order < self.first.order:
            self.first = quote
        if self.last is None or quote.order > self.last.order:
            self.last = quote
        self.bid_high, self.bid_low = max(self.bid_high, quote.bid), min(self.bid_low, quote.bid)
        self.ask_high, self.ask_low = max(self.ask_high, quote.ask), min(self.ask_low, quote.ask)

    def candle(self, start, now):
        return Candle(start, start + MINUTE, now,
                      OHLC(self.first.bid, self.bid_high, self.bid_low, self.last.bid),
                      OHLC(self.first.ask, self.ask_high, self.ask_low, self.last.ask))


@dataclass
class Finalized:
    candles: dict[str, Candle] = field(default_factory=dict)
    gap: tuple[str, datetime, datetime] | None = None


class CandleBuilder:
    def __init__(self, calendar):
        self.calendar = calendar
        self.cursor = None
        self.collect_from = None
        self.minute = Minute()
        self.partitions = {tf: [] for tf in TIMEFRAMES if tf != "M1"}

    def begin(self, at):
        self.cursor = grid_floor(at, 1)
        self.collect_from = self.cursor if self.cursor == at else self.cursor + MINUTE
        self.minute = Minute()
        self.clear_partitions()

    def clear_partitions(self):
        for partition in self.partitions.values():
            partition.clear()

    def add(self, event):
        if self.cursor is not None and grid_floor(event.market_at, 1) == self.cursor >= self.collect_from:
            self.minute.add(event)

    def advance(self, now):
        if self.cursor is None:
            return
        target = grid_floor(now, 1)
        # Bound work after a long outage. A verified full closure is exempt.
        if target - self.cursor > timedelta(hours=6):
            start = self.cursor
            self.begin(target)
            if not self.calendar.covers(start, target, now):
                yield Finalized(gap=("CLOCK_GAP", start, target))
            return
        while self.cursor < target:
            start, end = self.cursor, self.cursor + MINUTE
            session = self.calendar.status(start, end, now)
            minute, self.minute = self.minute, Minute()
            self.cursor = end
            if session is Session.CLOSED:
                self.clear_partitions()
            elif session is not Session.OPEN or start < self.collect_from or minute.first is None:
                self.clear_partitions()
                reason = {
                    Session.UNKNOWN: "CALENDAR_UNKNOWN",
                    Session.BOUNDARY: "SESSION_BOUNDARY",
                }.get(session, "MISSING_M1")
                yield Finalized(gap=(reason, start, end))
            else:
                bar = minute.candle(start, now)
                batch = {"M1": bar}
                for tf, partition in self.partitions.items():
                    size = TIMEFRAMES[tf]
                    if start == grid_floor(start, size):
                        partition.clear()
                    partition.append(bar)
                    if grid_floor(end, size) == end:
                        if len(partition) == size:
                            batch[tf] = aggregate(partition, now)
                        partition.clear()
                yield Finalized(candles=batch)


def aggregate(bars, now):
    def side(name):
        values = [getattr(bar, name) for bar in bars]
        return OHLC(values[0].open, max(price.high for price in values),
                    min(price.low for price in values), values[-1].close)

    return Candle(bars[0].opens_at, bars[-1].closes_at, now, side("bid"), side("ask"))
