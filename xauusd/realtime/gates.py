"""Point-in-time market and news coverage. An uncovered interval is unknown."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Protocol

from xauusd.research.calendar import Closure, MarketCalendar
from xauusd.research.market import utc
from xauusd.research.risk import NewsStatus


class Session(str, Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"
    BOUNDARY = "SESSION_BOUNDARY"


class VerifiedMarketCalendar(Protocol):
    def status(self, start: datetime, end: datetime, as_of: datetime) -> Session: ...
    def covers(self, start: datetime, end: datetime, as_of: datetime) -> bool: ...
    def overlaps(self, start: datetime, end: datetime, as_of: datetime) -> bool: ...
    def valid_until(self, stamp: datetime) -> datetime | None: ...
    def identity(self) -> dict: ...


class VerifiedNews(Protocol):
    def __call__(self, stamp: datetime) -> NewsStatus: ...
    def valid_until(self, stamp: datetime) -> datetime | None: ...
    def identity(self) -> dict: ...


@dataclass(frozen=True)
class Coverage:
    start: datetime
    end: datetime
    known_at: datetime

    def __post_init__(self):
        for name in ("start", "end", "known_at"):
            object.__setattr__(self, name, utc(getattr(self, name)))
        if self.start >= self.end:
            raise ValueError("invalid coverage interval")

    def contains(self, start, end, as_of):
        return self.known_at <= as_of and self.start <= start < end <= self.end


@dataclass(frozen=True)
class CalendarSnapshot:
    source: str
    coverage: Coverage | None = None
    closures: tuple[Closure, ...] = ()

    def __post_init__(self):
        if not self.source:
            raise ValueError("calendar source required")
        object.__setattr__(self, "closures", MarketCalendar(self.closures).closures)

    def status(self, start, end, as_of):
        if self.coverage is None or not self.coverage.contains(start, end, as_of):
            return Session.UNKNOWN
        calendar = MarketCalendar(self.closures)
        if calendar.covers(start, end, as_of):
            return Session.CLOSED
        if calendar.overlaps(start, end, as_of):
            return Session.BOUNDARY
        return Session.OPEN

    def covers(self, start, end, as_of):
        return self.status(start, end, as_of) is Session.CLOSED

    def overlaps(self, start, end, as_of):
        return self.status(start, end, as_of) is not Session.OPEN

    def valid_until(self, stamp):
        if self.status(stamp, stamp + timedelta(microseconds=1), stamp) is not Session.OPEN:
            return None
        return min([self.coverage.end] + [
            closure.start for closure in self.closures
            if closure.known_at <= stamp < closure.start
        ] + [closure.known_at for closure in self.closures if stamp < closure.known_at])

    def identity(self):
        return asdict(self)


@dataclass(frozen=True)
class NewsSnapshot:
    source: str
    coverage: Coverage | None = None
    blackouts: tuple[Closure, ...] = ()

    def __post_init__(self):
        if not self.source:
            raise ValueError("news source required")
        object.__setattr__(self, "blackouts", MarketCalendar(self.blackouts).closures)

    def __call__(self, stamp):
        end = stamp + timedelta(microseconds=1)
        if self.coverage is None or not self.coverage.contains(stamp, end, stamp):
            return NewsStatus.UNKNOWN
        if MarketCalendar(self.blackouts).overlaps(stamp, end, stamp):
            return NewsStatus.BLOCKED
        return NewsStatus.CLEAR

    def valid_until(self, stamp):
        if self(stamp) is not NewsStatus.CLEAR:
            return None
        return min([self.coverage.end] + [
            blackout.start for blackout in self.blackouts if blackout.known_at <= stamp < blackout.start
        ] + [blackout.known_at for blackout in self.blackouts if stamp < blackout.known_at])

    def identity(self):
        return asdict(self)
