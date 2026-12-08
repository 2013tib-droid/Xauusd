"""Adversarial integration tests using generated market events only."""

from dataclasses import FrozenInstanceError, replace
from datetime import timedelta

import pytest

from xauusd.research.config import load_config as load_strategy
from xauusd.research.market import Quote
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import (
    Blocked, HOLDOUT_START, digest, folds, formal_qualification, load_config,
)
from xauusd.research.phase03c.walk_forward import Input, run_fold
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs

SHA = "a" * 40
DEFAULT_FOLDS = tuple(folds(load_config()))
FOLD = DEFAULT_FOLDS[1]
TEST_START = FOLD.test_start + FOLD.embargo
ONE_US = timedelta(microseconds=1)


def candidate(strategy="S01", execution=None):
    return Candidate.freeze(f"{strategy}-M15", strategy, 15, load_strategy(),
                            execution or ExecutionConfig(10_000), source_sha=SHA)


def freeze(*entries):
    return CandidateManifest.freeze(entries, source_sha=SHA)


def test_manifest_seal_snapshot_and_order():
    a, b = candidate(), candidate("S02")
    manifest = freeze(b, a)
    payload = manifest.as_dict()
    assert payload == freeze(a, b).as_dict()
    assert manifest.manifest_hash == digest({k: v for k, v in payload.items() if k != "manifest_hash"})
    with pytest.raises(FrozenInstanceError):
        a.strategy_config_json = "{}"
    with pytest.raises(ValueError, match="outside frozen family"):
        freeze(replace(a, candidate_id="variant"))
    with pytest.raises(ValueError, match="outside frozen family"):
        freeze(candidate(execution=ExecutionConfig(1)))
    with pytest.raises(ValueError):
        freeze(a, a)
    with pytest.raises(ValueError, match="configuration hash mismatch"):
        freeze(replace(a, strategy_config_json="{}"))
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        replace(manifest, candidates=(b,)).validate()


def test_historical_and_holdout_refused_before_input_access():
    class Unreadable:
        def __getitem__(self, key):
            pytest.fail("input consumed before gate")

    manifest = freeze(candidate())
    for source, holdout, message in (
        ("historical", False, "HISTORICAL_QUALIFICATION_UNAVAILABLE"),
        ("synthetic", True, "FINAL_HOLDOUT_LOCKED"),
    ):
        with pytest.raises(Blocked, match=message):
            run_fold(FOLD, Unreadable(), source=source, manifest=manifest, holdout=holdout)
    with pytest.raises(Blocked, match="UNAPPROVED_FOLD"):
        run_fold(replace(FOLD, test_end=HOLDOUT_START), Unreadable(), source="synthetic", manifest=manifest)


def test_synthetic_content_news_training_isolation_and_floor():
    from xauusd.research.phase03c.inputs import NewsFixture, Scenario

    recipes = (Scenario(FOLD.train_start), Scenario(TEST_START + timedelta(weeks=1)))
    rows = [row for recipe in recipes for row in scenario_inputs(recipe.anchor, 15)]
    manifest = freeze(candidate(), candidate("S02"))
    news = NewsFixture.for_fold(FOLD)

    def run(data, *, recipe=recipes, news_fixture=news):
        return run_fold(FOLD, {15: data}, source="synthetic", manifest=manifest,
                        dataset=recipe, news=news_fixture)

    with pytest.raises(Blocked, match="RECIPE_REQUIRED"):
        run(rows, recipe=None)
    with pytest.raises(Blocked, match="UNTRUSTED_NEWS_FIXTURE"):
        run(rows, news_fixture=None)
    with pytest.raises(Blocked, match="CONTENT_MISMATCH"):
        run(rows[:-1])
    result = run(rows)
    assert result == run(reversed(rows))
    assert result["winner"] is None and result["test"] is None
    assert any(0 < item["closed_trade_count"] < 30 for item in result["training"])
    for item in result["training"]:
        assert item["selection_status"] == "INSUFFICIENT_CLOSED_TRADES"
        assert item["account_initialization"]["open_positions"] == 0
        assert item["account_initialization"]["balance"] == 10_000
    training = scenario_inputs(recipes[0].anchor, 15)
    assert run(training, recipe=recipes[:1])["training"] == result["training"]
    assert result["run_manifest_hash"] == digest(result["run_manifest"])
    assert result["qualification"] == formal_qualification()
    assert result["statistics"]["pbo"] == "NOT COMPUTABLE"


def test_fold8_censors_boundary_candle_and_rejects_holdout_quote():
    from xauusd.research.market import Candle, OHLC
    from xauusd.research.phase03c.walk_forward import _inputs

    end = HOLDOUT_START
    bar = Candle(end - timedelta(minutes=15), end, end,
                 OHLC(2000, 2001, 1999, 2000), OHLC(2000.1, 2001.1, 1999.1, 2000.1))
    assert _inputs([Input(bar, end + timedelta(hours=1))], 15, DEFAULT_FOLDS[-1]) == []
    with pytest.raises(Blocked, match="FINAL_HOLDOUT_LOCKED"):
        _inputs([Input(Quote(end, 2000, 2000.1), end)], 15, DEFAULT_FOLDS[-1])


def test_news_cannot_use_future_publication():
    from xauusd.research.phase03c.inputs import NewsFixture
    from xauusd.research.risk import NewsStatus

    start = FOLD.train_start
    published = start + timedelta(minutes=5)
    end = published + timedelta(minutes=5)
    fixture = NewsFixture(start, end, ((published, start, end),))
    assert fixture(published - ONE_US) is NewsStatus.CLEAR
    assert fixture(published) is NewsStatus.BLOCKED
    assert fixture(end) is NewsStatus.UNKNOWN
