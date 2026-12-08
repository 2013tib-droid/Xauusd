"""Track A: independent reproduction of the strict v1 latency failure and its v2 counterpart.

v1 (Processor, still the CLI default at 16fe479) requires the candle to be available exactly at
the boundary; any positive delay must yield NO_TRADE with ENTRY_BOUNDARY_MISSED. The reported
figure was 24/24 rejections for positive delays (2 setups x 2 event kinds x 6 delays).
"""

from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
import sys

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "tests" / "realtime"), str(ROOT)]

import pytest  # noqa: E402

from test_phase_05a_iqa import warmed_replay_boundary  # noqa: E402  (fixture builder only)
from test_realtime import SOURCE  # noqa: E402
import test_phase_05a_latency_v2 as fx  # noqa: E402
from xauusd.realtime.adapters import event_for  # noqa: E402

POSITIVE = (1, 100_000, 500_000, 1_000_000, 2_000_000, 5_000_000)
SETUPS = ((5, "bullish_reclaim", fx.BUY), (15, "bearish_reclaim", fx.SELL))


def v1_row(frame, scenario, kind, delay_us):
    template, original, _ = warmed_replay_boundary(frame, scenario)
    processor = deepcopy(template)
    at = original.received_at + timedelta(microseconds=delay_us)
    trigger = replace(original, received_at=at) if kind == "quote" else event_for(SOURCE, "HEARTBEAT", at)
    result = processor.apply(trigger)
    row, = [r for r in result.signals if (r["timeframe"], r["strategy_id"]) == (f"M{frame}", "S01")]
    return row


def test_v1_rejects_all_24_positive_delays_and_accepts_exact_boundary():
    rejected, total = 0, 0
    for frame, scenario, _ in SETUPS:
        for kind in ("quote", "heartbeat"):
            for delay in POSITIVE:
                row = v1_row(frame, scenario, kind, delay)
                total += 1
                rejected += row["direction"] == "NO_TRADE" and "ENTRY_BOUNDARY_MISSED" in row["reason_codes"]
            exact = v1_row(frame, scenario, kind, 0)
            assert exact["direction"] in ("BUY", "SELL")
            assert "ENTRY_BOUNDARY_MISSED" not in exact["reason_codes"]
    assert (rejected, total) == (24, 24)


@pytest.mark.parametrize("delay", POSITIVE[:-1])
@pytest.mark.parametrize("frame, scenario, case", SETUPS)
def test_same_delays_are_eligible_under_v2_when_quote_follows_in_window(frame, scenario, case, delay):
    process = deepcopy(fx.warm_processor(case))
    row = fx.publish(process, case, delay)
    process.apply(fx.entry_quote(case, row["published_at"], 1))
    entry = process.entries[case[0], "S01"]
    assert entry.reason is None and entry.plan is not None
