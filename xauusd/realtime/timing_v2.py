"""Timing fence for synthetic v2 publication candidates."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from xauusd.research.market import utc


class TimingRejected(RuntimeError):
    pass


@dataclass(frozen=True)
class ClockReading:
    wall: datetime
    monotonic_ns: int


@dataclass(frozen=True)
class Synchronization:
    anchor: ClockReading
    uncertainty: timedelta
    offset: timedelta
    trusted: bool


class Deadline:
    """Map a UTC deadline onto an independently sampled monotonic clock."""

    def __init__(self, clock, sync, expires_at, *, max_age, max_error):
        self.clock = clock
        self.sync = sync
        self.expires_at = utc(expires_at)
        if max_age <= timedelta(0) or max_error <= timedelta(0):
            raise ValueError("invalid clock policy")
        self.max_age = max_age
        self.max_error = max_error
        self.last = sync.anchor
        self.failed = False

    def check(self):
        now = self.clock()
        anchor = self.sync.anchor
        elapsed_ns = now.monotonic_ns - anchor.monotonic_ns
        estimated = utc(anchor.wall) + timedelta(microseconds=elapsed_ns // 1000) - self.sync.offset
        elapsed = timedelta(microseconds=elapsed_ns // 1000)
        plausible_adjustment = utc(now.wall) - utc(anchor.wall) - elapsed
        if (self.failed or self.sync.trusted is not True
                or self.sync.uncertainty < timedelta(0)
                or abs(self.sync.offset) + self.sync.uncertainty > self.max_error
                or now.monotonic_ns < self.last.monotonic_ns or elapsed >= self.max_age
                or utc(now.wall) < utc(self.last.wall)
                or abs(plausible_adjustment) + self.sync.uncertainty > self.max_error):
            self.failed = True
            raise TimingRejected("CLOCK_CONFIDENCE_UNAVAILABLE")
        self.last = now
        if max(estimated, utc(now.wall) - self.sync.offset) + self.sync.uncertainty >= self.expires_at:
            self.failed = True
            raise TimingRejected("PROCESSING_DEADLINE_ELAPSED")
        return now


def stage_for_publication(deadline, *, validate, commit_diagnostic):
    """Return a publication receipt only after a timely diagnostic commit.

    The commit callback must write to a staging store that is invisible to
    eligibility consumers. It must never publish or return an actionable entry.
    Consumers must recheck the same deadline immediately before using the receipt.
    """
    deadline.check()  # queue and synchronization
    candidate = validate()
    deadline.check()  # validation
    receipt = commit_diagnostic(candidate)
    deadline.check()  # actual commit completion
    return receipt
