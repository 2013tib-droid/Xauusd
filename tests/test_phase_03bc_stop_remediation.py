"""Engineering regressions for the independent late-opening-quote reproduction."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from xauusd.research.config import load_config
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.phase03c.execution import OpenTrade, Replay
from xauusd.research.replay import Execution
from xauusd.research.risk import NewsStatus, RiskGate


@pytest.mark.parametrize("minutes", (1, 15))
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("opening_gap", (False, True))
def test_late_open_preserves_observed_stop(minutes, side, opening_gap):
    t = datetime(2024, 3, 5, 10, tzinfo=timezone.utc)
    step = timedelta(minutes=minutes)
    cfg = load_config()

    def news(_):
        return NewsStatus.CLEAR

    signal = SimpleNamespace(entry_at=t, timestamp=t, session_end=None, feature_snapshot={"atr": 2.0},
                             strategy_id="S01", source_strategy_id="S01", config_hash=cfg.hash,
                             regime="TRENDING", timeframe="M15", direction="LONG" if side == 1 else "SHORT")
    quote = Quote(t, 2000.0, 2000.2)
    plan, _ = RiskGate(cfg, news).plan(t, quote.bid, quote.ask, side, 2.0, 10_000, 0, market_fill=True)
    if minutes == 15:
        replay = Execution(cfg, minutes, 10_000, news)
        replay.on_quote(quote, signal)
        bar_input = replay.on_candle

        def quote_input(event):
            replay.on_quote(event, None)
    else:
        replay = Replay(cfg, 15, "S01", initial_equity=10_000, news=news, resolution="M1")
        replay.feed(quote)
        replay.position = OpenTrade(signal, quote, plan, side, t)
        bar_input = replay.feed_minute
        quote_input = replay.feed

    def bar(stamp, o, h, l, c):
        return Candle(stamp, stamp + step, stamp + step,
                      OHLC(o, h, l, c), OHLC(o + .2, h + .2, l + .2, c + .2))

    bar_input(bar(t, 2000, 2001, 1999, 2000))
    opening_bid = (1991 if side == 1 else 2009) if opening_gap else 2000
    quote_input(Quote(t + step, opening_bid, opening_bid + .2, available_at=t + step + timedelta(seconds=1)))
    bar_input(bar(t + step, opening_bid, 2010, 1990, 2000))
    quote_input(Quote(t + 2 * step, 2000, 2000.2))

    exit_event, = [event for event in replay.events if event["event"] == "EXIT"]
    assert exit_event["reason"] == "STOP"
    opening_side = opening_bid if side == 1 else opening_bid + .2
    assert exit_event["price"] == (opening_side if opening_gap else plan.sl) - side * cfg.slippage
    assert replay.balance <= 10_000 - plan.planned_loss_usd + 1e-9


@pytest.mark.parametrize("side", (1, -1))
def test_model_lot_floors_at_one_lot_step_without_upward_tolerance(side):
    from dataclasses import replace
    from math import nextafter

    cfg = replace(load_config(), slippage=0, commission_per_lot=0)
    stamp = datetime(2024, 3, 5, 10, tzinfo=timezone.utc)
    gate = RiskGate(cfg, lambda _: NewsStatus.CLEAR)
    # With distance USD 3 and risk 0.25%, USD 1,200 allows exactly 0.01 lot.
    below, reason = gate.plan(stamp, 2000, 2000.2, side, 2, nextafter(1200.0, 0), 0)
    assert below is None and reason == "UNDERSIZED_OR_OVER_BUDGET"
    exact, reason = gate.plan(stamp, 2000, 2000.2, side, 2, 1200.0, 0)
    assert reason is None and exact.lot == 0.01
    assert exact.planned_loss_usd == exact.budget_usd == 3
    above, reason = gate.plan(stamp, 2000, 2000.2, side, 2, nextafter(1200.0, 2000), 0)
    assert reason is None and above.lot == exact.lot
    assert above.planned_loss_usd <= above.budget_usd


@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize("outcome", ("stop", "target", "continue"))
def test_03b_resumes_stop_evidence_after_scheduled_reopen(side, outcome):
    """B1 F0: the first complete bar after a scheduled closure is stop/target evidence in 03B, as in M1."""
    from xauusd.research.calendar import Closure, MarketCalendar

    t = datetime(2025, 2, 11, 9, tzinfo=timezone.utc)
    step = timedelta(minutes=15)
    cfg = load_config()
    reopen = t + 3 * step
    calendar = MarketCalendar((Closure(t + step, reopen, t - timedelta(days=1)),))
    signal = SimpleNamespace(entry_at=t, timestamp=t, session_end=None, feature_snapshot={"atr": 2.0},
                             strategy_id="S01", source_strategy_id="S01", config_hash=cfg.hash,
                             regime="TRENDING", timeframe="M15", direction="LONG" if side == 1 else "SHORT")

    def news(_):
        return NewsStatus.CLEAR

    def bar(start, o, h, l, c):
        return Candle(start, start + step, start + step, OHLC(o, h, l, c),
                      OHLC(o + .2, h + .2, l + .2, c + .2))

    ex = Execution(cfg, 15, 10_000, news, calendar)
    ex.on_quote(Quote(t, 2000.0, 2000.2), signal)
    plan = ex.positions[0].plan
    ex.on_candle(bar(t, 2000.0, 2000.5, 1999.5, 2000.0))
    ex.on_quote(Quote(reopen, 2000.0, 2000.2), None)
    assert ex.positions and ex.positions[0].covered_until == ex.positions[0].stop_covered_until == reopen
    far = {"stop": 2000.0 - side * 10, "target": 2000.0 + side * 10, "continue": 2000.0}[outcome]
    ex.on_candle(bar(reopen, 2000.0, max(2000.5, far), min(1999.5, far), 2000.0))
    exits = [e for e in ex.events if e["event"] == "EXIT"]
    if outcome == "continue":
        assert not exits and ex.positions[0].covered_until == reopen + step
        return
    assert len(exits) == 1
    assert exits[0]["reason"] == outcome.upper()
    assert exits[0]["observed_at"] == (reopen + step).isoformat()
    assert exits[0]["price"] == pytest.approx(plan.sl - side * cfg.slippage if outcome == "stop" else plan.tp)
