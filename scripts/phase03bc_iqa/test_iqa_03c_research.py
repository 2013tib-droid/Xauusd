"""Phase 03C independent QA: folds, partition, leakage, isolation, registry,
execution boundaries, metrics, statistics and portfolio limits."""
import json
import math
import os
import subprocess
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from random import Random
from statistics import NormalDist, mean, stdev

import pytest

from iqa_gen import UTC, bars, minute_path, wf_inputs
from xauusd.research.config import load_config as load_strategy
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.phase03c import protocol as P
from xauusd.research.phase03c.execution import Replay
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.metrics import equity_metrics, exposure, trade_metrics
from xauusd.research.phase03c.portfolio import Limits, Portfolio, Request
from xauusd.research.phase03c.statistics import block_ci, cost_stress, deflated_sharpe, pbo
from xauusd.research.phase03c.walk_forward import Input, run_fold
from xauusd.research.risk import NewsStatus

CFG = load_strategy()
PCFG = P.load_config()
EXE = ExecutionConfig(10_000.0, **PCFG["execution"])
SHA = "c" * 40
FOLDS = list(P.folds(PCFG))
TICKS = (0, 30)


def manifest(ids=("S01", "S04", "S05"), cfg=CFG, sha=SHA):
    return CandidateManifest.freeze([Candidate.freeze(f"{s}-M15", s, 15, cfg, EXE, source_sha=sha) for s in ids],
                                    source_sha=sha)


def block(seed, start, days):
    return wf_inputs(minute_path(seed, 1440 * days, regime_every=240), start, 15, tick_seconds=TICKS)


@lru_cache(maxsize=None)
def fold_rows(k=0):
    f = FOLDS[k]
    train = block(21, f.train_start + timedelta(days=156), 3)
    warm = block(22, f.test_start - timedelta(days=5), 6)  # spans embargo and warmup window
    test = block(23, f.test_start + timedelta(days=8), 3)
    return tuple(train), tuple(warm), tuple(test)


def run(k=0, rows=None, man=None):
    rows = rows if rows is not None else sum(fold_rows(k), ())
    return run_fold(FOLDS[k], {15: list(rows)}, source="synthetic", manifest=man or manifest())


@lru_cache(maxsize=None)
def base(k=0):
    return run(k)


def shift_prices(row, k):
    e = row.event
    if isinstance(e, Quote):
        return Input(Quote(e.timestamp, round(e.bid + k, 2), round(e.ask + k, 2), e.available_at), row.outcome_end,
                     row.sequence)
    move = lambda o: OHLC(*(round(x + k, 2) for x in (o.open, o.high, o.low, o.close)))  # noqa: E731
    return Input(replace(e, bid=move(e.bid), ask=move(e.ask)), row.outcome_end, row.sequence)


# ---------------------------------------------------------------- fold construction

def test_fold_schedule_matches_independent_calendar():
    exp, start = [], datetime(2023, 1, 1, tzinfo=UTC)
    while start < datetime(2025, 1, 1, tzinfo=UTC):
        end = datetime(start.year + (start.month + 2) // 12, (start.month + 2) % 12 + 1, 1, tzinfo=UTC)
        exp.append((start.replace(year=start.year - 1), start, end))
        start = end
    assert [(f.train_start, f.test_start, f.test_end) for f in FOLDS] == exp
    assert len(FOLDS) == 8 and FOLDS[-1].test_end == P.HOLDOUT_START
    for a, b in zip(FOLDS, FOLDS[1:]):
        assert a.test_end == b.test_start  # contiguous, non-overlapping test slices
    assert all(f.embargo == timedelta(days=1) and f.warmup == timedelta(days=7) for f in FOLDS)


@pytest.mark.parametrize("mutate", [
    lambda c: c["holdout"].__setitem__(0, "2025-02-01"),
    lambda c: c["validation"].__setitem__(1, "2025-02-01"),
    lambda c: c["development"].__setitem__(0, "2022-06-01"),
    lambda c: c["walk_forward"].__setitem__("embargo_days", -1),
    lambda c: c["validation"].__setitem__(0, "2023-01-15"),
])
def test_fold_config_tampering_rejected(mutate):
    cfg = json.loads(json.dumps(PCFG))
    mutate(cfg)
    with pytest.raises((ValueError, P.Blocked)):
        list(P.folds(cfg))


def test_partition_matches_independent_oracle():
    rng = Random(5)
    f = FOLDS[3]
    lo, hi = f.train_start - timedelta(days=10), f.test_end + timedelta(days=10)
    obs = []
    for _ in range(4000):
        a = lo + (hi - lo) * rng.random()
        obs.append(P.Observation(a, a + timedelta(hours=rng.choice((0, 0.5, 30, 60)))))
    train, test, warm = P.partition(f, obs, source="synthetic")
    te, ts = f.test_start - f.embargo, f.test_start + f.embargo
    assert sorted(map(id, train)) == sorted(id(o) for o in obs if f.train_start <= o.available_at and o.outcome_end < te)
    assert sorted(map(id, test)) == sorted(id(o) for o in obs if ts <= o.available_at and o.outcome_end < f.test_end)
    assert sorted(warm) == sorted(o.available_at for o in obs if ts - f.warmup <= o.available_at < ts)
    assert not {id(o) for o in train} & {id(o) for o in test}
    assert max(o.outcome_end for o in train) < te <= ts <= min(o.available_at for o in test)


# ---------------------------------------------------------------- gates and registry bypass

@pytest.mark.parametrize("source", ["historical", "Synthetic", "synthetic ", None, b"synthetic"])
def test_non_synthetic_labels_blocked(source):
    with pytest.raises(P.Blocked):
        run_fold(FOLDS[0], {15: []}, source=source, manifest=manifest())


def test_holdout_flag_and_holdout_rows_blocked():
    with pytest.raises(P.Blocked, match="FINAL_HOLDOUT_LOCKED"):
        run_fold(FOLDS[0], {15: []}, source="synthetic", manifest=manifest(), holdout=True)
    late = block(1, P.HOLDOUT_START - timedelta(hours=1), 1)
    with pytest.raises(P.Blocked, match="FINAL_HOLDOUT_LOCKED"):
        run_fold(FOLDS[7], {15: late}, source="synthetic", manifest=manifest())


def test_unapproved_fold_blocked():
    f = FOLDS[2]
    for bad in (replace(f, test_end=f.test_end + timedelta(days=1)), replace(f, embargo=timedelta(0)),
                replace(f, warmup=timedelta(days=30)), (f.train_start, f.test_start, f.test_end)):
        with pytest.raises(P.Blocked, match="UNAPPROVED_FOLD"):
            run_fold(bad, {15: []}, source="synthetic", manifest=manifest())


def _tamper(man, **changes):
    entries = list(man.candidates)
    entries[0] = replace(entries[0], **changes)
    return CandidateManifest(man.source_sha, tuple(entries), man.manifest_hash)


@pytest.mark.parametrize("change", [
    dict(strategy_config_json=Candidate.freeze("x", "S01", 15, replace(CFG, stop_atr=0.5), EXE, source_sha=SHA)
         .strategy_config_json),
    dict(strategy_id="S06"), dict(strategy_id="S02"), dict(timeframe=1), dict(candidate_id="../evil"),
    dict(source_sha="d" * 40), dict(execution_config_hash="0" * 64),
])
def test_manifest_tampering_rejected(change):
    with pytest.raises(ValueError):
        run_fold(FOLDS[0], {15: []}, source="synthetic", manifest=_tamper(manifest(), **change))


def test_manifest_structural_bypass_rejected():
    m = manifest()
    with pytest.raises(ValueError):
        CandidateManifest.freeze(list(m.candidates) + [m.candidates[0]], source_sha=SHA)
    other = Candidate.freeze("Z-M15", "S01", 15, CFG, ExecutionConfig(5_000.0), source_sha=SHA)
    with pytest.raises(ValueError):
        CandidateManifest.freeze(list(m.candidates) + [other], source_sha=SHA)
    with pytest.raises(ValueError):
        run_fold(FOLDS[0], {15: []}, source="synthetic", manifest=m.as_dict())
    object.__setattr__(m, "candidates", m.candidates[:2])
    with pytest.raises(ValueError):
        m.validate()
    with pytest.raises(ValueError):
        manifest().resolve("S03-M15")
    with pytest.raises(ValueError):
        CandidateManifest.freeze([Candidate.freeze("a", "S01", 15, CFG, EXE, source_sha="HEAD")], source_sha="HEAD")


def test_duplicate_event_identity_rejected():
    rows = list(fold_rows()[0][:50])
    with pytest.raises(ValueError, match="duplicate"):
        run_fold(FOLDS[0], {15: rows + [rows[10]]}, source="synthetic", manifest=manifest())


def test_outcome_before_availability_rejected():
    r = fold_rows()[0][5]
    with pytest.raises(ValueError):
        run_fold(FOLDS[0], {15: [Input(r.event, r.available_at - timedelta(seconds=1))]}, source="synthetic",
                 manifest=manifest())


# ---------------------------------------------------------------- leakage and isolation

def test_fixture_is_material():
    b = base()
    assert any(a["closed_trade_count"] for a in b["training"])
    assert b["winner"] and b["test"]["closed_trade_count"] >= 1 and b["test"]["warmup_candles"] > 0


def test_test_period_perturbation_cannot_change_training_or_selection():
    train, warm, test = fold_rows()
    cut = FOLDS[0].test_start - FOLDS[0].embargo
    moved = [shift_prices(r, 40) if r.available_at >= cut else r for r in warm + test]
    out = run(rows=train + tuple(moved))
    assert out["training"] == base()["training"] and out["winner"] == base()["winner"]
    assert out["test"]["trace_hash"] != base()["test"]["trace_hash"]


def test_old_training_perturbation_cannot_change_test_when_winner_same():
    train, warm, test = fold_rows()
    out = run(rows=tuple(shift_prices(r, -25) for r in train) + warm + test)
    assert out["training"] != base()["training"]
    assert out["winner"] == base()["winner"] and out["test"] == base()["test"]


def test_warmup_feeds_features_only_and_starts_flat():
    t = base()["test"]
    init = t["account_initialization"]
    assert init["equity"] == init["balance"] == 10_000.0 and init["open_positions"] == 0
    assert init["pending_orders"] == 0 and init["closed_trades"] == 0 and init["recorded_events"] == 0
    assert t["first_entry"]["observed_at"] >= (FOLDS[0].test_start + FOLDS[0].embargo).isoformat()
    assert t["first_entry"]["plan"]["equity"] == 10_000.0 and t["first_entry"]["trade_id"] == 1


def test_fold_runs_are_order_independent_and_repeatable():
    a = run(1)
    run(0)  # unrelated fold and manifest activity in between
    run(rows=sum(fold_rows(0), ()), man=manifest(("S01",)))
    assert run(1) == a
    assert run(0, man=manifest(("S05", "S04", "S01"))) == base()  # manifest order canonicalised


def test_candidate_attempts_are_isolated_from_each_other():
    solo = {c: run(man=manifest((c,)))["training"][0] for c in ("S01", "S04", "S05")}
    for row in base()["training"]:
        assert row == solo[row["strategy_id"]]


SCRIPT = """
import os,sys,json
sys.path.insert(0,os.environ['IQA_CANDIDATE_ROOT']); sys.path.insert(1,os.environ['IQA_DIR'])
import test_iqa_03c_research as T
from xauusd.research.phase03c.protocol import digest
print(digest(json.loads(json.dumps(T.run(), default=str))))
"""


def test_output_digest_independent_of_hash_seed():
    env = dict(os.environ, IQA_DIR=str(Path(__file__).parent))
    outs = {subprocess.run([sys.executable, "-c", SCRIPT], env=dict(env, PYTHONHASHSEED=s), capture_output=True,
                           text=True, check=True, cwd=str(Path(__file__).parent)).stdout.strip().splitlines()[-1]
            for s in ("1", "2", "4242")}
    assert len(outs) == 1


# ---------------------------------------------------------------- execution boundaries

def _signal_replay(resolution="tick"):
    """Drive a real v1 signal on independent bars and return the replay at its pending entry."""
    path = minute_path(23, 1440 * 3, regime_every=240)
    rows = wf_inputs(path, datetime(2023, 1, 9, tzinfo=UTC), 15, tick_seconds=TICKS, with_m1=resolution == "M1")
    rows.sort(key=lambda r: r.order)
    rep = Replay(CFG, 15, "S05", initial_equity=1e4, news=lambda t: NewsStatus.CLEAR, resolution=resolution)
    for i, r in enumerate(rows):
        (rep.feed_minute if r.kind == "minute" else rep.feed)(r.event)
        if rep.pending is not None:
            return rep, rows[i + 1:]
    raise AssertionError("fixture produced no signal")


@pytest.mark.parametrize("delay,filled", [(59.999999, True), (60, False), (60.000001, False)])
def test_entry_wait_boundary(delay, filled):
    rep, rest = _signal_replay()
    t = rep.pending.entry_at + timedelta(seconds=delay)
    rep.feed(Quote(t, 2000.0, 2000.05))
    assert (rep.position is not None) == filled


def test_m1_bar_touching_both_levels_exits_at_stop():
    rep, rest = _signal_replay("M1")
    for r in rest:
        if rep.position is not None:
            break
        (rep.feed_minute if r.kind == "minute" else rep.feed)(r.event)
    p = rep.position
    t = rep.opening.timestamp
    o = rep.opening
    sp = round(o.ask - o.bid, 2)
    hi, lo = max(p.plan.sl, p.plan.tp) + 5, min(p.plan.sl, p.plan.tp) - 5
    bar = Candle(t, t + timedelta(minutes=1), t + timedelta(minutes=1),
                 OHLC(o.bid, hi, lo, o.bid), OHLC(o.ask, hi + sp, lo + sp, o.ask))
    rep.feed_minute(bar)
    ex = rep.events[-1]
    assert ex["reason"] == "STOP" and ex["ambiguous"] is True and ex["fallback"] == "TICK_ORDER_UNAVAILABLE"
    assert math.isclose(rep.trades[-1]["net"], -p.plan.planned_loss_usd, rel_tol=1e-9)


def test_tick_gap_forces_data_gap_exit():
    rep, rest = _signal_replay()
    q = next(r.event for r in rest if isinstance(r.event, Quote))
    rep.feed(q)
    assert rep.position is not None
    t = q.timestamp + timedelta(seconds=61)
    rep.feed(Quote(t, q.bid, q.ask))
    assert rep.events[-1]["reason"] == "DATA_GAP" and rep.position is None


# ---------------------------------------------------------------- metrics and statistics

def _marks(rets, start=datetime(2023, 1, 2, tzinfo=UTC)):
    eq, out = 10_000.0, [(start, 10_000.0)]
    for i, r in enumerate(rets, 1):
        eq *= 1 + r
        out.append((start + timedelta(days=i), eq))
    return out


@pytest.mark.parametrize("ppy", [365, 252])
def test_sharpe_sortino_known_answer_and_annualization_honoured(ppy):
    rets = [0.001, -0.002, 0.003, 0.0, 0.0015, -0.0005, 0.002]
    m = equity_metrics(_marks(rets), periods_per_year=ppy)
    got = [r for _, r in m["daily_returns"]]
    assert all(math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-15) for a, b in zip(got, rets))
    assert math.isclose(m["sharpe"], mean(got) / stdev(got) * math.sqrt(ppy), rel_tol=1e-12)
    dd = math.sqrt(sum(min(r, 0) ** 2 for r in got) / len(got))
    assert math.isclose(m["sortino"], mean(got) / dd * math.sqrt(ppy), rel_tol=1e-12)


def test_drawdown_known_answer():
    m = equity_metrics(_marks([0.1, -0.2, 0.05, 0.2]))
    assert math.isclose(m["max_drawdown"], 0.2, rel_tol=1e-12)


def test_equity_metrics_reject_gapped_calendar():
    marks = _marks([0.01, 0.01, 0.01])
    del marks[2]
    with pytest.raises(ValueError):
        equity_metrics(marks)


def test_exposure_union_known_answer():
    s = datetime(2023, 1, 2, tzinfo=UTC)
    h = lambda n: s + timedelta(hours=n)  # noqa: E731
    assert math.isclose(exposure([(h(1), h(3)), (h(2), h(4)), (h(6), h(7))], s, h(10)), 0.4)


def test_block_bootstrap_seeded_and_sane():
    rng = Random(3)
    xs = [rng.gauss(0.5, 1) for _ in range(400)]
    a, b = block_ci(xs, block=5, seed=0), block_ci(xs, block=5, seed=0)
    assert a == b and block_ci(xs, block=5, seed=20261206) != a
    lo, hi = a
    assert lo < mean(xs) < hi and 0.12 < hi - lo < 0.28  # ~2*1.96/sqrt(400) = 0.196
    assert block_ci([1.5] * 30, block=5) == (1.5, 1.5)
    assert block_ci(xs[:12], block=5) == "NOT COMPUTABLE"


def _dsr_reference(returns, trials, n, ppy):
    trials = [s / math.sqrt(ppy) for s in trials]
    m = mean(returns)
    sd = stdev(returns)
    psd = math.sqrt(sum((r - m) ** 2 for r in returns) / len(returns))
    sr = m / sd
    g3 = sum(((r - m) / psd) ** 3 for r in returns) / len(returns)
    g4 = sum(((r - m) / psd) ** 4 for r in returns) / len(returns)
    z, g = NormalDist(), 0.5772156649015329
    sr0 = stdev(trials) * ((1 - g) * z.inv_cdf(1 - 1 / n) + g * z.inv_cdf(1 - 1 / (n * math.e)))
    return z.cdf((sr - sr0) * math.sqrt((len(returns) - 1) / (1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)))


def test_deflated_sharpe_matches_reference():
    rng = Random(8)
    r = [rng.gauss(0.0008, 0.01) for _ in range(250)]
    trials = [rng.gauss(0.5, 0.4) for _ in range(20)]
    got = deflated_sharpe(r, trials, effective_trials=10, trial_periods_per_year=365)
    assert math.isclose(got, _dsr_reference(r, trials, 10, 365), rel_tol=1e-9)
    assert deflated_sharpe(r, trials, effective_trials=10) == "NOT COMPUTABLE"
    assert deflated_sharpe(r, trials, effective_trials=10, trial_periods_per_year=252) != got


def test_pbo_known_answers():
    n = 80
    good = {f"c{i}": [0.01 * (i + 1)] * n for i in range(6)}
    assert pbo(good, blocks=8)["probability"] == 0.0
    # Each candidate is best in-sample exactly where it is worst out-of-sample.
    flip = {f"c{i}": [(1 if (k // 10) % 2 == i % 2 else -1) * (1 + i) for k in range(n)] for i in range(6)}
    assert pbo(flip, blocks=8)["probability"] > 0.5


def test_cost_stress_known_answer():
    t = [dict(net=10.0, spread=1.0, slippage=0.5, commission=0.5), dict(net=-4.0, spread=1.0, slippage=0.0, commission=1.0)]
    assert cost_stress(t) == {"1.0": 3.0, "1.5": 2.0, "2.0": 1.0}


def test_trade_metrics_reconciliation_and_duplicates():
    s = datetime(2023, 1, 2, tzinfo=UTC)
    t = dict(trade_id=1, opened=s, closed=s + timedelta(hours=1), net=-12.0, risk=12.0, executable_gross=-10.0,
             slippage=1.0, commission=1.0, mae=-15.0, mfe=2.0, gross=-9.0, spread=1.0, excursion_resolution="TICK_OBSERVED")
    assert trade_metrics([t])["expectancy_r"] == -1.0
    for bad in (dict(t, net=-11.0), dict(t, mae=1.0), dict(t, risk=0.0), dict(t, net=float("nan")),
                dict(t, closed=s - timedelta(1))):
        with pytest.raises(ValueError):
            trade_metrics([bad])
    with pytest.raises(ValueError):
        trade_metrics([t, dict(t)])


# ---------------------------------------------------------------- portfolio / drawdown controls

def test_daily_loss_lockout_exact_boundary():
    s = datetime(2023, 1, 2, 9, tzinfo=UTC)
    for eq, locked in ((9_900.0, True), (9_900.01, False)):
        p = Portfolio()
        p.mark(s, 10_000.0, 0.0)
        p.mark(s + timedelta(hours=1), eq, 0.0)
        d = p.reserve(s + timedelta(hours=1), [Request("a", "S01", "M15", 10.0)])
        assert (d["a"] == "LOSS_LOCKOUT") == locked
    p = Portfolio()
    p.mark(s, 10_000.0, 0.0)
    p.mark(s + timedelta(hours=1), 9_850.0, 0.0)
    p.mark(s + timedelta(hours=2), 10_100.0, 0.0)  # recovery within the day does not unlock
    assert p.reserve(s + timedelta(hours=2), [Request("b", "S01", "M15", 1.0)])["b"] == "LOSS_LOCKOUT"
    p.mark(s + timedelta(days=1), 10_100.0, 0.0)  # next UTC day unlocks
    assert p.reserve(s + timedelta(days=1), [Request("c", "S01", "M15", 1.0)])["c"] is None


def test_weekly_lockout_and_trade_cap_boundaries():
    s = datetime(2023, 1, 2, 9, tzinfo=UTC)  # Monday
    p, eq = Portfolio(), 10_000.0
    p.mark(s, eq, 0.0)
    for d in range(1, 5):  # -0.8% per day: never a daily lock, -3.16% for the week by Friday
        eq = round(eq * 0.992, 2)
        p.mark(s + timedelta(days=d), eq, 0.0)
        assert p.periods[0][2] is False
        expect = "LOSS_LOCKOUT" if d == 4 else None
        assert p.reserve(s + timedelta(days=d), [Request(f"w{d}", "S01", "M15", 1.0)])[f"w{d}"] == expect
        if expect is None:
            p.release(f"w{d}")
    p = Portfolio()
    p.mark(s, 10_000.0, 0.0)
    d = p.reserve(s, [Request("x", "S01", "M15", 25.0), Request("y", "S02", "M15", 25.0)])
    assert d == {"x": None, "y": "POSITION_LIMIT"}
    p.release("x")
    assert p.reserve(s, [Request("z", "S01", "M15", 25.000001)])["z"] == "TRADE_RISK"
    assert p.reserve(s, [Request("x", "S01", "M15", 1.0)])["x"] == "DUPLICATE_ORDER"


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True, "1"])
def test_portfolio_invalid_marks_rejected_without_mutation(bad):
    p = Portfolio()
    s = datetime(2023, 1, 2, tzinfo=UTC)
    p.mark(s, 10_000.0, 0.0)
    snap = (p.clock, p.equity, list(p.periods))
    with pytest.raises((ValueError, TypeError)):
        p.mark(s + timedelta(hours=1), bad, 0.0)
    assert (p.clock, p.equity, list(p.periods)) == snap
    with pytest.raises(ValueError):
        p.mark(s - timedelta(hours=1), 10_000.0, 0.0)


def test_selection_known_answer_and_tie_break():
    assert P.select({"b": 1.0, "a": 1.0, "c": 0.5, "d": float("nan"), "e": None, "f": float("inf")}) == "a"
    assert P.select({"x": -2.0, "y": -1.0}) == "y" and P.select({}) is None and P.select({"z": None}) is None
    b = base()
    tied = [a["candidate_id"] for a in b["training"] if a["score"] == max(x["score"] for x in b["training"]
                                                                          if x["score"] is not None)]
    assert b["winner"] == min(tied)
    assert b["selection_reason"] == ("HIGHEST_TRAINING_SCORE_ASCENDING_ID_TIE_BREAK" if len(tied) > 1
                                     else "HIGHEST_TRAINING_SCORE")


def test_resealed_manifest_with_tampered_config_rejected():
    """Attacker swaps a candidate's config JSON and recomputes the manifest seal."""
    m = manifest()
    evil = Candidate.freeze("x", "S01", 15, replace(CFG, stop_atr=0.5), EXE, source_sha=SHA).strategy_config_json
    entries = (replace(m.candidates[0], strategy_config_json=evil),) + m.candidates[1:]
    resealed = CandidateManifest(SHA, entries, P.digest(CandidateManifest._payload(SHA, entries)))
    with pytest.raises(ValueError, match="hash mismatch"):
        resealed.validate()
