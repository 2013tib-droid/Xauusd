"""Adversarial integration tests using generated market events only."""

from dataclasses import FrozenInstanceError, replace
from datetime import timedelta
import json
from pathlib import Path

import pytest
from jsonschema import validate

from xauusd.research.config import load_config as load_strategy
from xauusd.research.market import Quote
from xauusd.research.phase03c.execution import Replay
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.protocol import (
    Blocked, HOLDOUT_START, digest, evaluate, folds, formal_qualification, load_config,
)
from xauusd.research.phase03c.walk_forward import Input, run_fold
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
from xauusd.research.synthetic import clear_synthetic_news

SHA = "a" * 40
DEFAULT_FOLDS = tuple(folds(load_config()))
FOLD = DEFAULT_FOLDS[1]
TEST_START = FOLD.test_start + FOLD.embargo
ONE_US = timedelta(microseconds=1)


def candidate(name="a", strategy="S01", config=None, execution=None):
    return Candidate.freeze(name, strategy, 15, config or load_strategy(),
                            execution or ExecutionConfig(10_000), source_sha=SHA)


def freeze(*entries):
    return CandidateManifest.freeze(entries, source_sha=SHA)


def quote(stamp, *, end=None):
    return Input(Quote(stamp, 2000.0, 2000.02), end or stamp)


def run(rows, *entries, fold=FOLD):
    return run_fold(fold, {15: rows}, source="synthetic", manifest=freeze(*entries))


@pytest.fixture(scope="module")
def training():
    return scenario_inputs(FOLD.train_start, 15)


@pytest.fixture(scope="module")
def testing():
    return scenario_inputs(TEST_START, 15)


def test_repeat_order_and_unrelated_prior_run(training, testing):
    rows = training + testing
    entry = candidate()
    other_fold = DEFAULT_FOLDS[2]
    other_rows = scenario_inputs(other_fold.train_start, 15)
    forward = [run(rows, entry), run(other_rows, entry, fold=other_fold)]
    # Change a preceding run's input and account configuration.
    assert run(rows, candidate(execution=ExecutionConfig(2000))) != forward[0]
    backward = [run(other_rows, entry, fold=other_fold), run(reversed(rows), entry)]
    assert forward == backward[::-1]
    assert forward[0] == run(rows, entry)


def test_candidates_and_test_account_start_clean_after_real_losses(training, testing):
    result = run(training + testing, candidate("b"), candidate("a"))
    first, second = result["training"]
    assert first["terminal_balance"] != 10_000
    assert result["winner"] == "a"
    assert result["selection_reason"] == "HIGHEST_TRAINING_SCORE_ASCENDING_ID_TIE_BREAK"
    assert first["trace_hash"] == second["trace_hash"]
    assert second["trace_hash"] == run(training, candidate("b"))["training"][0]["trace_hash"]
    for attempt in (first, second, result["test"]):
        assert attempt["account_initialization"] == dict(
            equity=10_000, balance=10_000, open_positions=0, pending_orders=0,
            realized_pnl=0, closed_trades=0, recorded_events=0, next_trade_id=1,
            clock=None, valuation=None, opening_quote=None,
            risk_lockout="NOT_APPLICABLE_STANDALONE")
        assert attempt["first_entry"]["trade_id"] == 1
        assert attempt["first_entry"]["plan"]["equity"] == 10_000


def test_open_losing_candidate_cannot_contaminate_winner_or_test(training, testing):
    rows = training + testing
    bad = candidate("0-bad", execution=ExecutionConfig(10_000, tick_gap_seconds=86400))
    # The terminal quote is after a gap but before the time stop for the larger gap setting.
    result = run(rows, candidate(), bad, candidate("undefined", "S02"))
    attempts = {row["candidate_id"]: row for row in result["training"]}
    assert result["training_attempt_count"] == 3
    assert attempts["0-bad"]["status"] == "UNSUCCESSFUL"
    assert attempts["0-bad"]["terminal_open_positions"] == 1
    assert attempts["undefined"]["status"] == "UNDEFINED_SCORE"
    assert result["test"]["candidate_id"] == "a"
    assert result["test"] == run(rows, candidate())["test"]


def test_warmup_cannot_score_even_with_trade_trigger(training):
    # Move an actionable scenario wholly into the seven days before scoring.
    start = TEST_START - timedelta(days=7)
    fixture = scenario_inputs(start, 15)
    end = max(row.available_at for row in fixture)
    shift = TEST_START - timedelta(minutes=5) - end

    def shifted(row):
        event = row.event
        if isinstance(event, Quote):
            event = replace(event, timestamp=event.timestamp + shift)
        else:
            event = replace(event, opens_at=event.opens_at + shift, closes_at=event.closes_at + shift,
                            available_at=event.available_at + shift)
        return replace(row, event=event, outcome_end=row.outcome_end + shift)

    # Preserve the candle grid and put the final warmup quote strictly before the boundary.
    shift -= timedelta(seconds=shift.total_seconds() % 900)
    warmup = [shifted(row) for row in fixture]
    assert min(row.available_at for row in warmup) >= start
    assert max(row.available_at for row in warmup) < TEST_START
    oracle = Replay(load_strategy(), 15, "S01", initial_equity=10_000, news=clear_synthetic_news)
    for row in warmup:
        oracle.feed(row.event)
    assert oracle.trades  # Identical warmup inputs would trade if fed to execution.
    outcome = run(training + warmup + [quote(TEST_START)], candidate())["test"]
    assert outcome["warmup_candles"] > 200
    assert outcome["scoring_events"] == 1
    assert outcome["closed_trade_count"] == 0 and outcome["first_entry"] is None
    assert outcome["terminal_open_positions"] == 0
    assert outcome["terminal_balance"] == 10_000
    assert outcome["status"] == "UNDEFINED_SCORE"


def test_test_suffix_cannot_change_selection(training, testing):
    entries = (candidate("a"), candidate("b"), candidate("unused", "S02"))
    original = run(training + testing, *entries)
    modified = run(training + testing[:1], *entries)
    assert original["training"] == modified["training"]
    assert original["winner"] == modified["winner"] == "a"
    assert original["selection_reason"] == modified["selection_reason"]
    assert original["test"]["input_hash"] != modified["test"]["input_hash"]
    assert original["test"]["score"] != modified["test"]["score"]


def test_manifest_schema_freeze_snapshot_and_canonical_order():
    cfg = load_strategy()
    a, z = candidate(config=cfg), candidate("z")
    manifest = freeze(z, a)
    schema = Path(__file__).resolve().parents[1] / "schemas/phase_03c_walk_forward_manifest.v1.schema.json"
    payload = manifest.as_dict()
    validate(payload, json.loads(schema.read_text()))
    assert payload == freeze(a, z).as_dict()
    assert manifest.manifest_hash == digest({k: v for k, v in payload.items() if k != "manifest_hash"})
    assert a.strategy_config_hash == cfg.hash
    with pytest.raises(FrozenInstanceError):
        a.strategy_config_json = "{}"
    payload["candidates"][0]["strategy_config_json"] = "{}"
    assert manifest.resolve("a").strategy_config_json != "{}"


def test_external_and_duplicate_candidates_are_rejected_before_replay():
    entry = candidate()
    with pytest.raises(ValueError, match="unregistered"):
        freeze(entry).resolve("external")
    with pytest.raises(ValueError, match="duplicate"):
        freeze(entry, candidate(strategy="S02"))
    with pytest.raises(ValueError, match="invalid candidate identity"):
        freeze(replace(entry, strategy_id="external"))
    with pytest.raises(ValueError, match="same initial equity"):
        freeze(entry, candidate("b", execution=ExecutionConfig(1)))


@pytest.mark.parametrize("field", ["strategy_config_json", "execution_config_json",
                                  "strategy_config_hash", "execution_config_hash"])
def test_config_mutation_and_hash_mismatch(field):
    entry = candidate()
    changed = replace(entry, **{field: "{}"})
    with pytest.raises(ValueError, match="configuration hash mismatch"):
        freeze(changed)
    with pytest.raises(ValueError, match="manifest hash mismatch"):
        replace(freeze(entry), candidates=(candidate(strategy="S02"),)).validate()


def test_historical_source_and_holdout_gate_precede_input_access():
    class Unreadable:
        def __getitem__(self, key):
            pytest.fail("input consumed before gate")
    manifest = freeze(candidate())
    with pytest.raises(Blocked, match="HISTORICAL_QUALIFICATION_UNAVAILABLE"):
        run_fold(FOLD, Unreadable(), source="historical", manifest=manifest)
    with pytest.raises(Blocked, match="FINAL_HOLDOUT_LOCKED"):
        run_fold(FOLD, Unreadable(), source="synthetic", manifest=manifest, holdout=True)
    with pytest.raises(Blocked, match="UNAPPROVED_FOLD"):
        run_fold(replace(FOLD, test_end=HOLDOUT_START), Unreadable(),
                 source="synthetic", manifest=manifest)
    with pytest.raises(Blocked, match="FINAL_HOLDOUT_LOCKED"):
        run([quote(HOLDOUT_START)], candidate())
    with pytest.raises(Blocked, match="FINAL_HOLDOUT_LOCKED"):
        run([quote(FOLD.train_start, end=HOLDOUT_START)], candidate())


def test_purge_embargo_and_exclusive_end(training, testing):
    entry = candidate()
    cutoff = FOLD.test_start - FOLD.embargo
    last = FOLD.test_end
    only_valid = training + testing + [quote(cutoff - ONE_US), quote(TEST_START), quote(last - ONE_US)]
    baseline = run(only_valid, entry)
    extraneous = [quote(cutoff - 2 * ONE_US, end=cutoff), quote(cutoff),
                  quote(TEST_START - ONE_US), quote(last - 2 * ONE_US, end=last), quote(last)]
    assert run(only_valid + extraneous, entry) == baseline
    assert baseline["training"][0]["scoring_events"] == len(training) + 1
    assert baseline["test"]["scoring_events"] == len(testing) + 2


def test_each_default_fold_and_synthetic_qualification_gate():
    records = [run([quote(fold.train_start), quote(fold.test_start + fold.embargo)],
                   candidate(), fold=fold) for fold in DEFAULT_FOLDS]
    assert len({row["fold_id"] for row in records}) == 8
    assert all(row["training_attempt_count"] == 1 and row["winner"] is None
               and row["test"] is None for row in records)
    thresholds = load_config()["acceptance"]
    metrics = dict(thresholds, expectancy=1, expectancy_lower=1, stress_expectancy=1)
    assert evaluate(metrics, thresholds)[0] == "THRESHOLDS MET"
    assert {row["qualification"] for row in records} == {formal_qualification()} == {"NO QUALIFIED STRATEGY"}


def test_m1_execution_on_owned_accounts():
    entry = candidate(execution=ExecutionConfig(10_000, resolution="M1"))
    training = scenario_inputs(FOLD.train_start, 15, resolution="M1")
    testing = scenario_inputs(TEST_START, 15, resolution="M1")
    result = run(training + testing, entry)
    assert result["training"][0]["scoring_events"] == len(training)
    assert result["test"]["scoring_events"] == len(testing)
    assert result["test"]["first_entry"]["resolution"] == "M1"
    assert result["test"]["first_entry"]["plan"]["equity"] == 10_000
