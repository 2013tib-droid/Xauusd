"""Reproductions of the 03B/03C independent QA findings.

Each test asserts the EXPECTED behaviour and is a strict xfail at the audited
pins. A remediation turns it into an XPASS, which fails the run on purpose so
the finding register is updated rather than silently diverging.
"""
import inspect
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

FAILED = pytest.fail.Exception

from xauusd.research.config import EXPERIMENTS, TIMEFRAMES, load_config
from xauusd.research.market import Candle, OHLC, Quote
try:
    from xauusd.research.phase03c import protocol as P
    from xauusd.research.phase03c.execution import OpenTrade, Replay as Replay03C
    from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
    from xauusd.research.phase03c.walk_forward import Input, run_fold
    HAS_03C = True
except ImportError:  # 03B-only pin
    HAS_03C = False
BLOCKED = P.Blocked if HAS_03C else RuntimeError
needs_03c = pytest.mark.skipif(not HAS_03C, reason="03C not present at this pin")
from xauusd.research.replay import Execution
from xauusd.research.risk import NewsStatus, RiskGate

UTC = timezone.utc
CFG = load_config()
CLEAR = lambda t: NewsStatus.CLEAR  # noqa: E731
T0 = datetime(2024, 3, 5, 10, tzinfo=UTC)
SHA = "e" * 40


class _Sig:
    entry_at = timestamp = T0
    direction, session_end = "LONG", None
    feature_snapshot = {"atr": 2.0}
    strategy_id = source_strategy_id = "S01"
    regime, timeframe, config_hash = "TRENDING", "M15", "iqa"


def _c(t, minutes, o, h, l, c, sp=0.2):
    return Candle(t, t + timedelta(minutes=minutes), t + timedelta(minutes=minutes), OHLC(o, h, l, c),
                  OHLC(o + sp, h + sp, l + sp, c + sp))


# IQA-03BC-01 ------------------------------------------------------------------

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="IQA-03BC-01: 03B ignores an observed SL breach after a late open quote")
def test_03bc_01_legacy_observed_stop_breach_is_not_ignored():
    st = timedelta(minutes=15)
    ex = Execution(CFG, 15, 10_000.0, CLEAR)
    ex.on_quote(Quote(T0, 2000.0, 2000.2), _Sig())
    plan = ex.positions[0].plan
    ex.on_candle(_c(T0, 15, 2000, 2001, 1999.5, 2000.5))
    ex.on_quote(Quote(T0 + st, 2000.5, 2000.7, available_at=T0 + st + timedelta(seconds=1)), None)  # late
    ex.on_candle(_c(T0 + st, 15, 2000.5, 2003.5, 1990.0, 2003.0))  # bid low 1990 < SL 1997.2
    ex.on_quote(Quote(T0 + 2 * st, 2003.0, 2003.2), None)
    # Observed: DATA_GAP exit at 2003.0, balance +22.40. Expected: loss of at least the planned risk.
    assert ex.balance <= 10_000.0 - plan.planned_loss_usd + 1e-9


@needs_03c
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="IQA-03BC-01: 03C M1 ignores an observed SL breach after a late open quote")
def test_03bc_01_m1_observed_stop_breach_is_not_ignored():
    m = timedelta(minutes=1)
    r = Replay03C(CFG, 15, "S01", initial_equity=10_000.0, news=CLEAR, resolution="M1")
    q0 = Quote(T0, 2000.0, 2000.2)
    r.clock, r.opening, r.valuation = (T0, 2, T0, 0), q0, (2000.0, 2000.2)
    plan, _ = RiskGate(CFG, CLEAR).plan(T0, 2000.0, 2000.2, 1, 2.0, 10_000.0, 0, market_fill=True)
    r.position = OpenTrade(_Sig(), q0, plan, 1, T0)  # state as created by Replay._quote on entry
    r.feed_minute(_c(T0, 1, 2000, 2000.5, 1999.8, 2000.3))
    r.feed(Quote(T0 + m, 2000.3, 2000.5, available_at=T0 + m + timedelta(seconds=1)))  # late opening quote
    r.feed_minute(_c(T0 + m, 1, 2000.3, 2003.1, 1990.0, 2003.0))  # SL breach observed in M1 bar
    r.feed(Quote(T0 + 2 * m, 2003.0, 2003.2))
    assert r.trades[-1]["net"] <= -plan.planned_loss_usd + 1e-9


# IQA-03BC-02 ------------------------------------------------------------------

def _scenario_manifest():
    c = P.load_config()
    exe = ExecutionConfig(10_000.0, **c["execution"])
    return CandidateManifest.freeze([Candidate.freeze(f"{s}-M{t}", s, t, CFG, exe, source_sha=SHA)
                                     for s in EXPERIMENTS for t in TIMEFRAMES], source_sha=SHA)


@needs_03c
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="IQA-03BC-02: one open trade at the training cut voids the whole candidate")
def test_03bc_02_open_trade_at_cut_does_not_change_selection():
    from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
    fold = next(P.folds(P.load_config()))
    man = _scenario_manifest()
    winners = []
    for complete in (True, False):
        rows = {tf: scenario_inputs(fold.train_start, tf, scenario="donchian_expansion")
                + scenario_inputs(fold.train_start + timedelta(weeks=8), tf, scenario="london_only", complete=complete)
                for tf in TIMEFRAMES}
        winners.append(run_fold(fold, rows, source="synthetic", manifest=man)["winner"])
    # Observed: S05-M15 with the final position closed, S03-M15 when it is still open.
    assert winners[0] == winners[1]


@needs_03c
@pytest.mark.xfail(strict=True, raises=BLOCKED, reason="IQA-03BC-02 / F-08: fold 8 aborts instead of censoring at the holdout boundary")
def test_03bc_02_fold8_outcome_crossing_holdout_is_censored_not_fatal():
    fold = list(P.folds(P.load_config()))[-1]
    t = P.HOLDOUT_START - timedelta(minutes=15)
    bar = Candle(t, P.HOLDOUT_START, P.HOLDOUT_START, OHLC(2000, 2001, 1999, 2000), OHLC(2000.1, 2001.1, 1999.1, 2000.1))
    run_fold(fold, {15: [Input(bar, P.HOLDOUT_START + timedelta(hours=1))]}, source="synthetic",
             manifest=CandidateManifest.freeze([Candidate.freeze("S01-M15", "S01", 15, CFG, ExecutionConfig(1e4),
                                                                 source_sha=SHA)], source_sha=SHA))


# IQA-03BC-03 ------------------------------------------------------------------

@needs_03c
@pytest.mark.xfail(strict=True, raises=FAILED, reason="IQA-03BC-03: quarantine is a string label, not dataset provenance")
def test_03bc_03_unprovenanced_rows_are_refused():
    fold = next(P.folds(P.load_config()))
    t = fold.train_start + timedelta(days=10)
    # Arbitrary, non-generated prices presented as "synthetic": nothing binds rows to a generator or dataset hash.
    bar = Candle(t, t + timedelta(minutes=15), t + timedelta(minutes=15),
                 OHLC(1811.37, 1813.02, 1810.55, 1812.4), OHLC(1811.6, 1813.25, 1810.78, 1812.63))
    man = CandidateManifest.freeze([Candidate.freeze("S01-M15", "S01", 15, CFG, ExecutionConfig(1e4),
                                                     source_sha=SHA)], source_sha=SHA)
    with pytest.raises(P.Blocked):
        run_fold(fold, {15: [Input(bar, bar.available_at)]}, source="synthetic", manifest=man)


# IQA-03BC-04 ------------------------------------------------------------------

@needs_03c
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="IQA-03BC-04: walk-forward hard-codes CONSTANT_CLEAR news; rulebook §7 blackout absent")
def test_03bc_04_walk_forward_accepts_point_in_time_news():
    assert "news" in inspect.signature(run_fold).parameters


# IQA-03BC-05 ------------------------------------------------------------------

@needs_03c
@pytest.mark.xfail(strict=True, raises=FAILED, reason="IQA-03BC-05: candidate enumeration unbounded and not bound to the frozen v1 config")
def test_03bc_05_manifest_rejects_unregistered_parameter_grid():
    exe = ExecutionConfig(1e4)
    grid = [Candidate.freeze(f"S01-M15-v{i:03d}", "S01", 15, replace(CFG, stop_atr=0.5 + i / 100), exe,
                             source_sha=SHA) for i in range(200)]
    with pytest.raises(ValueError):
        CandidateManifest.freeze(grid, source_sha=SHA)


@needs_03c
@pytest.mark.xfail(strict=True, raises=AssertionError, reason="IQA-03BC-05: statistics block (seed, bootstrap, PBO) is never read by any runner")
def test_03bc_05_statistics_configuration_is_consumed():
    root = Path(P.__file__).resolve().parents[1]
    src = "\n".join(p.read_text() for p in root.rglob("*.py") if p.name != "statistics.py")
    assert all(name in src for name in ('"seed"', "bootstrap_draws", "pbo_blocks", "block_ci(", "deflated_sharpe("))
