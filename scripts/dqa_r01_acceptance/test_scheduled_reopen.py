"""DQA-R-01 acceptance probe (independent): stop breach in the first complete bar after a scheduled reopen.

Written from the replay contract (stop precedence, contiguous OHLC stop evidence, scheduled closures are not
data gaps), not from candidate code or the concurrent closure-QA probes. Runs only when IQA_CANDIDATE_ROOT is set
and the working directory is that checkout.

Scenario per path (03B Execution at M15, 03C Replay at M1):
  entry at T0 -> one quiet complete bar -> known scheduled closure [T0+1 step, T0+5 steps)
  -> reopen opening quote (timely | late | missing) -> first bar after reopen breaches the stop
  (touch or open-through) and closes recovered -> next timely quote is favourable (+8 / -8).
A conservative replay must book a loss of at least the planned loss. Without the fix it books DATA_GAP at +USD 22.40.
"""
import os
from dataclasses import replace
from datetime import timedelta

import pytest

if not os.environ.get("IQA_CANDIDATE_ROOT"):
    pytest.skip("set IQA_CANDIDATE_ROOT to a candidate checkout", allow_module_level=True)

from scripts.coordinated_delta_iqa.research.test_dqa_research_delta import (  # noqa: E402
    CFG, CLEAR, T0, Sig, SigShort, bar)
from xauusd.research.calendar import Closure, MarketCalendar  # noqa: E402
from xauusd.research.market import Quote  # noqa: E402
from xauusd.research.phase03c.execution import Replay  # noqa: E402
from xauusd.research.replay import Execution  # noqa: E402

SECOND = timedelta(seconds=1)


def scenario(minutes, side, reopen, breach):
    cfg = replace(CFG, max_hold_minutes=240)
    step = timedelta(minutes=minutes)
    close_at, reopen_at = T0 + step, T0 + 5 * step
    cal = MarketCalendar((Closure(close_at, reopen_at, T0 - timedelta(days=1)),))
    sig = Sig() if side == 1 else SigShort()
    if minutes == 1:
        r = Replay(cfg, 15, "S01", initial_equity=10_000, news=CLEAR, calendar=cal, resolution="M1")
        r.pending = sig
        r.feed(Quote(T0, 2000, 2000.2))
        quote, candle, plan = r.feed, r.feed_minute, r.position.plan
    else:
        r = Execution(cfg, minutes, 10_000, CLEAR, cal)
        r.on_quote(Quote(T0, 2000, 2000.2), sig)
        quote, candle, plan = (lambda q: r.on_quote(q, None)), r.on_candle, r.positions[0].plan
    candle(bar(T0, minutes, 2000, 2000.5, 1999.5, 2000))
    opening = 2000 if breach == "touch" else (1990 if side == 1 else 2010)
    if reopen == "timely":
        quote(Quote(reopen_at, opening, opening + .2))
    elif reopen == "late":
        quote(Quote(reopen_at, opening, opening + .2, available_at=reopen_at + SECOND))
    # Stop breached inside the bar; the bar stays short of the target on the favourable side.
    high, low = (2003, 1985) if side == 1 else (2015, 1997)
    candle(bar(reopen_at, minutes, opening, high, low, 2000))
    bid = 2000 + side * 8
    quote(Quote(reopen_at + step, bid, bid + .2))
    exits = [e for e in r.events if e["event"] == "EXIT"]
    return plan, exits, round(r.balance - 10_000, 2)


CASES = [(m, s, o, b) for m in (15, 1) for s in (1, -1) for o in ("timely", "late", "missing")
         for b in ("touch", "through")]


@pytest.mark.parametrize("minutes,side,reopen,breach", CASES)
def test_breach_after_scheduled_reopen_loses_at_least_planned(minutes, side, reopen, breach):
    plan, exits, pnl = scenario(minutes, side, reopen, breach)
    assert len(exits) == 1, exits
    assert pnl <= -plan.planned_loss_usd + 1e-6, (pnl, exits[0]["reason"], exits[0]["price"])


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("reopen", ["timely", "late", "missing"])
@pytest.mark.parametrize("breach", ["touch", "through"])
def test_reopen_parity_between_03b_and_m1(side, reopen, breach):
    _, b03, pnl03 = scenario(15, side, reopen, breach)
    _, m1, pnlm1 = scenario(1, side, reopen, breach)
    assert (b03[0]["reason"], pnl03) == (m1[0]["reason"], pnlm1), (b03[0], m1[0])


def continuation(minutes, side):
    """Timely reopen, quiet first bar, timely next open, then a target-only bar."""
    cfg = replace(CFG, max_hold_minutes=240)
    step = timedelta(minutes=minutes)
    reopen_at = T0 + 5 * step
    cal = MarketCalendar((Closure(T0 + step, reopen_at, T0 - timedelta(days=1)),))
    sig = Sig() if side == 1 else SigShort()
    if minutes == 1:
        r = Replay(cfg, 15, "S01", initial_equity=10_000, news=CLEAR, calendar=cal, resolution="M1")
        r.pending = sig
        r.feed(Quote(T0, 2000, 2000.2))
        quote, candle, plan = r.feed, r.feed_minute, r.position.plan
    else:
        r = Execution(cfg, minutes, 10_000, CLEAR, cal)
        r.on_quote(Quote(T0, 2000, 2000.2), sig)
        quote, candle, plan = (lambda q: r.on_quote(q, None)), r.on_candle, r.positions[0].plan
    candle(bar(T0, minutes, 2000, 2000.5, 1999.5, 2000))
    quote(Quote(reopen_at, 2000, 2000.2))
    candle(bar(reopen_at, minutes, 2000, 2000.5, 1999.5, 2000))
    nxt = reopen_at + step
    quote(Quote(nxt, 2000, 2000.2))
    held = not [e for e in r.events if e["event"] == "EXIT"]
    high, low = (2030, 1999.5) if side == 1 else (2000.5, 1970)
    candle(bar(nxt, minutes, 2000, high, low, 2000))
    exits = [e for e in r.events if e["event"] == "EXIT"]
    return plan, held, exits, round(r.balance - 10_000, 2)


@pytest.mark.parametrize("minutes", [15, 1])
@pytest.mark.parametrize("side", [1, -1])
def test_timely_reopen_corroborates_coverage_and_allows_target(minutes, side):
    plan, held, exits, pnl = continuation(minutes, side)
    assert held, "a timely scheduled reopen must not be treated as a data gap"
    assert [e["reason"] for e in exits] == ["TARGET"], exits
    assert exits[0]["price"] == pytest.approx(plan.tp)
