"""Explicit, point-in-time market closures supplied by a fixture or caller."""

from dataclasses import dataclass
from datetime import datetime

from .market import utc


@dataclass(frozen=True)
class Closure:
    start: datetime
    end: datetime
    known_at: datetime

    def __post_init__(self):
        for field in ("start", "end", "known_at"):
            object.__setattr__(self, field, utc(getattr(self, field)))
        if self.start >= self.end:
            raise ValueError("closure must have positive duration")


@dataclass(frozen=True)
class MarketCalendar:
    closures: tuple[Closure, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "closures", tuple(sorted(self.closures, key=lambda item: item.start)))

    def covers(self, start, end, as_of):
        """An interval is scheduled only if known closures cover it entirely."""
        if start >= end:
            return False
        cursor = start
        for closure in self.closures:
            if closure.known_at > as_of or closure.end <= cursor:
                continue
            if closure.start > cursor:
                return False
            cursor = closure.end
            if cursor >= end:
                return True
        return False

    def contiguous(self, cursor, start):
        """Evidence ending at ``cursor`` continues at ``start`` across known closures only.

        Closures must be known by ``start`` (the reopen), matching the quote-side scheduled rule. An
        unscheduled gap of any length is never bridged.
        """
        return cursor == start or self.covers(cursor, start, start)

    def overlaps(self, start, end, as_of):
        return any(c.known_at <= as_of and c.start < end and start < c.end for c in self.closures)
