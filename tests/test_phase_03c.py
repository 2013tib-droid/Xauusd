"""Synthetic integration, causal adversarial cases, and independent numeric oracles."""

from dataclasses import replace
from datetime import datetime, timedelta
from fractions import Fraction
from math import e, erf, sqrt

import pytest

from xauusd.research.calendar import Closure, MarketCalendar
from xauusd.research.config import load_config
from xauusd.research.market import Quote, UTC
from xauusd.research.phase03c.execution import Replay
from xauusd.research.phase03c.metrics import breakdown, equity_metrics, exposure, trade_metrics
from xauusd.research.phase03c.portfolio import Portfolio, Request
from xauusd.research.phase03c.protocol import (
    Blocked, Observation, evaluate, folds, load_config as research_config,
    partition, qualification_gate, run_fold, warmup_inputs,
)
from xauusd.research.phase03c.registry import generated_stream
from xauusd.research.phase03c.statistics import (
    NOT_COMPUTABLE, block_ci, cost_stress, deflated_sharpe, paired_deltas, pbo,
)
from xauusd.research.synthetic import candle, clear_synthetic_news, fixtures

MINUTE = timedelta(minutes=1)
DAY = timedelta(days=1)
START = datetime(2030, 1, 6, 23, 55, tzinfo=UTC)


def ready(resolution="tick", scenario="bullish_reclaim", *, cfg=None):
    run = Replay(cfg or load_config(), 5, "S01", resolution=resolution, initial_equity=10000,
                 news=clear_synthetic_news)
    for bar in fixtures(scenario, 5):
        run.feed(bar)
        if run.signals[-1].entry_at is not None:
            return run, bar.available_at
    pytest.fail("fixture did not produce a v1 signal")


@pytest.mark.parametrize("scenario,side", [("bullish_reclaim", 1), ("bearish_reclaim", -1)])
def test_tick_first_touch_bid_ask_and_cost_oracle(scenario, side):
    cfg = replace(load_config(), slippage=.04, commission_per_lot=7)
    run, t = ready(scenario=scenario, cfg=cfg)
    run.feed(Quote(t, 2010, 2010.02))
    plan = run.position.plan
    assert plan.reference_price == pytest.approx(2010.06 if side > 0 else 2009.96)
    stamp = t + timedelta(seconds=4)
    if side > 0:
        run.feed(Quote(stamp, plan.tp + .1, plan.tp + .12), sequence=5)
        run.feed(Quote(stamp, plan.sl - .1, plan.sl - .08), sequence=6)
    else:
        run.feed(Quote(stamp, plan.tp - .12, plan.tp - .1), sequence=5)
        run.feed(Quote(stamp, plan.sl + .08, plan.sl + .1), sequence=6)
    assert run.events[-1]["reason"] == "TARGET"
    assert run.events[-1]["ambiguous"] is False
    row = run.trades[0]
    expected = plan.lot * (200 * plan.stop_distance - 7)
    assert row["net"] == pytest.approx(expected)
    assert row["slippage"] == pytest.approx(4 * plan.lot)
    assert row["spread"] == pytest.approx(2 * plan.lot)
    assert row["net"] == pytest.approx(row["gross"] - row["spread"] - row["slippage"] - row["commission"])


def test_m1_ambiguity_and_market_observation():
    run, t = ready("M1")
    q = Quote(t, 2010, 2010.02)
    run.feed(q)
    plan = run.position.plan
    bar = candle(t, 1, q.bid, bid_high=plan.tp + 1, bid_low=plan.sl - 1)
    assert not run.trades
    run.feed_minute(bar)
    event = run.events[-1]
    assert (event["reason"], event["fallback"], event["ambiguous"]) == ("STOP", "TICK_ORDER_UNAVAILABLE", True)
    assert event["observed_at"] == (t + MINUTE).isoformat()
    assert run.trades[0]["net"] == pytest.approx(-plan.planned_loss_usd)
    assert run.trades[0]["gross"] is None
    assert run.trades[0]["excursion_resolution"] == "M1_BOUNDS"
    assert cost_stress(run.trades) == NOT_COMPUTABLE


def test_late_then_fresh_and_missing_quote():
    run, t = ready()
    run.feed(Quote(t - timedelta(seconds=1), 2010, 2010.02, t + timedelta(seconds=2)))
    assert run.position is None and run.events[-1]["reason"] == "LATE_QUOTE"
    fresh = t + timedelta(seconds=3)
    run.feed(Quote(fresh, 2010, 2010.02))
    assert run.position.quote.timestamp == fresh
    run.finish(t + MINUTE)
    assert run.events[-1]["event"] == "INCOMPLETE"
    assert run.equity() < run.balance
    assert exposure(run.intervals(), t, t + MINUTE) == pytest.approx(57 / 60)
    missing, t = ready("M1")
    missing.finish(t + MINUTE)
    assert missing.events[-1]["reason"] == "ENTRY_QUOTE_MISSING"


def test_gap_stop_and_session_closure():
    run, t = ready("M1")
    run.feed(Quote(t, 2010, 2010.02))
    sl = run.position.plan.sl
    run.feed(Quote(t + MINUTE, sl - 3, sl - 2.98))
    assert run.events[-1]["reason"] == "DATA_GAP"
    assert run.events[-1]["price"] == pytest.approx(sl - 3)
    closed, t = ready()
    closed.calendar = MarketCalendar((Closure(t, t + MINUTE, t),))
    closed.feed(Quote(t, 2010, 2010.02))
    assert closed.events[-1]["reason"] == "MARKET_CLOSED_ENTRY"
    reopen, t = ready()
    reopen.calendar = MarketCalendar((Closure(t, t + 2 * MINUTE, t - MINUTE),))
    reopen.feed(Quote(t - timedelta(microseconds=1), 2010, 2010.02, t))
    assert reopen.position is None
    scheduled, t = ready("M1")
    scheduled.calendar = MarketCalendar((Closure(t + MINUTE, t + 3 * MINUTE, t),))
    scheduled.feed(Quote(t, 2010, 2010.02))
    scheduled.feed_minute(candle(t, 1, 2010, half_range=.03))
    sl = scheduled.position.plan.sl
    scheduled.feed(Quote(t + 3 * MINUTE, sl - .5, sl - .48))
    assert scheduled.events[-1]["reason"] == "STOP_GAP"
    assert scheduled.events[-1]["price"] == pytest.approx(sl - .5)


def test_known_signal_session_expiry_and_order():
    run, t = ready()
    run.pending = replace(run.pending, session_end=t + timedelta(seconds=5))
    q = Quote(t + timedelta(seconds=5), 2010, 2010.02)
    run.feed(q)
    assert run.events[-1]["reason"] == "SESSION_EXPIRED"
    with pytest.raises(ValueError, match="increase"):
        run.feed(q)


def test_portfolio_conflicts_mark_to_market_and_latched_limits():
    p = Portfolio()
    a, b = Request("a", "S01", "M5", 25), Request("b", "S02", "M5", 25)
    p.mark(START, 10000, 0)
    assert p.reserve(START, [b, a]) == {"a": None, "b": "POSITION_LIMIT"}
    p.mark(START, 10000, -100)
    p.release("a")
    p.mark(START, 10000, 0)
    assert p.reserve(START, [replace(a, order_id="c")]) == {"c": "LOSS_LOCKOUT"}
    monday = START + MINUTE * 5
    p.mark(monday, 10000, 0)
    assert p.reserve(monday, [replace(a, order_id="d", planned_loss=25.01)]) == {"d": "TRADE_RISK"}
    p.mark(monday, 10000, -300)
    p.mark(monday + DAY, 10000, 0)
    assert p.reserve(monday + DAY, [replace(a, order_id="e")]) == {"e": "LOSS_LOCKOUT"}
    next_week = monday + 7 * DAY
    p.mark(next_week, 10000, 0)
    assert p.reserve(next_week, [replace(a, order_id="f")]) == {"f": None}


def test_independent_trade_and_equity_oracles():
    trade = dict(opened=START, closed=START + MINUTE, risk=10, mae=-3, mfe=10,
                 spread=1, slippage=.5, commission=.5, strategy="S01", timeframe="M5",
                 regime="TREND", session="London", direction="LONG", excursion_resolution="TICK_OBSERVED")
    trades = [dict(trade, net=n, gross=n + 2, executable_gross=n + 1) for n in (10, -4, -2, 0)]
    out = trade_metrics(trades)
    expected = dict(net_pnl=4, gross_pnl=8, midpoint_gross_pnl=12, win_rate=Fraction(1, 4), average_win=10,
                    average_loss=-3, expectancy_usd=1, expectancy_r=Fraction(1, 10),
                    profit_factor=Fraction(5, 3), consecutive_losses=2, mean_trade_seconds=60,
                    spread=4, slippage=2, commission=2, average_mae=-3, average_mfe=10)
    for key, value in expected.items():
        assert out[key] == pytest.approx(float(value))
    assert breakdown(trades)["direction"]["LONG"] == out
    assert trade_metrics(trades[:1])["profit_factor_status"] == "UNBOUNDED"
    assert trade_metrics(trades[1:3])["profit_factor"] == 0
    assert trade_metrics([])["win_rate"] is None
    marks = [(START + i * DAY, equity) for i, equity in enumerate((100, 120, 108, 108, 120))]
    out = equity_metrics(marks)
    # Peak/trough ratios and sample variance computed independently with exact rationals.
    returns = [Fraction(1, 5), Fraction(-1, 10), Fraction(0), Fraction(1, 9)]
    center = sum(returns) / 4
    var = (sum(r ** 2 for r in returns) - 4 * center ** 2) / 3
    assert out["sharpe"] == pytest.approx(float(center) * sqrt(365 / var))
    assert out["sortino"] == pytest.approx(float(center) * sqrt(365) / .05)
    assert out["max_drawdown"] == pytest.approx(.10)
    assert out["drawdown_days"] == 3
    assert equity_metrics([(START, 100), (START + DAY, 100)])["sharpe"] is None
    assert exposure([(START, START + 2 * MINUTE), (START + MINUTE, START + 3 * MINUTE)],
                    START, START + 4 * MINUTE) == .75
    assert cost_stress(trades) == {"1.0": 1, "1.5": 0, "2.0": -1}


def test_split_gate_purge_warmup_and_selection():
    cfg = research_config()
    windows = list(folds(cfg))
    assert len(windows) == 8
    fold = windows[0]
    assert fold.train_start.year == 2022
    assert windows[-1].test_end == datetime(2025, 1, 1, tzinfo=UTC)
    a = Observation(fold.train_start, fold.train_start + DAY)
    crossing = Observation(fold.test_start - 2 * DAY, fold.test_start)
    b = Observation(fold.test_start + DAY, fold.test_end - DAY)
    crossing_end = Observation(fold.test_end - DAY, fold.test_end)
    rows = [b, crossing, a, crossing_end]
    assert partition(fold, rows, source="synthetic")[:2] == ([a], [b])
    warmup = warmup_inputs(fold, [b, crossing], availability=lambda o: o.available_at, source="synthetic")
    assert warmup == [crossing]
    assert run_fold(fold, rows, source="synthetic",
                    train_score=lambda train: {"z": 1, "a": 1} if train == (a,) else {},
                    test_score=lambda name, test: 7 if test == (b,) and name == "a" else 0)["score"] == 7

    def inaccessible():
        pytest.fail("qualification must run before accessing data")
        yield

    with pytest.raises(Blocked, match="QUALIFICATION"):
        partition(fold, inaccessible(), source="historical")
    with pytest.raises(Blocked, match="HOLDOUT"):
        qualification_gate("synthetic", holdout=True)


def test_statistics_oracles_and_insufficient_inputs():
    assert block_ci([4] * 15, block=5) == (4, 4)
    assert block_ci([4] * 14, block=5) == NOT_COMPUTABLE
    assert paired_deltas([2, 6], {"ablation": [0, 4], "sensitivity": [4, 6]}) == {
        "ablation": -2, "sensitivity": 1}
    assert deflated_sharpe([-.1, .1] * 20, [.1, .2], effective_trials=2) == NOT_COMPUTABLE
    # Independent normal integral via erf and bisection, and exact trial variance.
    def cdf(x):
        return (1 + erf(x / sqrt(2))) / 2

    lo, hi = 0, 3
    for _ in range(60):
        mid = (lo + hi) / 2
        if cdf(mid) < 1 - 1 / (2 * e):
            lo = mid
        else:
            hi = mid
    expected = cdf(-sqrt(39 / 40) * .5772156649015329 * (lo + hi) / 2)
    assert deflated_sharpe([-1, 1] * 20, [-.2, -.1, 0, .1, .2], effective_trials=2,
                           trial_periods_per_year=1) == pytest.approx(expected)
    # Identical cross-block ranking gives the top trial on every complementary set.
    assert pbo({str(i): [i] * 40 for i in range(5)})["probability"] == 0
    assert pbo({str(i): [i] * 39 for i in range(5)}) == NOT_COMPUTABLE
    assert pbo({str(i): [1] * 40 for i in range(5)})["probability"] == 1


def test_acceptance_proposal_fails_closed():
    cfg = research_config()["acceptance"]
    positive = dict(cfg, expectancy=1, expectancy_lower=.01, stress_expectancy=.01)
    assert evaluate(positive, cfg)[0] == "THRESHOLDS MET"
    result, criteria = evaluate(dict(positive, dsr=None, leakage=1), cfg)
    assert result == "THRESHOLDS NOT MET"
    assert criteria["dsr"] == "NOT COMPUTABLE" and criteria["leakage"] == "FAIL"


@pytest.mark.parametrize("timeframe", [5, 15])
@pytest.mark.parametrize("resolution", ["M1", "tick"])
def test_generated_end_to_end_all_v1_strategies(timeframe, resolution):
    signals = set()
    for strategy, scenario in enumerate(
            ["bullish_reclaim", "bollinger_reentry", "donchian_expansion", "london_only", "london_expansion"], 1):
        bars = list(fixtures(scenario, timeframe))
        run = Replay(load_config(), timeframe, f"S0{strategy}", initial_equity=10000,
                     news=clear_synthetic_news, resolution=resolution)
        for _, kind, event in generated_stream(bars, resolution):
            (run.feed_minute if kind == 0 else run.feed)(event)
        run.finish(bars[-1].closes_at)
        entries = [e for e in run.events if e["event"] == "ENTRY"]
        assert entries and all(e["observed_at"] >= e["signal_timestamp"] for e in entries)
        signals.add(run.engine.strategy_id)
    assert signals == {"S01", "S02", "S03", "S04", "S05"}
