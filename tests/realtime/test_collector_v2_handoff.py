from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest

from xauusd.realtime.market_data.v2_handoff import CompletenessError, MinuteEvidence, SyntheticCompleteness

START = datetime(2024, 3, 5, tzinfo=timezone.utc)
MINUTE = timedelta(minutes=1)
SECOND = timedelta(seconds=1)
EVIDENCE = MinuteEvidence(2, START, True, True, 149_999_999, (START, START + SECOND), (0, 1), 0, 2)


def test_contiguous_acknowledged_minutes():
    state = SyntheticCompleteness(2, START)
    assert state.accept(EVIDENCE) == START + MINUTE
    following = replace(EVIDENCE, minute=START + MINUTE, event_times=(START + MINUTE, START + MINUTE + SECOND),
                        sequences=(2, 3), first_sequence=2)
    assert state.accept(following) == START + 2 * MINUTE


@pytest.mark.parametrize("changes, reason", [
    ({"acknowledged": False}, "ACKNOWLEDGEMENT_FAILED"),
    ({"recovery_elapsed_ns": 150_000_000}, "RECOVERY_SESSION_LOST"),
    ({"minute": START + MINUTE}, "COMPLETENESS_UNVERIFIED"),
    ({"sequences": (0, 0)}, "EVENT_ORDER_OR_COVERAGE_INVALID"),
    ({"event_times": (START + SECOND, START)}, "EVENT_ORDER_OR_COVERAGE_INVALID"),
    ({"event_times": (START,)}, "COMPLETENESS_UNVERIFIED"),
    ({"generation": 1}, "STALE_GENERATION"),
])
def test_fault_cannot_produce_heartbeat_or_recover_same_generation(changes, reason):
    state = SyntheticCompleteness(2, START)
    with pytest.raises(CompletenessError, match=reason):
        state.accept(replace(EVIDENCE, **changes))
    with pytest.raises(CompletenessError, match="SESSION_STOPPED"):
        state.accept(EVIDENCE)
    restarted = SyntheticCompleteness(3, START)
    assert restarted.accept(replace(EVIDENCE, generation=3)) == START + MINUTE
