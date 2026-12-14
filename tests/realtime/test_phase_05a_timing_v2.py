"""Controlled monotonic clock cases for the staged publication contract."""

from datetime import datetime, timedelta, timezone

import pytest

from xauusd.realtime.timing_v2 import ClockReading, Deadline, Synchronization, TimingRejected, stage_for_publication

START = datetime(2024, 3, 5, tzinfo=timezone.utc)


def sample(ms, wall_ms=None):
    return ClockReading(START + timedelta(milliseconds=ms if wall_ms is None else wall_ms), ms * 1_000_000)


def deadline(readings, *, trusted=True, age=6000):
    sync = Synchronization(sample(0), timedelta(0), timedelta(0), trusted)
    return Deadline(iter(readings).__next__, sync, START + timedelta(seconds=5),
                    max_age=timedelta(milliseconds=age), max_error=timedelta(milliseconds=5))


@pytest.mark.parametrize("values, phases", [
    ([5000], []),
    ([4999, 5000], ["validation"]),
    ([4998, 4999, 5000], ["validation", "staged"]),
])
def test_expiry_at_queue_validation_or_commit(values, phases):
    progress = []
    with pytest.raises(TimingRejected, match="DEADLINE"):
        stage_for_publication(deadline([sample(t) for t in values]),
                              validate=lambda: progress.append("validation"),
                              commit_diagnostic=lambda _: progress.append("staged"))
    assert progress == phases


def test_timely_commit_yields_receipt():
    assert stage_for_publication(deadline([sample(t) for t in (1000, 2000, 4999)]),
                                 validate=lambda: "diagnostic", commit_diagnostic=lambda row: row) == "diagnostic"


@pytest.mark.parametrize("reading, trusted, age", [
    (sample(3, 10), True, 6000),
    (sample(3, -1), True, 6000),
    (sample(-1, 0), True, 6000),
    (sample(300), False, 6000),
    (sample(300), True, 300),
])
def test_clock_adjustment_uncertainty_and_stale_evidence(reading, trusted, age):
    with pytest.raises(TimingRejected, match="CLOCK_CONFIDENCE"):
        deadline([reading], trusted=trusted, age=age).check()
