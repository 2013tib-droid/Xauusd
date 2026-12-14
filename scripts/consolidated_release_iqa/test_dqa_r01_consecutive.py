"""Consolidated IQA probe: DQA-R-01 with two consecutive non-timely opening quotes.

Bar k: opening quote missing/late, range does NOT touch SL (coverage stalls by policy).
Bar k+1: opening quote missing/late again, range breaches SL, then recovers.
Next timely open is above entry. A conservative model must still book >= planned loss.
"""
from datetime import timedelta
import pytest

from scripts.coordinated_delta_iqa.research.test_dqa_research_delta import (
    CFG, CLEAR, M1, M15, T0, Sig, bar)
from xauusd.research.market import Quote
from xauusd.research.phase03c.execution import OpenTrade, Replay as R3
from xauusd.research.replay import Execution
from xauusd.research.risk import RiskGate

LATE = timedelta(seconds=1)


@pytest.mark.parametrize("kinds", [("none", "none"), ("late", "late"), ("late", "none"), ("none", "late")])
def test_03b_two_non_timely_opens_then_breach(kinds):
    ex = Execution(CFG, 15, 10_000.0, CLEAR)
    ex.on_quote(Quote(T0, 2000.0, 2000.2), Sig())
    plan = ex.positions[0].plan
    ex.on_candle(bar(T0, 15, 2000, 2001, 1999.5, 2000.5))
    for i, kind in enumerate(kinds, start=1):
        t = T0 + i * M15
        if kind == "late":
            ex.on_quote(Quote(t, 2000.5, 2000.7, available_at=t + LATE), None)
        ohlc = (2000.5, 2001.0, 1999.9, 2000.6) if i == 1 else (2000.5, 2003.5, 1990.0, 2003.0)
        ex.on_candle(bar(t, 15, *ohlc))
    ex.on_quote(Quote(T0 + 3 * M15, 2003.0, 2003.2), None)
    pnl = ex.balance - 10_000.0
    exits = [e for e in ex.events if e["event"] == "EXIT"]
    assert pnl <= -plan.planned_loss_usd + 1e-9, (round(pnl, 2), exits)


@pytest.mark.parametrize("kinds", [("none", "none"), ("late", "late")])
def test_03c_m1_two_non_timely_opens_then_breach(kinds):
    r = R3(CFG, 15, "S01", initial_equity=10_000.0, news=CLEAR, resolution="M1")
    q0 = Quote(T0, 2000.0, 2000.2)
    r.clock, r.opening, r.valuation = (T0, 2, T0, 0), q0, (2000.0, 2000.2)
    plan, _ = RiskGate(CFG, CLEAR).plan(T0, 2000.0, 2000.2, 1, 2.0, 10_000.0, 0, market_fill=True)
    r.position = OpenTrade(Sig(), q0, plan, 1, T0)
    r.feed_minute(bar(T0, 1, 2000, 2000.5, 1999.8, 2000.3))
    for i, kind in enumerate(kinds, start=1):
        t = T0 + i * M1
        if kind == "late":
            r.feed(Quote(t, 2000.5, 2000.7, available_at=t + LATE))
        ohlc = (2000.5, 2001.0, 1999.9, 2000.6) if i == 1 else (2000.5, 2003.5, 1990.0, 2003.0)
        r.feed_minute(bar(t, 1, *ohlc))
    r.feed(Quote(T0 + 3 * M1, 2003.0, 2003.2))
    assert r.trades, "position never closed"
    net = r.trades[-1]["net"]
    assert net <= -plan.planned_loss_usd + 1e-9, (round(net, 2), r.trades[-1])
