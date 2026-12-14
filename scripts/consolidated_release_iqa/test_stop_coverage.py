"""Stop evidence across consecutive unconfirmed boundaries in both replays."""

from dataclasses import replace
from datetime import timedelta
from itertools import product

import pytest

from scripts.coordinated_delta_iqa.research.test_dqa_research_delta import (
    CFG, CLEAR, T0, Sig, SigShort, bar,
)
from xauusd.research.calendar import Closure, MarketCalendar
from xauusd.research.market import Quote
from xauusd.research.phase03c.execution import Replay
from xauusd.research.replay import Execution

SECOND = timedelta(seconds=1)
CHAINS = [chain for length in range(1, 7) for chain in product(("missing", "late"), repeat=length)]


def run(minutes, side, chain, outcome):
    cfg = replace(CFG, max_hold_minutes=240)
    step = timedelta(minutes=minutes)
    second_bar = T0 + step
    closure = Closure(second_bar + SECOND, second_bar + 2 * SECOND, T0)
    calendar = MarketCalendar((closure,)) if outcome == "closed" else MarketCalendar()
    signal = Sig() if side == 1 else SigShort()
    entry = Quote(T0, 2000, 2000.2)
    if minutes == 1:
        replay = Replay(cfg, 15, "S01", initial_equity=10_000, news=CLEAR,
                        calendar=calendar, resolution="M1")
        replay.pending = signal
        replay.feed(entry)
        feed_quote, feed_bar = replay.feed, replay.feed_minute
        plan = replay.position.plan
    else:
        replay = Execution(cfg, minutes, 10_000, CLEAR, calendar)
        replay.on_quote(entry, signal)

        def feed_quote(quote):
            replay.on_quote(quote, None)

        feed_bar = replay.on_candle
        plan = replay.positions[0].plan
    feed_bar(bar(T0, minutes, 2000, 2000.5, 1999.5, 2000))
    for index, kind in enumerate(chain, 1):
        stamp = T0 + index * step
        final = index == len(chain)
        if kind == "late":
            feed_quote(Quote(stamp, 2000, 2000.2, available_at=stamp + SECOND))
        # Every unconfirmed bar reaches the target. Only the final bar can touch the stop.
        breach = final and outcome != "target_only"
        high = 2020 if side == 1 or breach else 2000.5
        low = 1980 if side == -1 or breach else 1999.5
        opening = (1990 if side == 1 else 2010) if breach and outcome == "through" else 2000
        candle = bar(stamp, minutes, opening, high, low, 2000)
        if index == 1 and outcome == "invalid":
            candle = replace(candle, complete=False)
        if index == 1 and outcome == "late":
            candle = replace(candle, available_at=candle.closes_at + timedelta(seconds=1 if minutes == 1 else cfg.max_candle_delay_seconds + 1))
        feed_bar(candle)
    recovery = stamp + step
    before_recovery = [event for event in replay.events if event["event"] == "EXIT"]
    bid = 2000 + side * 8
    feed_quote(Quote(recovery, bid, bid + .2))
    exits = [event for event in replay.events if event["event"] == "EXIT"]
    return plan, cfg, stamp + step, recovery, before_recovery, exits, replay.balance - 10_000


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("chain", CHAINS)
def test_arbitrary_gap_chain_stop_and_target_conflict(side, chain):
    results = [run(minutes, side, chain, "conflict") for minutes in (1, 15)]
    for plan, cfg, availability, _, before, exits, pnl in results:
        assert before == exits
        assert len(exits) == 1
        assert exits[0]["reason"] == "STOP"
        assert exits[0]["observed_at"] == availability.isoformat()
        assert exits[0]["price"] == pytest.approx(plan.sl - side * cfg.slippage)
        assert pnl == pytest.approx(-plan.planned_loss_usd)
    assert results[0][-1] == pytest.approx(results[1][-1])


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("minutes", [1, 15])
@pytest.mark.parametrize("outcome", ["invalid", "late", "closed", "target_only", "through"])
def test_recovery_respects_stop_evidence_boundary(side, minutes, outcome):
    chain = ("missing", "late", "missing")
    plan, cfg, availability, recovery, before, exits, pnl = run(minutes, side, chain, outcome)
    assert len(exits) == 1
    if outcome == "through":
        assert before == exits
        assert exits[0]["reason"] == "STOP"
        assert exits[0]["observed_at"] == availability.isoformat()
        opening = 1990 if side == 1 else 2010.2
        assert exits[0]["price"] == pytest.approx(opening - side * cfg.slippage)
        assert pnl < -plan.planned_loss_usd
    else:
        assert not before
        assert exits[0]["reason"] == "DATA_GAP"
        assert exits[0]["observed_at"] == recovery.isoformat()
        expected = 2008 if side == 1 else 1992.2
        assert exits[0]["price"] == pytest.approx(expected - side * cfg.slippage)
