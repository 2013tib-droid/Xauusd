"""Independent adversarial checks using generated or in-memory fixtures."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
from fractions import Fraction
from itertools import combinations
from math import inf, log, nan, sqrt
from random import Random
from statistics import NormalDist

import pytest

from test_phase_03c import DAY, MINUTE, START, ready
from xauusd.research.market import Quote, UTC
from xauusd.research.phase03c.metrics import equity_metrics, trade_metrics
from xauusd.research.phase03c.portfolio import Portfolio, Request
from xauusd.research.phase03c.protocol import (
    Blocked, Observation, evaluate, folds, load_config, partition, warmup_inputs,
)
from xauusd.research.phase03c.statistics import (
    NOT_COMPUTABLE, block_ci, cost_stress, deflated_sharpe, pbo,
)


def passing_metrics():
    return dict(load_config()["acceptance"], expectancy=1, expectancy_lower=1,
                stress_expectancy=1)


def test_synthetic_threshold_result_has_no_qualification_authority():
    result, criteria = evaluate(dict(passing_metrics(), qualified=True, source="historical",
                                    lineage={"verified": True}, source_sha="a" * 40,
                                    config_hash="b" * 64, experiment_id="c" * 64,
                                    oos_evidence={"verified": True}), load_config()["acceptance"])
    assert result == "THRESHOLDS MET"
    assert set(criteria.values()) == {"PASS"}


@pytest.mark.parametrize("key,value", [("drawdown", -.1), ("dsr", 1.01),
                                       ("trades", 300.5), ("leakage", False)])
def test_invalid_acceptance_metric_domains(key, value):
    _, criteria = evaluate(dict(passing_metrics(), **{key: value}), load_config()["acceptance"])
    assert criteria[key] == NOT_COMPUTABLE


@pytest.mark.parametrize("key,value", [("drawdown", -1), ("dsr", 1.1),
                                       ("trades", -1), ("profit_factor", nan)])
def test_invalid_thresholds(key, value):
    with pytest.raises(ValueError):
        evaluate({}, dict(load_config()["acceptance"], **{key: value}))


def test_arbitrary_fold_refused_before_observation_iteration():
    last = list(folds(load_config()))[-1]
    forged = replace(last, test_end=last.test_end + DAY)

    def inaccessible():
        pytest.fail("forged fold accessed observations")
        yield

    for source in ("synthetic", {"synthetic": True}, "historical"):
        with pytest.raises(Blocked):
            partition(forged, inaccessible(), source=source)
        with pytest.raises(Blocked):
            warmup_inputs(forged, inaccessible(), availability=lambda x: x, source=source)


def test_config_cannot_move_holdout_boundary():
    cfg = deepcopy(load_config())
    cfg["validation"][1] = cfg["holdout"][0] = "2025-04-01"
    with pytest.raises(Blocked):
        list(folds(cfg))


def test_eight_folds_exact_purge_and_embargo():
    windows = list(folds(load_config()))
    expected = [(datetime(y - 1, m, 1, tzinfo=UTC), datetime(y, m, 1, tzinfo=UTC))
                for y in (2023, 2024) for m in (1, 4, 7, 10)]
    assert [(f.train_start, f.test_start) for f in windows] == expected
    assert [f.test_end for f in windows] == [s for _, s in expected[1:]] + [
        datetime(2025, 1, 1, tzinfo=UTC)]
    epsilon = timedelta(microseconds=1)
    for f in windows:
        def same(t):
            return Observation(t, t)
        purged = Observation(f.train_start, f.test_start - DAY)
        train = same(f.test_start - DAY - epsilon)
        test = same(f.test_start + DAY)
        embargo = same(test.available_at - epsilon)
        unobservable = Observation(test.available_at, f.test_end)
        rows = [unobservable, test, train, embargo, purged, same(f.test_end)]
        assert partition(f, rows, source="synthetic")[:2] == ([train], [test])


def test_m1_conflicting_opening_cannot_close_same_minute_position():
    run, t = ready("M1")
    run.feed(Quote(t, 2010, 2010.02), sequence=1)
    sl = run.position.plan.sl
    with pytest.raises(ValueError):
        run.feed(Quote(t, sl - 1, sl - .98), sequence=2)
    assert run.position is not None and not run.trades


def test_bad_native_sequence_rejected_without_mutation():
    run, t = ready()
    before = run.clock
    with pytest.raises(ValueError):
        run.feed(Quote(t, 2010, 2010.02), sequence=nan)
    assert run.clock == before and not run.trades and run.position is None


@pytest.mark.parametrize("offset,entry", [(59.999999, True), (60, False), (60.000001, False)])
def test_expiry_is_exclusive(offset, entry):
    run, t = ready()
    run.feed(Quote(t + timedelta(seconds=offset), 2010, 2010.02))
    assert (run.position is not None) is entry
    if not entry:
        assert run.events[-1]["reason"] == "ENTRY_QUOTE_MISSING"


def test_portfolio_decimal_boundary_and_pending_reservation():
    p = Portfolio()
    p.mark(START, 100, -10.8)
    a = Request("a", "S01", "M5", .223)
    b = replace(a, order_id="b")
    expected = (Fraction("100") - Fraction("10.8")) / 400
    assert expected == Fraction(str(a.planned_loss))
    assert p.reserve(START, [b, a]) == {"a": None, "b": "POSITION_LIMIT"}
    p.release("a")
    assert p.reserve(START, [a]) == {"a": "DUPLICATE_ORDER"}
    with pytest.raises(ValueError):
        p.reserve(START - MINUTE, [b])
    with pytest.raises(ValueError):
        p.mark(START - MINUTE, 100, 0)


def test_portfolio_decimal_loss_boundary():
    p = Portfolio()
    p.mark(START, .1, 0)
    p.mark(START + MINUTE, .1, -.001)
    assert p.reserve(START + MINUTE, [Request("x", "S01", "M5", .0001)]) == {
        "x": "LOSS_LOCKOUT"}


def trade():
    return dict(opened=START, closed=START + MINUTE, risk=10, mae=-1, mfe=2,
                spread=1, slippage=.5, commission=.5, net=1, gross=3,
                executable_gross=2, excursion_resolution="TICK_OBSERVED")


@pytest.mark.parametrize("change", [dict(risk=0), dict(risk=-1), dict(risk=nan),
                                    dict(net=inf), dict(closed=START - MINUTE),
                                    dict(mae=1), dict(net=2)])
def test_invalid_trade_record(change):
    with pytest.raises(ValueError):
        trade_metrics([dict(trade(), **change)])


def test_duplicates_and_metric_overflow():
    with pytest.raises(ValueError):
        trade_metrics([trade(), trade()])
    with pytest.raises(ValueError):
        equity_metrics([(START, 1e-300), (START + DAY, 1e300)])


def test_seeded_circular_bootstrap_independent_oracle():
    xs = [7, -2, 3, 0, -4, 1, 10, 2, -8, 1, 3]
    rng = Random(17)
    extended = xs * 2
    samples = []
    for _ in range(101):
        starts = [rng.randrange(len(xs)) for _ in range(4)]
        values = sum((extended[i:i + 3] for i in starts), [])[:len(xs)]
        samples.append(sum(values) / len(xs))
    assert block_ci(xs, block=3, draws=101, seed=17) == tuple(sorted(samples)[i] for i in (2, 97))


def test_dsr_requires_declared_trial_units_and_matches_skewed_oracle():
    xs = [-1, 0, 0, 0, 3] * 8
    trials = [-.2, -.1, 0, .1, .2]
    assert deflated_sharpe(xs, trials, effective_trials=3) == NOT_COMPUTABLE
    normal = NormalDist()
    center = Fraction(sum(xs), len(xs))
    m2, m3, m4 = [sum((x - center) ** n for x in xs) / len(xs) for n in (2, 3, 4)]
    sr = center / sqrt(m2 * len(xs) / (len(xs) - 1))
    skew, kurtosis = m3 / float(m2)**1.5, m4 / m2**2
    gamma = .5772156649015329
    from math import e
    benchmark = sqrt(.025) * ((1 - gamma) * normal.inv_cdf(2/3)
                              + gamma * normal.inv_cdf(1 - 1/(3*e)))
    expected = normal.cdf((sr - benchmark) * sqrt(39 / (1 - skew*sr + (kurtosis-1)*sr**2/4)))
    assert deflated_sharpe(xs, [x * sqrt(365) for x in trials], effective_trials=3,
                           trial_periods_per_year=365) == pytest.approx(expected)
    assert deflated_sharpe([1] * 40, trials, effective_trials=3,
                           trial_periods_per_year=1) == NOT_COMPUTABLE


def test_cscv_complement_ranking_and_ties():
    panel = {"a": [3, 1, 0, 0], "b": [3, 0, 1, 0], "c": [0, 3, 0, 1],
             "d": [0, 0, 3, 1], "e": [1, 1, 1, 1]}
    logits = []
    for left in combinations(range(4), 2):
        right = set(range(4)) - set(left)
        winner = min(panel, key=lambda name: (-sum(panel[name][i] for i in left), name))
        scores = {name: sum(row[i] for i in right) for name, row in panel.items()}
        ordering = sorted(scores.values())
        ranks = [i for i, x in enumerate(ordering, 1) if x == scores[winner]]
        rank = Fraction(sum(ranks), len(ranks))
        logits.append(log(rank / (6 - rank)))
    matrix = {name: [v for v in row for _ in range(5)] for name, row in panel.items()}
    result = pbo(matrix, blocks=4)
    assert result["combinations"] == 6
    assert result["probability"] == sum(x <= 0 for x in logits) / 6
    assert result["median_logit"] == pytest.approx(sum(sorted(logits)[2:4]) / 2)
    with pytest.raises(ValueError):
        pbo(dict(matrix, a=[1] * 19), blocks=4)


def test_cost_stress_missing_component_is_not_computable():
    assert cost_stress([dict(trade(), commission=None)]) == NOT_COMPUTABLE


def test_portfolio_float_cancellation_at_exact_risk_boundary():
    p = Portfolio()
    p.mark(START, .03, -.02)
    assert p.reserve(START, [Request("tiny", "S01", "M5", .000025)]) == {"tiny": None}


def test_malformed_portfolio_mark_preserves_account():
    p = Portfolio()
    p.mark(START, 100, 0)
    with pytest.raises(ValueError):
        p.mark(START + MINUTE, True, 0)
    assert p.clock == START and p.equity == 100


def test_non_grid_m1_open_does_not_advance_clock():
    run, t = ready("M1")
    before = run.clock
    with pytest.raises(ValueError):
        run.feed(Quote(t + timedelta(seconds=1), 2010, 2010.02))
    assert run.clock == before


def test_overflowing_pbo_panel_rejects_unrepresentable_block_sum():
    with pytest.raises(ValueError):
        pbo({str(i): [1e308] * 40 for i in range(5)})


@pytest.mark.parametrize("resolution", ["tick", "M1"])
def test_prefix_invariance_and_standalone_signal_oracle(resolution):
    from xauusd.research.config import load_config as strategy_config
    from xauusd.research.phase03c.registry import generated_stream
    from xauusd.research.signals import SignalEngine
    from xauusd.research.synthetic import clear_synthetic_news, fixtures

    cfg = strategy_config()
    warm, signal_time = ready(resolution)
    bars = [b for b in fixtures("bullish_reclaim", 5)
            if signal_time - 5 * MINUTE <= b.opens_at < signal_time + 10 * MINUTE]
    stream = [(t, k, e) for t, k, e in generated_stream(bars, resolution)
              if t >= signal_time and (t != signal_time or k == 2)]

    def account():
        return ready(resolution)[0]

    def advance(run, kind, event):
        (run.feed_minute if kind == 0 else run.feed)(event)

    replay = account()
    signal_only = SignalEngine(cfg, 5, "S01", clear_synthetic_news)
    for bar in fixtures("bullish_reclaim", 5):
        if bar.available_at > signal_time:
            break
        standalone = signal_only.on_candle(bar, equity=10000, positions=0)
    assert standalone == warm.signals[-1]
    history = []
    for _, kind, event in stream:
        equity, positions = replay.balance, int(replay.position is not None)
        advance(replay, kind, event)
        if kind == 1:
            assert replay.signals[-1] == signal_only.on_candle(event, equity=equity,
                                                              positions=positions)
        history.append((deepcopy(replay.events), deepcopy(replay.trades),
                        list(replay.signals), replay.equity()))
    assert any(event["event"] == "ENTRY" for event in replay.events)
    for i, prefix_state in enumerate(history, 1):
        prefix = account()
        for _, kind, event in stream[:i]:
            advance(prefix, kind, event)
        assert (prefix.events, prefix.trades, prefix.signals, prefix.equity()) == prefix_state
        for prefix_items, final_items in zip(prefix_state[:3], history[-1][:3]):
            assert prefix_items == final_items[:len(prefix_items)]


@pytest.mark.parametrize("scenario,side", [("bullish_reclaim", 1), ("bearish_reclaim", -1)])
@pytest.mark.parametrize("stop_first", [True, False])
def test_tick_oracle_sequence_cost_and_excursions(scenario, side, stop_first):
    from xauusd.research.config import load_config as strategy_config

    cfg = replace(strategy_config(), slippage=.04, commission_per_lot=7)
    replay, t = ready(scenario=scenario, cfg=cfg)
    replay.feed(Quote(t, 2010, 2010.02))
    plan = replay.position.plan
    stamp = t + timedelta(seconds=1)
    levels = [plan.sl - side * .2, plan.tp + side * .2]
    if not stop_first:
        levels.reverse()
    q = lambda x: Quote(stamp, x, x + .02) if side > 0 else Quote(stamp, x - .02, x)
    replay.feed(q(levels[0]), sequence=41)
    before = deepcopy(replay.trades)
    replay.feed(q(levels[1]), sequence=42)
    assert replay.trades == before
    with pytest.raises(ValueError):
        replay.feed(q(levels[0]), sequence=42)
    trade = replay.trades[0]
    amount = plan.lot * 100
    stop_fill = levels[0] - side * .04
    actual_exit = stop_fill if stop_first else plan.tp
    assert trade["net"] == pytest.approx(side * (actual_exit - plan.reference_price) * amount
                                         - 7 * plan.lot)
    excursion = side * (levels[0] - plan.reference_price) * amount
    assert trade["mae"] == pytest.approx(min(-.06 * amount, excursion))
    assert trade["mfe"] == pytest.approx(max(0, excursion))


def test_tick_deadline_with_continuous_coverage_and_missing_coverage():
    from xauusd.research.config import load_config as strategy_config

    cfg = replace(strategy_config(), max_hold_minutes=15, slippage=.04)
    timed, t = ready(cfg=cfg)
    timed.feed(Quote(t, 2010, 2010.02))
    for minute in range(1, 16):
        timed.feed(Quote(t + minute * MINUTE, 2010, 2010.02))
    assert timed.events[-1]["reason"] == "TIME_STOP"
    assert timed.events[-1]["price"] == pytest.approx(2009.96)
    gap, t = ready(cfg=cfg)
    gap.feed(Quote(t, 2010, 2010.02))
    gap.feed(Quote(t + MINUTE + timedelta(microseconds=1), 2010, 2010.02))
    assert gap.events[-1]["reason"] == "DATA_GAP"


def test_daily_drawdown_and_observed_intraday_drawdown_are_distinct():
    from xauusd.research.phase03c.metrics import observed_intraday_drawdown

    midnight = START.replace(hour=0, minute=0)
    marks = [(midnight, 100), (midnight + DAY, 100)]
    observed = [marks[0], (midnight + MINUTE, 125), (midnight + 2 * MINUTE, 75), marks[1]]
    assert equity_metrics(marks)["max_drawdown"] == 0
    assert observed_intraday_drawdown(observed) == pytest.approx(.4)


def test_qualification_has_no_caller_supplied_authority():
    from xauusd.research.phase03c.protocol import formal_qualification, qualification_gate

    for source in (None, "", "synthetic ", {"source": "synthetic"}, ["synthetic"], "historical"):
        with pytest.raises(Blocked):
            qualification_gate(source)
    with pytest.raises(Blocked):
        qualification_gate("synthetic", holdout=True)
    assert formal_qualification() == "NO QUALIFIED STRATEGY"


def test_selection_and_warmup_are_isolated_from_test_mutation():
    from xauusd.research.phase03c.protocol import run_fold

    fold = next(folds(load_config()))
    train = Observation(fold.train_start, fold.train_start)
    cutoff = fold.test_start + DAY
    warm = Observation(cutoff - MINUTE, cutoff + DAY)
    test = Observation(cutoff, cutoff)
    assert warmup_inputs(fold, [test, warm, train], availability=lambda x: x.available_at,
                         source="synthetic") == [warm]
    calls = []

    def train_score(rows):
        assert rows == (train,)
        calls.append("train")
        return {"b": 2, "a": 2, "bad": nan}

    def score(candidate, rows):
        assert candidate == "a"
        calls.append("test")
        return len(rows)

    assert run_fold(fold, [train, warm, test], source="synthetic", train_score=train_score,
                    test_score=score)["score"] == 1
    second = Observation(cutoff + MINUTE, cutoff + MINUTE)
    assert run_fold(fold, [second, test, warm, train], source="synthetic",
                    train_score=train_score, test_score=score)["score"] == 2
    assert calls == ["train", "test", "train", "test"]
