"""Phase 03B independent QA: features, signals, ordering, execution and sizing."""
import json
import math
from dataclasses import replace
from datetime import datetime, timedelta
from fractions import Fraction
from random import Random

import pytest

import iqa_oracle as O
from iqa_gen import UTC, bars, legacy_events, minute_path, start_of
from xauusd.research.config import Config, load_config
from xauusd.research.features import FeatureEngine
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.replay import Execution, Replay
from xauusd.research.risk import NewsStatus, RiskGate
from xauusd.research.signals import SignalEngine

CFG = load_config()
CLEAR = staticmethod(lambda t: NewsStatus.CLEAR)


def clear(_):
    return NewsStatus.CLEAR


def series(seed, tf, days=5):
    return bars(minute_path(seed, 60 * 24 * days, regime_every=240), start_of(), tf)


def run_legacy(events, tf, strategy="S05", news=clear):
    r = Replay(CFG, tf, strategy, initial_equity=10_000.0, news=news)
    for e in events:
        r.feed(e)
    return r


def trace(r):
    return [s.as_json() for s in r.signals], r.execution.events


# ---------------------------------------------------------------- indicators

@pytest.mark.parametrize("tf", [5, 15])
@pytest.mark.parametrize("seed", [7, 11])
def test_ltf_indicators_match_independent_oracle(tf, seed):
    bs = series(seed, tf)
    fe = FeatureEngine(CFG, tf)
    frames = [fe.update(b) for b in bs]
    ref = O.ltf(bs, CFG)
    for i, f in enumerate(frames):
        for key, col in ref.items():
            got, exp = f.values.get(key), col[i]
            assert (got is None) == (exp is None), (i, key, got, exp)
            if exp is not None:
                assert math.isclose(got, exp, rel_tol=1e-11, abs_tol=1e-9), (i, key)


@pytest.mark.parametrize("tf", [5, 15])
def test_h1_values_only_from_completed_hours(tf):
    bs = series(3, tf)
    fe = FeatureEngine(CFG, tf)
    hours = O.hourly(bs, tf, CFG)
    for b in bs:
        f = fe.update(b)
        hour = hours.get(b.closes_at.replace(minute=0))
        for key in ("h1_ema_fast", "h1_ema_slow", "h1_adx"):
            exp = hour[key] if hour else None
            assert (f.values[key] is None) == (exp is None), (b.closes_at, key)
            if exp is not None:
                assert math.isclose(f.values[key], exp, rel_tol=1e-11, abs_tol=1e-9)
        if f.values["h1_closed_at"] is not None:
            # The H1 bar used must have closed no later than the LTF close.
            assert f.values["h1_closed_at"] <= b.closes_at.isoformat()


@pytest.mark.parametrize("tf", [5, 15])
def test_h1_never_formed_from_partial_hours(tf):
    """Mid-hour start and a mid-stream gap: partial hours must not become H1 bars."""
    start = start_of() + timedelta(minutes=30)
    bs = bars(minute_path(13, 60 * 24 * 5, regime_every=240), start, tf)
    gap = 60 * 24 * 2 // tf + 2  # drop one bar mid-hour, two days in
    bs = bs[:gap] + bs[gap + 1:]
    fe = FeatureEngine(CFG, tf)
    first_full = start.replace(minute=0) + timedelta(hours=2)
    for b in bs:
        f = fe.update(b)
        if b.closes_at < first_full:
            assert f.values["h1_closed_at"] is None, b.closes_at  # first H1 is the hour 01:00-02:00
        if f.values["h1_closed_at"] is not None:
            hour_open = datetime.fromisoformat(f.values["h1_closed_at"]) - timedelta(hours=1)
            inside = [x for x in bs if hour_open <= x.opens_at < hour_open + timedelta(hours=1)]
            assert len(inside) == 60 // tf, f.values["h1_closed_at"]


def test_m5_and_m15_agree_on_h1_features_from_same_path():
    path = minute_path(5, 60 * 24 * 5, regime_every=240)
    out = {}
    for tf in (5, 15):
        fe = FeatureEngine(CFG, tf)
        for b in bars(path, start_of(), tf):
            f = fe.update(b)
            if b.closes_at.minute == 0 and f.values["h1_ema_slow"] is not None:
                out.setdefault(b.closes_at, {})[tf] = (f.values["h1_ema_fast"], f.values["h1_ema_slow"], f.values["h1_adx"])
    common = [v for v in out.values() if len(v) == 2]
    assert len(common) > 20
    for v in common:
        assert all(math.isclose(a, b, rel_tol=1e-12) for a, b in zip(v[5], v[15]))


def test_warmup_reasons_clear_exactly_when_oracle_is_ready():
    bs = series(9, 15)
    fe = FeatureEngine(CFG, 15)
    ref = O.ltf(bs, CFG)
    for i, b in enumerate(bs):
        f = fe.update(b)
        ready = all(ref[k][i] is not None for k in ("ema_slow", "adx", "donchian_high", "contraction")) \
            and i >= 1 and ref["ema_fast"][i - 1] is not None and ref["bb_lower"][i - 1] is not None
        assert ("WARMUP_LTF" not in f.reasons) == ready, i


# ---------------------------------------------------------------- causality

@pytest.mark.parametrize("tf", [5, 15])
@pytest.mark.parametrize("cut_fraction", [0.35, 0.6, 0.85])
def test_future_perturbation_cannot_change_past_decisions(tf, cut_fraction):
    path = minute_path(2, 60 * 24 * 6, regime_every=240)
    bs = bars(path, start_of(), tf)
    cut = bs[int(len(bs) * cut_fraction)].closes_at
    rng = Random(99)
    shocked = []
    for b in bs:
        if b.opens_at >= cut:
            k = rng.uniform(-30, 30)
            b = replace(b, bid=OHLC(*(round(x + k, 2) for x in (b.bid.open, b.bid.high, b.bid.low, b.bid.close))),
                        ask=OHLC(*(round(x + k, 2) for x in (b.ask.open, b.ask.high, b.ask.low, b.ask.close))))
        shocked.append(b)
    a, z = run_legacy(legacy_events(bs), tf), run_legacy(legacy_events(shocked), tf)
    sa, ea = trace(a)
    sz, ez = trace(z)
    past = [s for s in sa if s["timestamp"] <= cut.isoformat()]
    assert past and past == sz[:len(past)]
    pe = [e for e in ea if (e.get("observed_at") or e.get("timestamp")) <= cut.isoformat()]
    assert pe == ez[:len(pe)]
    assert any(x != y for x, y in zip(sa[len(past):], sz[len(past):])), "perturbation must be material"


def test_open_quote_never_reaches_signal_of_same_bar():
    """Shifting only the next open quote must not change the close decision."""
    bs = series(4, 15)
    ev = legacy_events(bs)
    base = run_legacy(ev, 15)
    for idx in (200, 300, 400):
        q = next(e for e in ev[idx:] if isinstance(e, Quote))
        moved = [Quote(e.timestamp, e.bid + 3, e.ask + 3) if e is q else e for e in ev]
        r = run_legacy(moved, 15)
        before = [s for s in base.signals if s.timestamp <= q.timestamp]
        assert [s.as_json() for s in r.signals[:len(before)]] == [s.as_json() for s in before]


# ---------------------------------------------------------------- closed candles / data quality

def test_incomplete_delayed_and_stale_candles():
    bs = series(2, 15)
    eng = SignalEngine(CFG, 15, "S05", clear)
    for b in bs[:-3]:
        eng.on_candle(b, equity=1e4, positions=0)
    inc = eng.on_candle(replace(bs[-3], complete=False), equity=1e4, positions=0)
    assert inc.direction == "NO_TRADE" and "INVALID_OR_INCOMPLETE_CANDLE" in inc.reason_codes
    late = replace(bs[-2], available_at=bs[-2].closes_at + timedelta(seconds=61))
    s = eng.on_candle(late, equity=1e4, positions=0)
    assert s.direction == "NO_TRADE" and s.reason_codes == ("STALE_CANDLE",)
    early = replace(bs[-1], available_at=bs[-1].closes_at - timedelta(seconds=1))  # published before close
    assert not early.valid_interval(15) and not early.valid(15)
    s = eng.on_candle(early, equity=1e4, positions=0)
    assert s.direction == "NO_TRADE" and "INVALID_OR_INCOMPLETE_CANDLE" in s.reason_codes


def test_delayed_close_within_tolerance_never_enters():
    """A close published 30 s late stays valid for features but must not open a trade."""
    bs = series(3, 15)
    probe = SignalEngine(CFG, 15, "S05", clear)
    idx = next(i for i, b in enumerate(bs) if probe.on_candle(b, equity=1e4, positions=0).entry_at)
    eng = SignalEngine(CFG, 15, "S05", clear)
    for b in bs[:idx]:
        eng.on_candle(b, equity=1e4, positions=0)
    s = eng.on_candle(replace(bs[idx], available_at=bs[idx].closes_at + timedelta(seconds=30)), equity=1e4, positions=0)
    assert s.direction == "NO_TRADE" and s.entry_at is None and "ENTRY_BOUNDARY_MISSED" in s.reason_codes
    assert s.source_strategy_id is not None  # the setup itself was still recognised


def test_missing_candle_resets_warmup():
    bs = series(2, 15)
    fe = FeatureEngine(CFG, 15)
    frames = [fe.update(b) for i, b in enumerate(bs) if i != 300]
    assert "MISSING_CANDLE" in frames[300].reasons
    assert "WARMUP_LTF" in frames[300].reasons and frames[300].values.get("ema_slow") is None


@pytest.mark.parametrize("bad", [
    OHLC(float("nan"), 1, 1, 1), OHLC(2000, 1999, 2001, 2000), OHLC(-1, 1, -2, 1), OHLC(2000, 2000, 2000, True),
    OHLC(float("inf"), float("inf"), 1, 1),
])
def test_invalid_numeric_candles_fail_closed(bad):
    bs = series(2, 15)
    fe = FeatureEngine(CFG, 15)
    for b in bs[:400]:
        fe.update(b)
    f = fe.update(replace(bs[400], bid=bad))
    assert f.reasons == ("INVALID_OR_INCOMPLETE_CANDLE",)
    assert fe.update(bs[401]).values.get("ema_slow") is None  # reset, not silently continued


def test_ask_below_bid_candle_rejected():
    b = series(2, 15)[10]
    assert not replace(b, ask=OHLC(b.bid.open - 1, b.bid.high, b.bid.low, b.bid.close)).valid(15)


# ---------------------------------------------------------------- event ordering

def test_duplicate_and_backward_events_raise_without_mutation():
    ev = legacy_events(series(2, 15))
    r = run_legacy(ev[:500], 15)
    snap = (r.clock, len(r.signals), json.dumps(r.execution.events), r.pending)
    for bad in (ev[499], ev[400], Quote(ev[499].opens_at if isinstance(ev[499], Candle) else ev[499].timestamp,
                                        2000, 2000.1)):
        with pytest.raises(ValueError):
            r.feed(bad)
        assert (r.clock, len(r.signals), json.dumps(r.execution.events), r.pending) == snap


def test_off_grid_quote_does_not_drop_pending_entry():
    ev = legacy_events(series(3, 15))
    r = Replay(CFG, 15, "S05", initial_equity=1e4, news=clear)
    for i, e in enumerate(ev):
        r.feed(e)
        if r.pending is not None:
            break
    pending, clock = r.pending, r.clock
    with pytest.raises(ValueError):
        r.feed(Quote(pending.entry_at + timedelta(minutes=1), 2000, 2000.1))
    assert r.pending is pending and r.clock == clock
    r.feed(ev[i + 1])
    assert r.execution.events[-1]["event"] == "ENTRY"


def test_late_entry_quote_is_not_filled():
    ev = legacy_events(series(3, 15))
    r = Replay(CFG, 15, "S05", initial_equity=1e4, news=clear)
    for i, e in enumerate(ev):
        r.feed(e)
        if r.pending is not None:
            break
    q = ev[i + 1]
    r.feed(Quote(q.timestamp, q.bid, q.ask, available_at=q.timestamp + timedelta(seconds=1)))
    assert r.execution.events[-1]["reason"] == "STALE_ENTRY_QUOTE" and not r.execution.positions


def test_old_quote_published_late_does_not_drop_newer_pending():
    """A stale quote for an earlier boundary, published at the signal instant, must not cancel the entry."""
    ev = legacy_events(series(3, 15))
    r = Replay(CFG, 15, "S05", initial_equity=1e4, news=clear)
    for i, e in enumerate(ev):
        r.feed(e)
        if r.pending is not None:
            break
    t = r.pending.entry_at
    r.feed(Quote(t - timedelta(minutes=15), 2000.0, 2000.05, available_at=t))
    assert r.pending is not None
    r.feed(ev[i + 1])
    assert r.execution.events[-1]["event"] == "ENTRY"


# ---------------------------------------------------------------- execution / costs

class _Sig:
    def __init__(self, t, direction="LONG", atr=2.0):
        self.entry_at = self.timestamp = t
        self.direction, self.session_end = direction, None
        self.feature_snapshot = {"atr": atr}
        self.strategy_id = self.source_strategy_id = "S01"
        self.config_hash = "iqa"


def _bar(t, o, h, l, c, spread=0.2):
    return Candle(t, t + timedelta(minutes=15), t + timedelta(minutes=15), OHLC(o, h, l, c),
                  OHLC(o + spread, h + spread, l + spread, c + spread))


@pytest.mark.parametrize("side", [1, -1])
def test_sl_wins_when_bar_touches_both(side):
    t = start_of(hour=10)
    ex = Execution(CFG, 15, 1e4, clear)
    ex.on_quote(Quote(t, 2000.0, 2000.2), _Sig(t, "LONG" if side == 1 else "SHORT"))
    p = ex.positions[0].plan
    ex.on_candle(_bar(t, 2000.0, 2015.0, 1985.0, 2000.0))
    assert ex.events[-1]["reason"] == "STOP" and math.isclose(ex.events[-1]["price"], p.sl)
    assert math.isclose(ex.balance, 1e4 - p.planned_loss_usd, abs_tol=1e-6)


@pytest.mark.parametrize("slip,comm", [(0.0, 0.0), (0.05, 7.0), (0.3, 3.5)])
def test_cost_known_answer_for_stop_and_target(slip, comm):
    cfg = replace(CFG, slippage=slip, commission_per_lot=comm)
    t = start_of(hour=10)
    for outcome in ("STOP", "TARGET"):
        ex = Execution(cfg, 15, 1e4, clear)
        ex.on_quote(Quote(t, 2000.0, 2000.2), _Sig(t))
        p = ex.positions[0].plan
        assert math.isclose(p.reference_price, 2000.2 + slip)
        hi, lo = (2001.0, 1990.0) if outcome == "STOP" else (2010.0, 1999.9)
        ex.on_candle(_bar(t, 2000.0, hi, lo, 2000.0))
        assert ex.events[-1]["reason"] == outcome
        if outcome == "STOP":
            expected = -p.lot * ((p.stop_distance + slip) * 100 + comm)
            assert math.isclose(expected, -p.planned_loss_usd, rel_tol=1e-9)
        else:
            expected = p.lot * (p.stop_distance * cfg.reward_multiple * 100 - comm)
        assert math.isclose(ex.balance - 1e4, expected, rel_tol=1e-9, abs_tol=1e-6)


def test_time_stop_at_deadline_open():
    t = start_of(hour=10)
    ex = Execution(CFG, 15, 1e4, clear)
    ex.on_quote(Quote(t, 2000.0, 2000.2), _Sig(t))
    for k in range(CFG.max_hold_minutes // 15):
        ex.on_candle(_bar(t + timedelta(minutes=15 * k), 2000, 2000.5, 1999.5, 2000))
        ex.on_quote(Quote(t + timedelta(minutes=15 * (k + 1)), 2000.0, 2000.2), None)
    assert ex.events[-1]["reason"] == "TIME_STOP"
    assert ex.events[-1]["observed_at"] == (t + timedelta(minutes=CFG.max_hold_minutes)).isoformat()


# ---------------------------------------------------------------- sizing

def test_lot_sizing_matches_fraction_oracle_and_never_exceeds_budget():
    rng = Random(1234)
    for _ in range(3000):
        eq = round(rng.uniform(50, 50_000), rng.choice((0, 2, 7)))
        atr = round(rng.uniform(0.5, 12), rng.choice((1, 2, 4)))
        slip, comm = rng.choice((0.0, 0.05, 0.31)), rng.choice((0.0, 3.5, 7.0))
        cfg = replace(CFG, slippage=slip, commission_per_lot=comm, risk_pct=rng.choice((0.25, 0.5, 1.0)))
        plan, reason = RiskGate(cfg, clear).plan(start_of(), 2000.0, 2000.02, 1, atr, eq, 0)
        exp = O.lot(eq, cfg.risk_pct, cfg.stop_atr * atr, slip, comm, cfg.lot_step, cfg.min_lot, cfg.max_lot)
        if exp is None:
            assert plan is None and reason in ("UNDERSIZED_OR_OVER_BUDGET", "INVALID_BRACKET")
            continue
        if plan is None:
            assert reason == "INVALID_BRACKET"
            continue
        assert Fraction(str(plan.lot)) == exp, (eq, atr, slip, comm)
        assert plan.planned_loss_usd <= plan.budget_usd + 1e-9


def test_small_account_cannot_afford_min_lot():
    """Rulebook section 3.2: USD 1,000 at 0.25% cannot carry 0.01 lot on a USD 3 stop."""
    cfg = replace(CFG, risk_pct=0.25)
    plan, reason = RiskGate(cfg, clear).plan(start_of(), 2000.0, 2000.05, 1, 2.0, 1000.0, 0)
    assert plan is None and reason == "UNDERSIZED_OR_OVER_BUDGET"
    plan, _ = RiskGate(replace(cfg, risk_pct=1.0), clear).plan(start_of(), 2000.0, 2000.05, 1, 2.0, 3000.0, 0)
    assert plan is not None and plan.lot == 0.1  # USD 30 budget / USD 300 per lot -> 0.10


def test_lot_floor_exact_boundary():
    # budget exactly equal to 0.02 lot loss must give 0.02, one cent less must give 0.01
    cfg = replace(CFG, risk_pct=1.0, stop_atr=1.0)
    plan, _ = RiskGate(cfg, clear).plan(start_of(), 2000.0, 2000.05, 1, 1.0, 200.0, 0)
    assert plan.lot == 0.02
    plan, _ = RiskGate(cfg, clear).plan(start_of(), 2000.0, 2000.05, 1, 1.0, 199.99, 0)
    assert plan.lot == 0.01


@pytest.mark.parametrize("args", [
    dict(atr=float("nan")), dict(atr=-1.0), dict(atr=True), dict(bid=float("inf")), dict(ask=1999.0),
    dict(equity=float("nan")), dict(equity=0.0), dict(equity=-5.0), dict(bid=0.0),
])
def test_invalid_risk_inputs_fail_closed(args):
    base = dict(bid=2000.0, ask=2000.05, atr=2.0, equity=1e4)
    base.update(args)
    plan, reason = RiskGate(CFG, clear).plan(start_of(), base["bid"], base["ask"], 1, base["atr"], base["equity"], 0)
    assert plan is None and reason


@pytest.mark.parametrize("status,reason", [(None, "NEWS_UNAVAILABLE"), (NewsStatus.BLOCKED, "NEWS_BLACKOUT"),
                                           (NewsStatus.UNKNOWN, "NEWS_UNAVAILABLE")])
def test_news_gate_fails_closed(status, reason):
    news = None if status is None else (lambda t: status)
    plan, why = RiskGate(CFG, news).plan(start_of(), 2000.0, 2000.05, 1, 2.0, 1e4, 0)
    assert plan is None and why == reason


# ---------------------------------------------------------------- configuration

@pytest.mark.parametrize("field,value", [
    ("ema_fast", 50), ("ema_fast", 1), ("ema_fast", 20.0), ("ema_slow", True), ("risk_pct", float("nan")),
    ("risk_pct", 0.0), ("risk_pct", 101.0), ("stop_atr", float("inf")), ("max_hold_minutes", 125),
    ("min_lot", 0.015), ("max_lot", 0.005), ("commission_per_lot", -1.0), ("slippage", float("nan")),
    ("slippage", True), ("priority", ["S03", "S03", "S01", "S02"]), ("priority", ["S03", "S04", "S01", "S05"]),
    ("session_zone", "Mars/Olympus"), ("asian_start", "00:10"), ("london_start", "06:00"),
    ("contraction_ratio", 1.0), ("range_adx_max", 30.0), ("max_candle_delay_seconds", 300),
    ("max_positions", 0), ("version", "1.0.1"),
])
def test_config_validation_rejects(field, value):
    data = json.loads(json.dumps(load_config().__dict__))
    data[field] = value
    with pytest.raises(Exception):
        Config(**data)


def test_unknown_or_missing_config_keys_rejected():
    data = json.loads(json.dumps(load_config().__dict__))
    with pytest.raises(TypeError):
        Config(**dict(data, leverage=500))
    data.pop("stop_atr")
    with pytest.raises(TypeError):
        Config(**data)


# ---------------------------------------------------------------- determinism

def test_replay_is_deterministic_and_independent_of_prior_instances():
    ev = legacy_events(series(2, 15))
    first = trace(run_legacy(ev, 15))
    run_legacy(legacy_events(series(3, 15)), 15)  # unrelated run in between
    assert json.dumps(first, default=str) == json.dumps(trace(run_legacy(ev, 15)), default=str)


def test_snapshot_is_read_only():
    ev = legacy_events(series(3, 15))
    r = run_legacy(ev, 15)
    s = next(s for s in r.signals if s.entry_at)
    with pytest.raises(TypeError):
        s.feature_snapshot["atr"] = 0.0


def test_research_sizing_diverges_from_engine_only_conservatively():
    """IQA-03BC-06: two sizing implementations exist. Every disagreement must be
    the shared engine rounding above budget, never research sizing above it."""
    from xauusd.engine import size_position
    rng = Random(77)
    diffs = 0
    for _ in range(20000):
        eq = round(rng.uniform(100, 20_000), 7)
        atr = round(rng.uniform(0.5, 8), 4)
        plan, _ = RiskGate(replace(CFG, risk_pct=1.0), clear).plan(start_of(), 2000.0, 2000.02, 1, atr, eq, 0)
        lot, loss = size_position(eq, CFG.stop_atr * atr, 1.0, 0.01, 0.01, 100.0)
        ours = plan.lot if plan else 0.0
        if not math.isclose(ours, lot, abs_tol=1e-12):
            diffs += 1
            assert lot > ours and loss > eq * 0.01, (eq, atr, ours, lot, loss)
    # Deterministic knife-edge: USD 1 stop, 0.25%, equity 799.9999998 (budget 1.9999999995).
    plan, _ = RiskGate(replace(CFG, risk_pct=0.25, stop_atr=1.0), clear).plan(
        start_of(), 2000.0, 2000.02, 1, 1.0, 799.9999998, 0)
    lot, loss = size_position(799.9999998, 1.0, 0.25, 0.01, 0.01, 100.0)
    assert plan.lot == 0.01 and lot == 0.02 and loss > 799.9999998 * 0.0025
