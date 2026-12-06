"""Independent probes of the standalone collector->v2 completeness contract (synthetic only).
Run from a checkout of a417d0c or 98950e3:  python -m pytest -q <this file>"""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
import pytest  # noqa: E402

from xauusd.realtime.market_data.v2_handoff import CompletenessError, MinuteEvidence, SyntheticCompleteness  # noqa: E402

T = datetime(2026, 3, 26, 10, 0, tzinfo=timezone.utc)
S = timedelta(seconds=1)


def ev(minute=T, n=2, first=0, **kw):
    base = MinuteEvidence(7, minute, True, True, 0, tuple(minute + (i + 1) * S for i in range(n)),
                          tuple(range(first, first + n)), first, n)
    return replace(base, **kw)


def fresh():
    return SyntheticCompleteness(7, T)


def test_accepts_contiguous_minutes_and_advances_watermark():
    c = fresh()
    assert c.accept(ev()) == T + timedelta(minutes=1)
    assert c.accept(ev(T + timedelta(minutes=1), first=2)) == T + timedelta(minutes=2)


@pytest.mark.parametrize("bad, reason", [
    (dict(event_times=(T + S, T + S)), "EVENT_ORDER_OR_COVERAGE_INVALID"),            # duplicate time
    (dict(event_times=(T + 2 * S, T + S)), "EVENT_ORDER_OR_COVERAGE_INVALID"),        # non-monotonic
    (dict(sequences=(0, 0)), "EVENT_ORDER_OR_COVERAGE_INVALID"),                      # duplicate sequence
    (dict(sequences=(0, 2)), "EVENT_ORDER_OR_COVERAGE_INVALID"),                      # missing sequence
    (dict(event_times=(T - S, T + S)), "EVENT_ORDER_OR_COVERAGE_INVALID"),            # outside minute
    (dict(event_times=(T + S, T + 60 * S)), "EVENT_ORDER_OR_COVERAGE_INVALID"),       # next minute boundary
    (dict(expected_count=3), "COMPLETENESS_UNVERIFIED"),                              # missing event
    (dict(complete=False), "COMPLETENESS_UNVERIFIED"),
    (dict(minute=T + timedelta(minutes=1)), "COMPLETENESS_UNVERIFIED"),               # skipped minute
    (dict(first_sequence=1, sequences=(1, 2)), "COMPLETENESS_UNVERIFIED"),            # sequence gap across minutes
    (dict(acknowledged=False), "ACKNOWLEDGEMENT_FAILED"),
    (dict(acknowledged=1), "ACKNOWLEDGEMENT_FAILED"),                                 # truthy is not True
    (dict(recovery_elapsed_ns=150_000_000), "RECOVERY_SESSION_LOST"),                 # exact 150 ms
    (dict(recovery_elapsed_ns=-1), "RECOVERY_SESSION_LOST"),
    (dict(recovery_elapsed_ns=149_999_999.0), "RECOVERY_SESSION_LOST"),               # non-int
    (dict(generation=6), "STALE_GENERATION"),
])
def test_every_violation_stops_the_generation(bad, reason):
    c = fresh()
    with pytest.raises(CompletenessError, match=reason):
        c.accept(ev(**bad))
    assert c.stopped
    with pytest.raises(CompletenessError, match="SESSION_STOPPED"):  # replay refusal after a fault
        c.accept(ev())


def test_recovery_just_under_deadline_accepted():
    assert fresh().accept(ev(recovery_elapsed_ns=149_999_999))


def test_replay_of_accepted_minute_refused():
    c = fresh()
    c.accept(ev())
    with pytest.raises(CompletenessError):
        c.accept(ev())
    assert c.stopped


def test_empty_minute_stops_session():
    """Characterization (DQA-C-02): a minute with no ticks cannot be represented."""
    c = fresh()
    with pytest.raises(CompletenessError, match="COMPLETENESS_UNVERIFIED"):
        c.accept(ev(n=0, expected_count=0))
    assert c.stopped
