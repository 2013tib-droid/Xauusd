"""Timestamped market inputs. All internal clocks are UTC."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from .config import positive_number

UTC = timezone.utc


def utc(stamp: datetime) -> datetime:
    if not isinstance(stamp, datetime) or stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("market timestamps must be timezone-aware")
    return stamp.astimezone(UTC)


def grid_floor(stamp, minutes):
    return stamp.replace(minute=stamp.minute // minutes * minutes, second=0, microsecond=0)


def spread_width(bid, ask):
    # Compare quoted decimal prices at their supplied precision.
    return float(Decimal(str(ask)) - Decimal(str(bid)))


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

    def valid_interval(self, timeframe):
        return (grid_floor(self.opens_at, timeframe) == self.opens_at
                and self.closes_at - self.opens_at == timedelta(minutes=timeframe)
                and self.closes_at <= self.available_at)

    def valid(self, timeframe):
        return (self.valid_interval(timeframe) and self.complete is True
                and isinstance(self.bid, OHLC) and isinstance(self.ask, OHLC)
                and self.bid.valid() and self.ask.valid()
                and all(getattr(self.ask, field) >= getattr(self.bid, field)
                        for field in ("open", "high", "low", "close")))


@dataclass(frozen=True)
class Quote:
    timestamp: datetime
    bid: float
    ask: float
    available_at: datetime | None = None

    def __post_init__(self):
        object.__setattr__(self, "timestamp", utc(self.timestamp))
        if self.available_at is not None:
            arrival = utc(self.available_at)
            if arrival < self.timestamp:
                raise ValueError("quote cannot arrive before its market timestamp")
            object.__setattr__(self, "available_at", arrival)

    @property
    def observed_at(self):
        return self.available_at if self.available_at is not None else self.timestamp

    def valid(self):
        return positive_number(self.bid) and positive_number(self.ask) and self.ask >= self.bid
