"""Acceptance for the v2 research contract using generated, provenance-bound rows."""

from dataclasses import replace
from datetime import timedelta
from statistics import mean

import pytest

from xauusd.research.config import load_config as strategy_config
from xauusd.research.market import Candle, OHLC
from xauusd.research.phase03c.inputs import NewsFixture, Scenario
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import Blocked, HOLDOUT_START, folds, load_config, select
from xauusd.research.phase03c.statistics import NOT_COMPUTABLE
from xauusd.research.phase03c.walk_forward import Input, _statistics, run_fold
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
from xauusd.research.risk import NewsStatus

FOLDS = tuple(folds(load_config()))
SHA = "1" * 40
WEEK = timedelta(weeks=1)


def manifest(*strategies):
    return CandidateManifest.freeze(
        [Candidate.freeze(f"{name}-M5", name, 5, strategy_config(), ExecutionConfig(10_000),
                          source_sha=SHA) for name in strategies], source_sha=SHA,
    )


def rows(recipes):
    return [row for recipe in recipes for row in scenario_inputs(
        recipe.anchor, 5, scenario=recipe.name, resolution=recipe.resolution, complete=recipe.complete,
    )]


def evaluate(fold, recipes, candidates, *, events=None, news=None):
    return run_fold(fold, {5: rows(recipes) if events is None else events}, source="synthetic",
                    manifest=candidates, dataset=recipes,
                    news=NewsFixture.for_fold(fold) if news is None else news)


@pytest.fixture(scope="module")
def dense():
    f = FOLDS[0]
    # One actual S01 and S05 trade per week. Leave margin across the embargo.
    train = tuple(Scenario(f.train_start + i * WEEK) for i in range(30))
    test = (Scenario(f.test_start - timedelta(days=9)), Scenario(f.test_start + 2 * WEEK))
    return f, train, test, evaluate(f, train + test, manifest("S05", "S01"))


def test_selection_at_floor_tie_break_and_realized_statistics(dense):
    f, train, test, result = dense
    assert result["winner"] == "S01-M5"
    assert result["selection_reason"] == "HIGHEST_TRAINING_SCORE_ASCENDING_ID_TIE_BREAK"
    assert result["training_attempt_count"] == 2
    assert [a["closed_trade_count"] for a in result["training"]] == [30, 30]
    assert result["training"][0]["score"] == result["training"][1]["score"] > 0
    for candidate in result["statistics"]["candidates"].values():
        assert candidate["status"] == "AVAILABLE"
        assert candidate["mean_daily_return_ci"] != NOT_COMPUTABLE
        assert candidate["dsr"] == NOT_COMPUTABLE
    below = evaluate(f, train[:-1] + test, manifest("S01"))
    assert below["training"][0]["closed_trade_count"] == 29
    assert below["winner"] is below["test"] is None
    assert select({"A": -1, "B": 2, "C": 1}) == "B"


def test_test_period_perturbation_and_warmup_isolation(dense):
    f, train, test, result = dense
    changed = evaluate(f, train + (test[0], replace(test[1], name="bearish_reclaim")),
                       manifest("S01", "S05"))
    assert changed["winner"] == result["winner"]
    assert changed["training"] == result["training"]
    assert changed["test"]["trace_hash"] != result["test"]["trace_hash"]
    replay = result["test"]
    assert replay["closed_trade_count"] >= 1
    assert replay["warmup_candles"] > 0
    initial = replay["account_initialization"]
    assert initial["balance"] == initial["equity"] == 10_000
    for key in ("open_positions", "pending_orders", "closed_trades", "recorded_events"):
        assert initial[key] == 0
    entry = replay["first_entry"]
    assert entry["trade_id"] == 1 and entry["plan"]["equity"] == 10_000
    assert entry["observed_at"] >= replay["scoring_start"]


def test_training_perturbation_and_attempt_isolation(dense):
    f, train, test, result = dense
    changed = evaluate(f, (replace(train[0], name="bearish_reclaim"), *train[1:], *test),
                       manifest("S01"))
    assert changed["winner"] == result["winner"]
    assert changed["training"][0]["trace_hash"] != result["training"][0]["trace_hash"]
    assert changed["test"] == result["test"]
    sample = train[:1]
    a = evaluate(f, sample, manifest("S01"))
    b = evaluate(f, sample, manifest("S05", "S01"), events=list(reversed(rows(sample))))
    assert b["training"][0] == a["training"][0]
    assert b == evaluate(f, sample, manifest("S01", "S05"))


def test_provenance_and_input_validation_before_replay():
    f = FOLDS[0]
    recipes = (Scenario(f.train_start),)
    inputs = rows(recipes)
    candidates = manifest("S01")
    with pytest.raises(ValueError, match="duplicate event identity"):
        evaluate(f, recipes, candidates, events=inputs + [inputs[0]])
    with pytest.raises(ValueError, match="precedes observation"):
        evaluate(f, recipes, candidates, events=[replace(inputs[0], outcome_end=inputs[0].available_at - WEEK)])
    quote = inputs[0].event
    with pytest.raises(Blocked, match="SYNTHETIC_CONTENT_MISMATCH"):
        evaluate(f, recipes, candidates, events=[replace(inputs[0], event=replace(quote, bid=quote.bid - .001)),
                                                 *inputs[1:]])
    with pytest.raises(Blocked, match="UNREGISTERED_SYNTHETIC_RECIPE"):
        evaluate(f, (replace(recipes[0], name="unregistered"),), candidates, events=inputs)
    assert evaluate(f, recipes, candidates)["run_manifest"]["dataset"]


def test_fold8_exclusive_boundary_and_holdout_lock():
    f = FOLDS[7]
    recipes = (Scenario(f.train_start),)
    series = OHLC(2000, 2001, 1999, 2000)
    bar = Candle(HOLDOUT_START - timedelta(minutes=5), HOLDOUT_START, HOLDOUT_START, series, series)
    inputs = rows(recipes)
    crossing = Input(bar, HOLDOUT_START + WEEK)
    candidates = manifest("S01")
    assert evaluate(f, recipes, candidates, events=inputs + [crossing]) == evaluate(f, recipes, candidates)
    post_cut = replace(bar, opens_at=bar.closes_at, closes_at=bar.closes_at + timedelta(minutes=5),
                       available_at=bar.closes_at + timedelta(minutes=5))
    with pytest.raises(Blocked, match="FINAL_HOLDOUT_LOCKED"):
        evaluate(f, recipes, candidates, events=inputs + [Input(post_cut, post_cut.available_at)])
    with pytest.raises(Blocked, match="FINAL_HOLDOUT_LOCKED"):
        run_fold(f, {}, source="synthetic", manifest=candidates, holdout=True)


def test_open_tail_preserves_completed_trade_score():
    f = FOLDS[0]
    recipes = (Scenario(f.train_start), Scenario(f.train_start + 8 * WEEK, complete=False))
    censored = evaluate(f, recipes, manifest("S01"))["training"][0]
    complete = evaluate(f, recipes[:1], manifest("S01"))["training"][0]
    assert censored["censored_open_trade_count"] == 1
    assert censored["closed_trade_count"] == complete["closed_trade_count"] == 1
    assert censored["score"] == complete["score"]
    assert censored["selection_status"] == "INSUFFICIENT_CLOSED_TRADES"


def test_news_evidence_has_half_open_point_in_time_boundaries():
    f = FOLDS[0]
    fixture = NewsFixture.for_fold(f)
    published, start, end = fixture.windows[0]
    assert fixture(start - timedelta(microseconds=1)) is NewsStatus.CLEAR
    assert fixture(start) is NewsStatus.BLOCKED
    assert fixture(end) is NewsStatus.CLEAR
    assert fixture(f.test_end) is NewsStatus.UNKNOWN
    shifted = replace(fixture, windows=((start + timedelta(minutes=1), start, end),))
    assert shifted(start) is NewsStatus.CLEAR
    assert shifted(start + timedelta(minutes=1)) is NewsStatus.BLOCKED
    assert published < start
    with pytest.raises(Blocked, match="UNTRUSTED_NEWS_FIXTURE"):
        evaluate(f, (Scenario(f.train_start),), manifest("S01"), news=shifted)


def test_full_family_statistics_accepts_aligned_nonconstant_days():
    attempts = []
    for index in range(10):
        values = [(((day * (index + 3)) % 23) - 11 + index / 2) / 10_000 for day in range(83)]
        attempts.append(dict(candidate_id=f"trial-{index}", closed_trade_count=80, failure_reason=None,
                             daily_realized_returns=values))
    centers = [mean(a["daily_realized_returns"]) for a in attempts]
    result = _statistics(attempts, aligned_family=True)
    assert result["pbo"]["combinations"] == 70
    for candidate, center in zip(result["candidates"].values(), centers):
        assert 0 <= candidate["dsr"] <= 1
        interval = candidate["mean_daily_return_ci"]
        assert interval[0] < center < interval[1]
