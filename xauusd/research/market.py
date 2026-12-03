"""Timestamped market inputs. All internal clocks are UTC."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .config import positive_number

UTC = timezone.utc


def utc(stamp: datetime) -> datetime:
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("market timestamps must be timezone-aware")
    return stamp.astimezone(UTC)


def grid_floor(stamp, minutes):
    return stamp.replace(minute=stamp.minute // minutes * minutes, second=0, microsecond=0)


def grid_ceil(stamp, minutes):
    base = grid_floor(stamp, minutes)
    return base if stamp == base else base + timedelta(minutes=minutes)


@dataclass(frozen=True)
class OHLC:
    open: float
    high: float
    low: float
    close: float

    def valid(self):
        return (all(positive_number(n) for n in (self.open, self.high, self.low, self.close))
                and self.low <= min(self.open, self.close) <= max(self.open, self.close) <= self.high)


@dataclass(frozen=True)
class Candle:
    opens_at: datetime
    closes_at: datetime
    available_at: datetime
    bid: OHLC
    ask: OHLC
    complete: bool = True

    def __post_init__(self):
        for field in ("opens_at", "closes_at", "available_at"):
            object.__setattr__(self, field, utc(getattr(self, field)))

    def valid(self, timeframe):
        return (self.complete is True and grid_floor(self.opens_at, timeframe) == self.opens_at
                and self.closes_at - self.opens_at == timedelta(minutes=timeframe)
                and self.closes_at <= self.available_at and self.bid.valid() and self.ask.valid()
                and all(getattr(self.ask, field) >= getattr(self.bid, field)
                        for field in ("open", "high", "low", "close")))


@dataclass(frozen=True)
class Quote:
    timestamp: datetime
    bid: float
    ask: float

    def __post_init__(self):
        object.__setattr__(self, "timestamp", utc(self.timestamp))

    def valid(self):
        return positive_number(self.bid) and positive_number(self.ask) and self.ask >= self.bid
