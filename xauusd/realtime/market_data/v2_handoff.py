"""Synthetic completeness contract for a future collector-to-v2 boundary."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from xauusd.research.market import grid_floor, utc

MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class MinuteEvidence:
    generation: int
    minute: datetime
    acknowledged: bool
    complete: bool
    recovery_elapsed_ns: int
    event_times: tuple[datetime, ...]
    sequences: tuple[int, ...]
    first_sequence: int
    expected_count: int


class CompletenessError(RuntimeError):
    pass


class SyntheticCompleteness:
    """Validate a synthetic generation. A fault seals it for the entire session."""

    def __init__(self, generation, start, *, first_sequence=0):
        self.generation = generation
        self.minute = utc(start)
        if grid_floor(self.minute, 1) != self.minute:
            raise ValueError("start must be a minute boundary")
        self.next_sequence = first_sequence
        self.stopped = False

    def accept(self, receipt):
        if self.stopped:
            raise CompletenessError("SESSION_STOPPED")
        try:
            self._validate(receipt)
        except (CompletenessError, TypeError, ValueError, AttributeError):
            self.stopped = True
            raise
        self.minute += MINUTE
        self.next_sequence += receipt.expected_count
        return self.minute

    def _validate(self, receipt):
        if type(receipt) is not MinuteEvidence or receipt.generation != self.generation:
            raise CompletenessError("STALE_GENERATION")
        if receipt.acknowledged is not True:
            raise CompletenessError("ACKNOWLEDGEMENT_FAILED")
        if type(receipt.recovery_elapsed_ns) is not int or not 0 <= receipt.recovery_elapsed_ns < 150_000_000:
            raise CompletenessError("RECOVERY_SESSION_LOST")
        if (receipt.complete is not True or utc(receipt.minute) != self.minute
                or type(receipt.expected_count) is not int or receipt.expected_count < 1
                or receipt.first_sequence != self.next_sequence
                or len(receipt.event_times) != receipt.expected_count
                or len(receipt.sequences) != receipt.expected_count):
            raise CompletenessError("COMPLETENESS_UNVERIFIED")
        times = tuple(map(utc, receipt.event_times))
        if (any(seq != self.next_sequence + i for i, seq in enumerate(receipt.sequences))
                or not all(self.minute <= t < self.minute + MINUTE for t in times)
                or any(a >= b for a, b in zip(times, times[1:]))):
            raise CompletenessError("EVENT_ORDER_OR_COVERAGE_INVALID")
