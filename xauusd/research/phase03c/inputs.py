"""Synthetic input recipes and point-in-time news coverage."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from ..market import utc
from ..risk import NewsStatus

NEWS_POLICY = "SYNTHETIC_VERSIONED_BLACKOUT_V1"


@dataclass(frozen=True)
class Scenario:
    anchor: datetime
    name: str = "bullish_reclaim"
    resolution: str = "tick"
    complete: bool = True


@dataclass(frozen=True)
class NewsFixture:
    start: datetime
    end: datetime
    # Each record is (published at, blackout starts at, blackout ends at).
    windows: tuple

    def __call__(self, timestamp):
        now = utc(timestamp)
        if not self.start <= now < self.end:
            return NewsStatus.UNKNOWN
        if any(published <= now and start <= now < end for published, start, end in self.windows):
            return NewsStatus.BLOCKED
        return NewsStatus.CLEAR

    @classmethod
    def for_fold(cls, fold):
        first = fold.train_start
        scheduled = first + timedelta(days=7, hours=12)
        return cls(first, fold.test_end, ((scheduled - timedelta(days=1),
                                          scheduled - timedelta(minutes=15),
                                          scheduled + timedelta(minutes=15)),))
