"""Independent delta QA for the 03BC remediation (synthetic only; no historical data, no holdout).

    IQA_CANDIDATE_ROOT=<checkout> python -m pytest -q scripts/coordinated_delta_iqa/research [--dense]
"""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from statistics import mean

import pytest

from xauusd.research.config import EXPERIMENTS, TIMEFRAMES, load_config
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.phase03c import protocol as P
from xauusd.research.phase03c import walk_forward as WF
from xauusd.research.phase03c.execution import OpenTrade, Replay as R3
from xauusd.research.phase03c.inputs import NewsFixture, Scenario
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.research.phase03c.statistics import NOT_COMPUTABLE, block_ci, pbo
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
from xauusd.research.replay import Execution
from xauusd.research.risk import NewsStatus, RiskGate

UTC = timezone.utc
CFG = load_config()
CLEAR = lambda t: NewsStatus.CLEAR  # noqa: E731
T0 = datetime(2024, 3, 5, 10, tzinfo=UTC)
M15, M1 = timedelta(minutes=15), timedelta(minutes=1)
W = timedelta(weeks=1)
SHA = "d" * 40
FOLDS = tuple(P.folds(P.load_config()))


class Sig:
    entry_at = timestamp = T0
    direction, session_end = "LONG", None
    feature_snapshot = {"atr": 2.0}
    strategy_id = source_strategy_id = "S01"
    regime, timeframe, config_hash = "TRENDING", "M15", "dqa"


class SigShort(Sig):
    direction = "SHORT"


def bar(t, minutes, o, h, l, c, sp=0.2):
    return Candle(t, t + timedelta(minutes=minutes), t + timedelta(minutes=minutes),
                  OHLC(o, h, l, c), OHLC(o + sp, h + sp, l + sp, c + sp))


# ------------------------------------------------------------------------------ 03BC-01 stops
# Each case: (side, opening quote kind, opening bid, bar bid O/H/L/C, next timely bid) -> must lose >= planned.
LEGACY = {
    "long-late-touch": (1, "late", 2000.5, (2000.5, 2003.5, 1990.0, 2003.0), 2003.0),
    "short-late-touch": (-1, "late", 1999.5, (1999.5, 2010.0, 1999.0, 2001.0), 1997.0),
    "long-late-gap": (1, "late", 1995.0, (1995.0, 2003.5, 1990.0, 2003.0), 2003.0),
    "short-late-gap": (-1, "late", 2005.0, (2005.0, 2010.0, 1996.0, 1997.0), 1997.0),
    "long-late-ambiguous": (1, "late", 2000.5, (2000.5, 2010.0, 1990.0, 2003.0), 2003.0),
    "long-timely-ambiguous": (1, "timely", 2000.5, (2000.5, 2010.0, 1990.0, 2003.0), 2003.0),
}
RESIDUAL = {  # pre-existing sibling paths; not introduced by the remediation (DQA-R-01)
    "long-missing-open-quote": (1, "none", None, (2000.5, 2003.5, 1990.0, 2003.0), 2003.0),
    "long-late-quote-price-mismatch": (1, "late+0.1", 2000.6, (2000.5, 2003.5, 1990.0, 2003.0), 2003.0),
}


def run_legacy(side, kind, opening, ohlc, after):
    ex = Execution(CFG, 15, 10_000.0, CLEAR)
    ex.on_quote(Quote(T0, 2000.0, 2000.2), Sig() if side == 1 else SigShort())
    plan = ex.positions[0].plan
    ex.on_candle(bar(T0, 15, 2000, 2001, 1999.5, 2000.5) if side == 1 else bar(T0, 15, 2000, 2000.5, 1999, 1999.5))
    if kind.startswith("late"):
        ex.on_quote(Quote(T0 + M15, opening, opening + .2, available_at=T0 + M15 + timedelta(seconds=1)), None)
    elif kind == "timely":
        ex.on_quote(Quote(T0 + M15, opening, opening + .2), None)
    ex.on_candle(bar(T0 + M15, 15, *ohlc))
    ex.on_quote(Quote(T0 + 2 * M15, after, after + .2), None)
    return ex.balance - 10_000.0, plan


@pytest.mark.parametrize("case", sorted(LEGACY))
def test_03b_observed_breach_loses_at_least_planned(case):
    pnl, plan = run_legacy(*LEGACY[case])
    assert pnl <= -plan.planned_loss_usd + 1e-9


def test_03b_original_fixture_exact_numbers():
    pnl, plan = run_legacy(*LEGACY["long-late-touch"])
    assert round(plan.planned_loss_usd, 2) == 24.00 and round(pnl, 2) == -24.00


def test_03b_gap_fills_at_worse_executable_open_not_stop():
    pnl, plan = run_legacy(*LEGACY["long-late-gap"])
    assert pnl < -plan.planned_loss_usd - 1  # filled at the gapped bid open, not at SL


@pytest.mark.parametrize("case", sorted(RESIDUAL))
def test_03b_residual_breach_paths(case):
    pnl, plan = run_legacy(*RESIDUAL[case])
    assert pnl <= -plan.planned_loss_usd + 1e-9


def run_m1(side, kind, opening, ohlc, after):
    r = R3(CFG, 15, "S01", initial_equity=10_000.0, news=CLEAR, resolution="M1")
    q0 = Quote(T0, 2000.0, 2000.2)
    r.clock, r.opening, r.valuation = (T0, 2, T0, 0), q0, (2000.0, 2000.2)
    plan, _ = RiskGate(CFG, CLEAR).plan(T0, 2000.0, 2000.2, side, 2.0, 10_000.0, 0, market_fill=True)
    r.position = OpenTrade(Sig() if side == 1 else SigShort(), q0, plan, side, T0)
    r.feed_minute(bar(T0, 1, 2000, 2000.5, 1999.8, 2000.3))
    if kind.startswith("late"):
        r.feed(Quote(T0 + M1, opening, opening + .2, available_at=T0 + M1 + timedelta(seconds=1)))
    r.feed_minute(bar(T0 + M1, 1, *ohlc))
    r.feed(Quote(T0 + 2 * M1, after, after + .2))
    return r.trades[-1]["net"], plan


M1_CASES = {k: v for k, v in LEGACY.items() if v[1] == "late"}


@pytest.mark.parametrize("case", sorted(M1_CASES))
def test_03c_m1_observed_breach_loses_at_least_planned(case):
    side, kind, opening, ohlc, after = M1_CASES[case]
    if side == -1:
        ohlc = (opening, ohlc[1], ohlc[2], ohlc[3])
    net, plan = run_m1(side, kind, opening, ohlc, after)
    assert net <= -plan.planned_loss_usd + 1e-9


@pytest.mark.parametrize("case", sorted(RESIDUAL))
def test_03c_m1_residual_breach_paths(case):
    net, plan = run_m1(*RESIDUAL[case])
    assert net <= -plan.planned_loss_usd + 1e-9


def test_03c_tick_late_breach_then_recovery():
    r = R3(CFG, 15, "S01", initial_equity=10_000.0, news=CLEAR, resolution="tick")
    q0 = Quote(T0, 2000.0, 2000.2)
    r.clock, r.opening, r.valuation = (T0, 2, T0, 0), q0, (2000.0, 2000.2)
    plan, _ = RiskGate(CFG, CLEAR).plan(T0, 2000.0, 2000.2, 1, 2.0, 10_000.0, 0, market_fill=True)
    r.position = OpenTrade(Sig(), q0, plan, 1, T0)
    s = timedelta(seconds=10)
    r.feed(Quote(T0 + s, 2000.1, 2000.3))
    r.feed(Quote(T0 + 2 * s, 1990.0, 1990.2, available_at=T0 + 2 * s + timedelta(seconds=1)))
    r.feed(Quote(T0 + 3 * s, 2003.0, 2003.2))
    r.feed(Quote(T0 + 3 * s + 2 * M1, 2003.0, 2003.2))
    assert r.trades[-1]["net"] <= -plan.planned_loss_usd + 1e-9


def test_03c_m1_gap_fills_at_executable_open_not_stop():
    side, kind, opening, ohlc, after = M1_CASES["long-late-gap"]
    net, plan = run_m1(side, kind, opening, ohlc, after)
    assert net < -plan.planned_loss_usd - 1   # bid open 1995.0, below SL 1997.2


def test_03c_m1_late_target_only_is_not_credited():
    r = R3(CFG, 15, "S01", initial_equity=10_000.0, news=CLEAR, resolution="M1")
    q0 = Quote(T0, 2000.0, 2000.2)
    r.clock, r.opening, r.valuation = (T0, 2, T0, 0), q0, (2000.0, 2000.2)
    plan, _ = RiskGate(CFG, CLEAR).plan(T0, 2000.0, 2000.2, 1, 2.0, 10_000.0, 0, market_fill=True)
    r.position = OpenTrade(Sig(), q0, plan, 1, T0)
    r.feed_minute(bar(T0, 1, 2000, 2000.5, 1999.8, 2000.3))
    r.feed(Quote(T0 + M1, 2000.3, 2000.5, available_at=T0 + M1 + timedelta(seconds=1)))
    r.feed_minute(bar(T0 + M1, 1, 2000.3, 2010.0, 2000.0, 2003.0))   # TP touched, SL not
    assert not any(e["event"] == "EXIT" and e.get("reason") == "TARGET" for e in r.events)


def test_late_target_only_is_not_filled_optimistically():
    pnl, plan = run_legacy(1, "late", 2000.5, (2000.5, 2010.0, 2000.0, 2003.0), 2003.0)
    target_usd = (plan.tp - plan.reference_price) * plan.lot * 100
    assert pnl < target_usd  # never credited the unverified target


# --------------------------------------------------------------------------- manifest / family

def manifest(*names, tf=5):
    return CandidateManifest.freeze([Candidate.freeze(f"{n}-M{tf}", n, tf, CFG, ExecutionConfig(10_000),
                                                      source_sha=SHA) for n in names], source_sha=SHA)


def test_family_cap_and_allowlist():
    full = [Candidate.freeze(f"{s}-M{t}", s, t, CFG, ExecutionConfig(10_000), source_sha=SHA)
            for s in EXPERIMENTS for t in TIMEFRAMES]
    assert len(CandidateManifest.freeze(full, source_sha=SHA).candidates) == 10 == P.load_config()["selection"]["family_size"]
    with pytest.raises(ValueError):
        CandidateManifest.freeze(full + [full[0]], source_sha=SHA)  # 11th / duplicate identity
    with pytest.raises(ValueError):
        CandidateManifest.freeze([Candidate.freeze("S01-M15-alt", "S01", 15, CFG, ExecutionConfig(10_000),
                                                   source_sha=SHA)], source_sha=SHA)
    with pytest.raises(ValueError):
        CandidateManifest.freeze([Candidate.freeze("S01-M15", "S01", 15, replace(CFG, stop_atr=CFG.stop_atr + .1),
                                                   ExecutionConfig(10_000), source_sha=SHA)], source_sha=SHA)
    with pytest.raises(ValueError):
        CandidateManifest.freeze([Candidate.freeze("S01-M15", "S01", 15, CFG, ExecutionConfig(10_000, resolution="M1"),
                                                   source_sha=SHA)], source_sha=SHA)
    with pytest.raises(ValueError):
        CandidateManifest.freeze([Candidate.freeze("S01-M15", "S01", 15, CFG, ExecutionConfig(100),
                                                   source_sha=SHA)], source_sha=SHA)


# -------------------------------------------------------------------------- provenance / input

def rows(recipes, tf=5):
    return [r for x in recipes for r in scenario_inputs(x.anchor, tf, scenario=x.name,
                                                       resolution=x.resolution, complete=x.complete)]


def run(fold, recipes, man, events=None, news=None, **kw):
    return WF.run_fold(fold, {5: rows(recipes) if events is None else events}, source="synthetic", manifest=man,
                       dataset=recipes, news=NewsFixture.for_fold(fold) if news is None else news, **kw)


def test_provenance_refuses_resealed_and_partial_inputs():
    f = FOLDS[0]
    rec = (Scenario(f.train_start),)
    data = rows(rec)
    with pytest.raises(P.Blocked, match="SYNTHETIC_CONTENT_MISMATCH"):
        run(f, rec, manifest("S01"), events=data[:-1])                       # dropped row
    with pytest.raises(P.Blocked, match="SYNTHETIC_CONTENT_MISMATCH"):
        run(f, (Scenario(f.train_start + W),), manifest("S01"), events=data)  # recipe resealed to other anchor
    with pytest.raises(P.Blocked, match="SYNTHETIC_CONTENT_MISMATCH"):
        run(f, rec, manifest("S01"), events=data + rows((Scenario(f.train_start + 2 * W),)))  # extra rows
    with pytest.raises(P.Blocked, match="SYNTHETIC_RECIPE_REQUIRED"):
        WF.run_fold(f, {5: data}, source="synthetic", manifest=manifest("S01"), dataset=list(rec),
                    news=NewsFixture.for_fold(f))
    with pytest.raises(P.Blocked, match="UNREGISTERED_SYNTHETIC_RECIPE"):
        run(f, (replace(rec[0], resolution="M5"),), manifest("S01"), events=data)
    with pytest.raises(P.Blocked, match="HISTORICAL_QUALIFICATION_UNAVAILABLE"):
        WF.run_fold(f, {5: data}, source="historical", manifest=manifest("S01"), dataset=rec,
                    news=NewsFixture.for_fold(f))
    with pytest.raises(P.Blocked, match="UNTRUSTED_NEWS_FIXTURE"):
        run(f, rec, manifest("S01"), news=NewsFixture.for_fold(FOLDS[1]))
    with pytest.raises(P.Blocked, match="FINAL_HOLDOUT_LOCKED"):
        run(f, rec, manifest("S01"), holdout=True)


def test_fold8_boundary_variants():
    f = FOLDS[7]
    assert f.test_end == P.HOLDOUT_START
    rec = (Scenario(f.train_start),)
    base = run(f, rec, manifest("S01"))
    s = OHLC(2000, 2001, 1999, 2000)
    for minutes in (1, 5):
        b = Candle(P.HOLDOUT_START - timedelta(minutes=minutes), P.HOLDOUT_START, P.HOLDOUT_START, s, s)
        assert run(f, rec, manifest("S01"), events=rows(rec) + [WF.Input(b, P.HOLDOUT_START + W)]) == base
    late = Candle(P.HOLDOUT_START - timedelta(minutes=5), P.HOLDOUT_START, P.HOLDOUT_START + timedelta(seconds=1), s, s)
    with pytest.raises(P.Blocked, match="FINAL_HOLDOUT_LOCKED"):   # published after the cut
        run(f, rec, manifest("S01"), events=rows(rec) + [WF.Input(late, late.available_at)])
    q = Quote(P.HOLDOUT_START - timedelta(minutes=5), 2000, 2000.2, available_at=P.HOLDOUT_START)
    with pytest.raises(P.Blocked, match="FINAL_HOLDOUT_LOCKED"):
        run(f, rec, manifest("S01"), events=rows(rec) + [WF.Input(q, P.HOLDOUT_START)])
    with pytest.raises(P.Blocked, match="FINAL_HOLDOUT_LOCKED"):   # discard is fold-8 only
        b = Candle(P.HOLDOUT_START - timedelta(minutes=5), P.HOLDOUT_START, P.HOLDOUT_START, s, s)
        g = FOLDS[6]
        r6 = (Scenario(g.train_start),)
        run(g, r6, manifest("S01"), events=rows(r6) + [WF.Input(b, P.HOLDOUT_START)])


# ------------------------------------------------------------------------------- news (internal)

def _entry_time(f, rec):
    res = run(f, rec, manifest("S01"))
    entry = res["training"][0]["first_entry"]
    return res, datetime.fromisoformat(entry["observed_at"]) if entry else None


def _internal(f, rec, news):
    inputs = {5: WF._inputs(rows(rec), 5, f)}
    return WF._evaluate_fold(f, manifest("S01"), inputs, news, {})["training"][0]


def test_point_in_time_blackout_suppresses_entry_only_when_already_published():
    f = FOLDS[0]
    rec = (Scenario(f.train_start + 3 * W),)
    base, at = _entry_time(f, rec)
    assert at is not None and base["training"][0]["closed_trade_count"] == 1
    window = (at - timedelta(minutes=5), at + timedelta(minutes=5))
    known = NewsFixture(f.train_start, f.test_end, ((at - timedelta(days=1), *window),))
    assert _internal(f, rec, known)["closed_trade_count"] == 0
    unknown_yet = NewsFixture(f.train_start, f.test_end, ((at + timedelta(seconds=1), *window),))
    assert _internal(f, rec, unknown_yet)["closed_trade_count"] == 1
    uncovered = NewsFixture(at + timedelta(seconds=1), f.test_end, ())
    assert _internal(f, rec, uncovered)["closed_trade_count"] == 0   # UNKNOWN fails closed
    edge = NewsFixture(f.train_start, f.test_end, ((at - timedelta(days=1), at - timedelta(minutes=10), at),))
    assert _internal(f, rec, edge)["closed_trade_count"] == 1        # half-open end


# ------------------------------------------------------------------------------- statistics

def test_statistics_protocol_constants():
    c = P.load_config()
    assert c["statistics"] == dict(periods_per_year=365, bootstrap_block=5, bootstrap_draws=2000, seed=0, pbo_blocks=8)
    assert c["selection"]["minimum_closed_trades"] == 30
    assert c["acceptance"] == dict(expectancy=0, profit_factor=1.3, trades=300, sharpe=1.0, drawdown=0.15,
                                   dsr=0.95, expectancy_lower=0, stress_expectancy=0, leakage=0)


def test_bootstrap_seed_reproducible_and_sensitive():
    xs = [((i * 7) % 13 - 6) / 1000 for i in range(120)]
    a = block_ci(xs, block=5, draws=2000, seed=0)
    assert a == block_ci(xs, block=5, draws=2000, seed=0)
    assert a != block_ci(xs, block=5, draws=2000, seed=1)
    assert block_ci(xs, block=7, draws=2000, seed=0) != a


@pytest.mark.parametrize("days", (364, 365, 366, 40, 41))
def test_pbo_uses_every_day_on_non_divisible_calendars(days):
    m = {f"t{k}": [(((d * (k + 3)) % 23) - 11 + k / 2) / 1e4 for d in range(days)] for k in range(10)}
    r = pbo(m, blocks=8)
    assert r != NOT_COMPUTABLE and r["combinations"] == 70


def test_pbo_insufficient_samples_not_computable():
    m = {f"t{k}": [((d * (k + 3)) % 23 - 11) / 1e4 for d in range(39)] for k in range(10)}
    assert pbo(m, blocks=8) == NOT_COMPUTABLE
    assert pbo({k: v for k, v in list(m.items())[:4]}, blocks=8) == NOT_COMPUTABLE


def _attempts(n, days=83, closed=80):
    return [dict(candidate_id=f"T{k}", closed_trade_count=closed, failure_reason=None,
                 daily_realized_returns=[(((d * (k + 3)) % 23) - 11 + k / 2) / 1e4 for d in range(days)])
            for k in range(n)]


def test_dsr_requires_complete_family_and_floor():
    nine = WF._statistics(_attempts(9), aligned_family=True)
    assert nine["pbo"] == NOT_COMPUTABLE and all(c["dsr"] == NOT_COMPUTABLE for c in nine["candidates"].values())
    ten = WF._statistics(_attempts(10), aligned_family=True)
    assert ten["pbo"] != NOT_COMPUTABLE and all(0 <= c["dsr"] <= 1 for c in ten["candidates"].values())
    short = _attempts(10)
    short[3]["closed_trade_count"] = 29
    s = WF._statistics(short, aligned_family=True)
    assert s["pbo"] == NOT_COMPUTABLE and s["candidates"]["T3"]["status"] == "INSUFFICIENT_SAMPLE"
    single = WF._statistics(_attempts(1), aligned_family=False)
    assert single["candidates"]["T0"]["dsr"] == NOT_COMPUTABLE


def test_duplicate_row_refused_before_scoring():
    f = FOLDS[0]
    rec = (Scenario(f.train_start),)
    data = rows(rec)
    with pytest.raises((ValueError, P.Blocked)):
        run(f, rec, manifest("S01"), events=data + [data[len(data) // 2]])
    with pytest.raises(ValueError, match="duplicate event identity"):
        WF._inputs(data + [data[0]], 5, f)


def test_runner_bootstrap_consumes_frozen_seed():
    att = _attempts(1)
    expected = block_ci(att[0]["daily_realized_returns"], block=5, draws=2000, seed=0)
    got = WF._statistics(_attempts(1), aligned_family=False)["candidates"]["T0"]["mean_daily_return_ci"]
    assert got == expected
    assert got != block_ci(att[0]["daily_realized_returns"], block=5, draws=2000, seed=1)


def test_select_deterministic_tie_and_nonfinite():
    assert P.select({"S05-M5": 1.0, "S01-M5": 1.0}) == "S01-M5"
    assert P.select({"B": float("nan"), "A": -1.0}) == "A"
    assert P.select({"A": float("inf")}) is None
    assert P.select({}) is None


# ------------------------------------------------------------------------------- dense fixtures

def _mixed(f, nbull, nboll=20, tail=False):
    names, b, o = [], nbull, nboll
    while b or o:
        if b:
            names.append("bullish_reclaim")
            b -= 1
        if o:
            names.append("bollinger_reentry")
            o -= 1
    tr = tuple(Scenario(f.train_start + i * W, name=n) for i, n in enumerate(names))
    if tail:
        tr += (Scenario(f.train_start + len(names) * W, complete=False),)
    return tr + (Scenario(f.test_start + 2 * W),)


@pytest.mark.dense
@pytest.mark.parametrize("n, winner", ((29, "S05-M5"), (30, "S01-M5"), (31, "S01-M5")))
def test_dense_floor_decides_distinct_score_winner(n, winner):
    f = FOLDS[0]
    r = run(f, _mixed(f, n), manifest("S05", "S02", "S01"))
    by = {a["candidate_id"]: a for a in r["training"]}
    assert by["S01-M5"]["closed_trade_count"] == n
    assert (by["S01-M5"]["selection_status"] == "SCORE_AVAILABLE") == (n >= 30)
    assert by["S02-M5"]["selection_status"] == "INSUFFICIENT_CLOSED_TRADES"
    assert by["S05-M5"]["closed_trade_count"] == n + 20 and by["S05-M5"]["score"] < by["S01-M5"]["score"]
    assert r["winner"] == winner and r["selection_reason"] == "HIGHEST_TRAINING_SCORE"
    assert r["test"]["candidate_id"] == winner and r["test"]["closed_trade_count"] >= 1


@pytest.mark.dense
def test_dense_censored_tail_with_competing_eligible_candidate():
    f = FOLDS[0]
    m = manifest("S05", "S02", "S01")
    a, b = run(f, _mixed(f, 30), m), run(f, _mixed(f, 30, tail=True), m)
    for x, y in zip(a["training"], b["training"]):
        assert (x["closed_trade_count"], x["score"], x["selection_status"]) == (y["closed_trade_count"], y["score"], y["selection_status"])
    assert [y["censored_open_trade_count"] for y in b["training"]] == [1, 0, 1]
    assert a["winner"] == b["winner"] == "S01-M5" and a["test"] == b["test"]


@pytest.mark.parametrize("run_stop", (run_legacy, run_m1))
@pytest.mark.parametrize("kind", ("none", "late+0.1"))
def test_short_unverified_open_gap_and_ambiguous_bar(run_stop, kind):
    net, plan = run_stop(-1, kind, 2005.1, (2005.0, 2010.0, 1990.0, 1997.0), 1997.0)
    assert net < -plan.planned_loss_usd - 1
    assert round(net, 2) == -41.60


@pytest.mark.dense
def test_dense_order_test_perturbation_and_warmup_isolation():
    f = FOLDS[0]
    recipes = _mixed(f, 30)
    m = manifest("S05", "S02", "S01")
    ordered = run(f, recipes, m)
    assert ordered == run(f, recipes, manifest("S01", "S02", "S05"), events=rows(recipes)[::-1])
    changed_test = run(f, recipes[:-1] + (replace(recipes[-1], name="bearish_reclaim"),), m)
    assert ordered["training"] == changed_test["training"]
    assert ordered["winner"] == changed_test["winner"] and ordered["test"] != changed_test["test"]

    warm = recipes[:-1] + (Scenario(f.test_start - timedelta(days=9)), recipes[-1])
    a = run(f, warm, m)
    b = run(f, (replace(warm[0], name="bearish_reclaim"),) + warm[1:], m)
    assert a["training"] != b["training"]
    assert a["winner"] == b["winner"] == "S01-M5" and a["test"] == b["test"]
    test = a["test"]
    assert test["warmup_candles"] > 0
    assert test["account_initialization"] == {
        "equity": 10_000, "balance": 10_000, "open_positions": 0, "pending_orders": 0,
        "realized_pnl": 0, "closed_trades": 0, "recorded_events": 0, "next_trade_id": 1,
        "clock": None, "valuation": None, "opening_quote": None,
        "risk_lockout": "NOT_APPLICABLE_STANDALONE",
    }
    assert test["first_entry"]["trade_id"] == 1
    assert test["first_entry"]["observed_at"] >= test["scoring_start"]
