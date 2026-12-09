"""Independent adversarial fixtures for the Phase 03B research layer."""

from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
import json
import math
from pathlib import Path

import pytest

from xauusd.research.config import canonical_json, load_config
from xauusd.research.features import FeatureEngine
from xauusd.research.market import Candle, OHLC, Quote, UTC
from xauusd.research.replay import Replay
from xauusd.research.risk import NewsStatus, RiskGate

CFG = load_config()
START = datetime(2026, 1, 5, tzinfo=UTC)
EQUITY = 10_000


def clear(_):
    return NewsStatus.CLEAR


def bar_at(t, tf=15, bid=2000.0, width=0.5, spread=0.02):
    end = t + timedelta(minutes=tf)
    return Candle(t, end, end, OHLC(bid, bid + width, bid - width, bid),
                  OHLC(bid + spread, bid + width + spread, bid - width + spread, bid + spread))


def opening(bar):
    return Quote(bar.opens_at, bar.bid.open, bar.ask.open)


def setup(tf=15):
    step = timedelta(minutes=tf)
    count = timedelta(hours=55) // step
    bars = [bar_at(START + step * i, tf, 2000 + i * 0.05) for i in range(count + 1)]
    pullback = bars[-1]
    bars[-1] = bar_at(pullback.opens_at, tf, pullback.bid.close - 3)
    trigger = bar_at(pullback.closes_at, tf, pullback.bid.close + 0.05)
    return bars, trigger


def feed_bars(replay, bars):
    for bar in bars:
        replay.feed(opening(bar))
        replay.feed(bar)


def armed(tf=15, cfg=CFG, news=clear):
    pre, trigger = setup(tf)
    replay = Replay(cfg, tf, "S01", initial_equity=EQUITY, news=news)
    feed_bars(replay, pre + [trigger])
    assert replay.pending is not None
    return replay


def test_iqa_accepted_decision_cannot_mutate_pending_risk():
    replay = armed()
    snapshot = replay.signals[-1].feature_snapshot
    with pytest.raises(TypeError):
        snapshot["atr"] *= 4
    replay.feed(Quote(replay.pending.entry_at, 2000, 2000.02))
    assert replay.execution.events[-1]["stop_distance"] == pytest.approx(1.5 * snapshot["atr"])


def test_iqa_invalid_open_does_not_advance_clock_or_expire_pending():
    replay = armed()
    boundary = replay.pending.entry_at
    with pytest.raises(ValueError, match="boundary|boundaries"):
        replay.feed(Quote(boundary + timedelta(seconds=1), 2000, 2000.02))
    assert not replay.execution.events
    replay.feed(Quote(boundary, 2000, 2000.02))
    assert replay.execution.events[-1]["event"] == "ENTRY"


def test_iqa_impossible_future_candle_does_not_poison_slot_cursor_or_pending():
    replay = armed()
    boundary = replay.pending.entry_at
    bogus = bar_at(boundary + timedelta(days=5))
    replay.feed(replace(bogus, available_at=boundary))
    assert replay.signals[-1].direction == "NO_TRADE"
    assert replay.pending is not None
    current = bar_at(boundary)
    feed_bars(replay, [current])
    assert "OUT_OF_ORDER_CANDLE" not in replay.signals[-1].reason_codes
    assert replay.execution.events[0]["event"] == "ENTRY"


def test_iqa_spread_equality_is_inclusive_at_xauusd_price_scale():
    gate = RiskGate(CFG, clear)
    plan, reason = gate.plan(START, 2000.0, 2000.15, 1, 1.0, EQUITY, 0)
    assert reason is None and plan is not None
    assert gate.plan(START, 2000.0, 2000.15001, 1, 1.0, EQUITY, 0)[1] == "SPREAD_ATR_LIMIT"


def test_iqa_lot_floors_to_feasible_smaller_lot_just_below_boundary():
    plan, reason = RiskGate(CFG, clear).plan(START, 2000, 2000, 1, 2/3, 799.9999998, 0)
    assert reason is None and plan.lot == 0.01


def test_iqa_collapsed_and_nonfinite_brackets_fail_closed():
    gate = RiskGate(CFG, clear)
    for atr, price in [(1e-20, 2000.0), (2e307, 1.6e308)]:
        plan, reason = gate.plan(START, price, price, -1, atr, EQUITY, 0)
        assert plan is None and reason == "INVALID_BRACKET"


def test_iqa_extreme_finite_candle_fails_closed_without_poisoning():
    engine = FeatureEngine(CFG, 15)
    frames = []
    for i in range(60):
        bar = bar_at(START + timedelta(minutes=15*i), bid=1e308, width=6e307, spread=0)
        frames.append(engine.update(bar))
    assert any("NONFINITE_FEATURE" in frame.reasons for frame in frames)
    assert all(canonical_json(frame.values) for frame in frames)
    followup = engine.update(bar_at(START + timedelta(hours=15)))
    assert followup.values["close"] == 2000


def test_iqa_huge_integer_quote_is_invalid():
    assert not Quote(START, 10**400, 10**400).valid()


def test_iqa_quote_cannot_backdate_availability():
    replay = armed()
    boundary = replay.pending.entry_at
    quote = Quote(boundary, 2000, 2000.02, available_at=boundary + timedelta(seconds=1))
    replay.feed(quote)
    assert not replay.execution.positions
    assert replay.execution.events[-1]["reason"] == "STALE_ENTRY_QUOTE"
    assert replay.pending is None


@pytest.mark.parametrize("tf", [5, 15])
def test_iqa_calendar_two_weeks_warms_h1_and_preserves_unexpected_loss_gate(tf):
    from xauusd.research.synthetic_closures import closure_fixture

    calendar, bars = closure_fixture(tf)
    engine = FeatureEngine(CFG, tf, calendar)
    original_mode = FeatureEngine(CFG, tf)
    active = [engine.update(b) for b in bars]
    uncategorized = [original_mode.update(b) for b in bars]
    assert not any(frame.values["h1_ema_slow"] is not None for frame in uncategorized)
    reopens = [f for f in active if "SCHEDULED_MARKET_REOPEN" in f.reasons]
    assert len(reopens) == 8
    assert all(f.values["h1_closed_at"] is None and f.values["prev_close"] is None for f in reopens)
    assert all("MISSING_CANDLE" not in f.reasons for f in active)
    assert any(frame.values["h1_ema_slow"] is not None for frame in active)
    replay = Replay(CFG, tf, "S01", initial_equity=EQUITY, news=clear, calendar=calendar)
    feed_bars(replay, bars)
    assert any(s.direction == "LONG" for s in replay.signals)
    _, broken = closure_fixture(tf, lose_one=True)
    engine = FeatureEngine(CFG, tf, calendar)
    frames = [engine.update(b) for b in broken]
    gap, = (f for f in frames if "MISSING_CANDLE" in f.reasons)
    assert gap.values["h1_ema_slow"] is None
    assert len(bars) - len(broken) == 1


def test_iqa_calendar_uses_only_published_intervals_and_requires_complete_coverage():
    from xauusd.research.calendar import Closure, MarketCalendar

    before = bar_at(START)
    reopen = START + timedelta(hours=2)
    after = bar_at(reopen)
    on_time = Closure(before.closes_at, reopen, START)
    future = replace(on_time, known_at=after.closes_at + timedelta(seconds=1))
    partial = replace(on_time, start=before.closes_at + timedelta(minutes=15))
    for closure, expected in [(on_time, "SCHEDULED_MARKET_REOPEN"), (future, "MISSING_CANDLE"),
                              (partial, "MISSING_CANDLE")]:
        engine = FeatureEngine(CFG, 15, MarketCalendar((closure,)))
        engine.update(before)
        assert expected in engine.update(after).reasons


def test_iqa_scheduled_close_blocks_entry_and_preserves_target_gap_order():
    from xauusd.research.calendar import Closure, MarketCalendar

    pre, trigger = setup()
    t = trigger.closes_at
    cal = MarketCalendar((Closure(t, t + timedelta(hours=1), START),))
    replay = Replay(CFG, 15, "S01", initial_equity=EQUITY, news=clear, calendar=cal)
    feed_bars(replay, pre + [trigger])
    assert "MARKET_CLOSED_ENTRY" in replay.signals[-1].reason_codes
    assert replay.pending is None
    replay.feed(Quote(t, 2000, 2000.02))
    assert not replay.execution.events

    later = MarketCalendar((Closure(t + timedelta(minutes=15), t + timedelta(hours=3), START),))
    replay = Replay(CFG, 15, "S01", initial_equity=EQUITY, news=clear, calendar=later)
    feed_bars(replay, pre + [trigger, bar_at(t)])
    entry, = replay.execution.events
    replay.feed(Quote(t + timedelta(hours=3), 2020, 2020.02))
    exit_ = replay.execution.events[-1]
    assert exit_["reason"] == "TARGET_GAP"
    assert exit_["price"] == entry["tp"]


@pytest.mark.parametrize("bid", [None, OHLC(2000, float("nan"), 1999, 2000),
                                 OHLC(2000, float("inf"), 1999, 2000),
                                 OHLC(2000, 1999, 1998, 2000)])
def test_iqa_invalid_or_malformed_ohlc_is_no_trade(bid):
    replay = Replay(CFG, 15, "S05", initial_equity=EQUITY, news=clear)
    replay.feed(Quote(START, 2000, 2000.02))
    replay.feed(replace(bar_at(START), bid=bid))
    assert replay.signals[-1].reason_codes == ("INVALID_OR_INCOMPLETE_CANDLE",)
    assert not replay.execution.events


def test_iqa_duplicate_out_of_order_and_conflicting_open_quotes_are_causal():
    replay = armed()
    t = replay.pending.entry_at
    good = Quote(t, 2000, 2000.02)
    replay.feed(good)
    first = replay.execution.events[:]
    for q in (good, Quote(t, 2010, 2010.02), Quote(t-timedelta(minutes=15), 2000, 2000.02)):
        with pytest.raises(ValueError, match="availability"):
            replay.feed(q)
    assert replay.execution.events == first
    duplicate = replace(bar_at(t-timedelta(minutes=15)), available_at=t + timedelta(seconds=1))
    replay.feed(duplicate)
    assert replay.signals[-1].reason_codes == ("OUT_OF_ORDER_CANDLE",)
    replay.feed(bar_at(t, bid=2001))  # conflicts with the already observed open
    assert replay.signals[-1].direction == "NO_TRADE"
    assert "INVALID_OR_INCOMPLETE_CANDLE" in replay.signals[-1].reason_codes
    replay.feed(Quote(t + timedelta(minutes=15), 1990, 1990.02))
    assert replay.execution.events[-1]["reason"] == "DATA_GAP"


def test_iqa_delayed_close_can_observe_exit_if_no_later_open_has_intervened():
    replay = armed()
    t = replay.pending.entry_at
    b = bar_at(t, width=10)
    replay.feed(opening(b))
    delayed = replace(b, available_at=b.closes_at + timedelta(seconds=20))
    replay.feed(delayed)
    assert replay.execution.events[-1]["reason"] == "STOP"
    assert replay.execution.events[-1]["observed_at"] == delayed.available_at.isoformat()

    replay = armed()
    t = replay.pending.entry_at
    replay.feed(opening(b))
    replay.feed(Quote(b.closes_at, 1999, 1999.02))
    replay.feed(delayed)
    assert [e.get("reason") for e in replay.execution.events] == [None, "DATA_GAP"]
    assert replay.execution.events[-1]["observed_at"] == b.closes_at.isoformat()


def test_iqa_late_quote_keeps_newer_pending_and_cannot_cover_prior_gap():
    replay = armed()
    t = replay.pending.entry_at
    late = Quote(t-timedelta(minutes=15), 2000, 2000.02, available_at=t)
    replay.feed(late)
    assert replay.pending is not None
    replay.feed(Quote(t, 2000, 2000.02))
    assert [e["event"] for e in replay.execution.events] == ["ENTRY"]


def tick_oracle(side, sl, tp, ticks):
    for _, bid, ask in ticks:
        px = bid if side == 1 else ask
        if side*(px-sl) <= 0:
            return "STOP"
        if side*(px-tp) >= 0:
            return "TARGET"
    return None


def minute_oracle(side, sl, tp, ticks):
    minutes = {}
    for t, bid, ask in ticks:
        minute = t.replace(second=0, microsecond=0)
        minutes.setdefault(minute, []).append(bid if side == 1 else ask)
    for prices in minutes.values():
        if min(side*(px-sl) for px in prices) <= 0:
            return "STOP"
        if max(side*(px-tp) for px in prices) >= 0:
            return "TARGET"
    return None


@pytest.mark.parametrize("tf", [5, 15])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("target_first", [True, False])
def test_iqa_intrabar_m5_m15_vs_independent_m1_and_tick_paths(tf, side, target_first):
    replay = armed(tf)
    t = replay.pending.entry_at
    direction = "LONG" if side == 1 else "SHORT"
    if side < 0:
        signal = replay.pending
        replay.pending = replace(signal, direction=direction)
    replay.feed(Quote(t, 2000, 2000.02))
    position, = replay.execution.positions
    sl, tp = position.plan.sl, position.plan.tp
    first, second = (tp + side*0.1, sl - side*0.1) if target_first else (sl - side*0.1, tp + side*0.1)
    # The same market open and extrema, but the two paths reverse touch order.
    path = [(t, 2000, 2000.02)]
    for i, price in enumerate((first, second)):
        bid = price if side == 1 else price - 0.02
        ask = price if side == -1 else price + 0.02
        path.append((t + timedelta(minutes=1+2*i), bid, ask))
    path.append((t + timedelta(minutes=tf, seconds=-1), 2000, 2000.02))
    series_bid, series_ask = ([p[col] for p in path] for col in (1, 2))
    replay.feed(replace(bar_at(t, tf),
                        bid=OHLC(series_bid[0], max(series_bid), min(series_bid), series_bid[-1]),
                        ask=OHLC(series_ask[0], max(series_ask), min(series_ask), series_ask[-1])))
    expected = "TARGET" if target_first else "STOP"
    assert tick_oracle(side, sl, tp, path) == minute_oracle(side, sl, tp, path) == expected
    assert replay.execution.events[-1]["reason"] == "STOP"


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("equity", [100, 800, 799.9999998, 1000, 10000000])
@pytest.mark.parametrize("commission,slippage", [(0, 0), (7, 0.025)])
def test_iqa_risk_independent_decimal_lot_oracle(side, equity, commission, slippage):
    cfg = replace(CFG, commission_per_lot=commission, slippage=slippage)
    plan, why = RiskGate(cfg, clear).plan(START, 2000.0, 2000.02, side, 2/3, equity, 0,
                                         market_fill=True)
    budget = Decimal(str(equity)) / Decimal(400)
    per_lot = Decimal(100) * (Decimal(1) + Decimal(str(slippage))) + Decimal(commission)
    cents = min(budget * Decimal(100) // per_lot, 10000)
    if not cents:
        assert plan is None and why == "UNDERSIZED_OR_OVER_BUDGET"
    else:
        lot = cents / Decimal(100)
        assert Decimal(str(plan.lot)) == lot
        assert Decimal(str(plan.planned_loss_usd)) == lot * per_lot
        assert Decimal(str(plan.planned_loss_usd)) <= budget
        ref = 2000.02 + slippage if side == 1 else 2000.0 - slippage
        assert plan.reference_price == pytest.approx(ref)
        assert plan.sl == pytest.approx(ref - side)
        assert plan.tp == pytest.approx(ref + side*2)


@pytest.mark.parametrize("side", [1, -1])
def test_iqa_risk_floating_equity_costs_and_aggregate_exposure(side):
    cfg = replace(CFG, max_positions=2, commission_per_lot=7, slippage=0.025)
    replay = armed(cfg=cfg)
    t = replay.pending.entry_at
    signal = replace(replay.pending, direction="LONG" if side == 1 else "SHORT")
    replay.pending = signal
    q = Quote(t, 2000, 2000.02)
    replay.feed(q)
    p1, = replay.execution.positions
    expected = EQUITY - (0.02*100 + 2*0.025*100 + 7)*p1.plan.lot
    assert replay.execution.equity(q.bid, q.ask) == pytest.approx(expected)
    replay.feed(bar_at(t))
    t2 = t + timedelta(minutes=15)
    replay.pending = replace(signal, timestamp=t2, entry_at=t2)
    replay.feed(Quote(t2, q.bid, q.ask))
    p1, p2 = replay.execution.positions
    assert p2.plan.equity == pytest.approx(expected)
    assert sum(p.plan.planned_loss_usd for p in (p1, p2)) > EQUITY * 0.0025
    assert sum(p.plan.planned_loss_usd for p in (p1, p2)) <= (EQUITY + expected) * 0.0025
    wide = bar_at(t2, width=10)
    replay.feed(wide)
    assert replay.execution.balance == pytest.approx(
        EQUITY - p1.plan.planned_loss_usd - p2.plan.planned_loss_usd)


def decimal_ema(values, n, *, seed_mean=False):
    start = n if seed_mean else 1
    alpha = (Decimal(1) if seed_mean else Decimal(2)) / (n if seed_mean else n+1)
    values = list(values)
    result = [None] * (start-1) + [sum(values[:start]) / start]
    for value in values[start:]:
        result.append((1-alpha)*result[-1] + alpha*value)
    return result


def test_iqa_independent_decimal_indicators_with_mixed_dm_ties():
    from xauusd.research.features import Indicators

    engine = FeatureEngine(CFG, 15)
    indicator = Indicators(CFG)
    rows, frames, inputs = [], [], []
    for i in range(71):
        price = Decimal(2000) + Decimal((i*17) % 25 - 12)/4
        # Repeated/outside and inside bars produce both ties and directional shifts.
        width = Decimal(1 + (i % 6))/4
        inputs.append((price+width, price-width, price))
        bar = bar_at(START + timedelta(minutes=15*i), bid=float(price), width=float(width))
        rows.append(indicator.update(bar.bid))
        frames.append(engine.update(bar).values)

    moves = [(h-ph, pl-l) for (ph, pl, _), (h,l,_) in zip(inputs, inputs[1:])]
    dm = [[max(Decimal(0), u) if u > d else Decimal(0) for u, d in moves],
          [max(Decimal(0), d) if d > u else Decimal(0) for u, d in moves]]
    tr = [inputs[0][0]-inputs[0][1]] + [
        max(h-l, abs(h-pc), abs(l-pc)) for (_, _, pc), (h,l,_) in zip(inputs, inputs[1:])
    ]
    plus, minus = (decimal_ema(series, 14, seed_mean=True)[13:] for series in dm)
    dx = [100*abs(p-m)/(p+m) if p+m else Decimal(0) for p,m in zip(plus,minus)]
    expected = {
        "ema_fast": decimal_ema([c for _,_,c in inputs], 20),
        "ema_slow": decimal_ema([c for _,_,c in inputs], 50),
        "atr": decimal_ema(tr, 14, seed_mean=True),
        "adx": [None]*14 + decimal_ema(dx, 14, seed_mean=True),
    }
    for i, row in enumerate(rows, start=1):
        for key, series in expected.items():
            value = series[i-1]
            if (key == "ema_fast" and i < 20) or (key == "ema_slow" and i < 50) or value is None:
                assert row[key] is None
            else:
                assert row[key] == pytest.approx(float(value), rel=1e-12)
        if i >= 20:
            closes = [c for _,_,c in inputs[i-20:i]]
            mean = sum(closes) / 20
            width = 2*(sum((c-mean)**2 for c in closes)/20).sqrt()
            assert frames[i-1]["bb_upper"] == pytest.approx(float(mean+width), rel=1e-12)
            assert frames[i-1]["bb_lower"] == pytest.approx(float(mean-width), rel=1e-12)
        if i >= 21:
            prior = inputs[i-21:i-1]
            assert frames[i-1]["donchian_high"] == float(max(h for h,_,_ in prior))
            assert frames[i-1]["donchian_low"] == float(min(l for _,l,_ in prior))


def test_iqa_flat_zero_denominators_produce_warmup_and_no_trade():
    replay = Replay(CFG, 15, "S05", initial_equity=EQUITY, news=clear)
    feed_bars(replay, [bar_at(START+timedelta(minutes=15*i), width=0, spread=0) for i in range(220)])
    last = replay.signals[-1]
    assert last.direction == "NO_TRADE"
    assert last.feature_snapshot["h1_adx"] == last.feature_snapshot["adx"] == last.feature_snapshot["atr"] == 0
    assert "contraction" not in last.feature_snapshot
    assert "WARMUP_LTF" in last.reason_codes


def test_iqa_regime_and_standalone_boundaries_and_arbitration():
    from xauusd.research.strategies import Proposal, arbitrate, classify, propose

    v = dict(h1_ema_fast=2, h1_ema_slow=1, h1_adx=25, expansion=1.0, atr=1, spread=0.02,
             prev_close=9, prev_ema_fast=9, close=11, ema_fast=10, bb_upper=11, bb_lower=9,
             prev_bb_upper=12, prev_bb_lower=9.5, contraction=0.80,
             donchian_high=10, donchian_low=7, asian_high=10, asian_low=8)

    def outcome(s, row):
        regime = classify(row, CFG)
        winner, reason, _ = propose(s, regime, row, CFG)
        return regime, winner.strategy_id if winner else None, reason

    assert outcome("S05", v) == ("TRENDING", "S01", None)
    assert outcome("S05", v | {"h1_adx": 20}) == ("RANGING", "S02", None)
    assert outcome("S05", v | {"h1_adx": math.nextafter(20, math.inf)}) == (
        "UNKNOWN", None, "REGIME_NOT_ROUTABLE")
    assert outcome("S01", v | {"h1_adx": math.nextafter(25, 0)})[1] is None
    assert outcome("S03", v | {"h1_adx": 22}) == ("UNKNOWN", "S03", None)
    assert outcome("S05", v | {"expansion": 1.20}) == ("VOLATILITY_EXPANSION", "S03", "PRIORITY_SELECTED")
    assert outcome("S05", v | {"expansion": math.nextafter(1.20, 0)})[1] == "S01"
    assert outcome("S05", v | {"expansion": 1.2, "contraction": math.nextafter(.8, math.inf)})[1] == "S04"
    assert outcome("S03", v | {"close": 10})[1] is None
    assert arbitrate((Proposal("S04", -1, "SHORT"), Proposal("S03", 1, "LONG")), CFG.priority) == (
        None, "OPPOSING_SIGNALS")


@pytest.mark.parametrize("tf", [5, 15])
@pytest.mark.parametrize("cut", [0, 1, 2, 217, 433])
def test_iqa_prefix_at_open_or_close_under_future_mutation(tf, cut):
    pre, trigger = setup(tf)
    bars = pre + [trigger, bar_at(trigger.closes_at, tf)]
    events = [event for b in bars for event in (opening(b), b)]
    boundary = cut if cut != 433 else len(events)-1
    prefix_event = events[:boundary]
    alternative = []
    for event in events[boundary:]:
        if isinstance(event, Candle):
            alternative.append(replace(event, complete=False))
        else:
            alternative.append(replace(event, bid=event.bid+40, ask=event.ask+40))
    results = []
    for sequence in (prefix_event, events, prefix_event+alternative):
        replay = Replay(CFG, tf, "S01", initial_equity=EQUITY, news=clear)
        for event in sequence:
            replay.feed(event)
        results.append((replay.signals, replay.execution.events))
    for found in results[1:]:
        for prefix, series in zip(results[0], found):
            assert prefix == series[:len(prefix)]


def test_iqa_news_uses_publication_not_scheduled_time_and_missing_fails_closed():
    pre, trigger = setup()
    release = trigger.closes_at + timedelta(minutes=1)
    decision_times = []

    def calendar_pit(t):
        decision_times.append(t)
        return NewsStatus.CLEAR if t < release else NewsStatus.BLOCKED

    live = Replay(CFG, 15, "S01", initial_equity=EQUITY, news=calendar_pit)
    feed_bars(live, pre+[trigger])
    live.feed(Quote(trigger.closes_at, 2000, 2000.02))
    assert live.execution.events[-1]["event"] == "ENTRY"
    assert set(decision_times) == {trigger.closes_at}
    assert calendar_pit(release) is NewsStatus.BLOCKED
    missing = Replay(CFG, 15, "S01", initial_equity=EQUITY)
    feed_bars(missing, pre+[trigger])
    assert "NEWS_UNAVAILABLE" in missing.signals[-1].reason_codes


@pytest.mark.parametrize("t,elapsed,london_hour", [
    (datetime(2026, 3, 29, 7, tzinfo=UTC), 6, 7),
    (datetime(2026, 10, 25, 8, tzinfo=UTC), 8, 8),
])
def test_iqa_dst_full_asian_range_and_expiry(t, elapsed, london_hour):
    from xauusd.research.features import session_bounds

    cfg = replace(CFG, ema_fast=2, ema_slow=3, adx_period=2, atr_period=2,
                  bollinger_period=2, donchian_period=2, volatility_lookback=2)
    start, end, london, stop = session_bounds(t, cfg)
    assert (end-start).total_seconds() == elapsed*3600
    assert london.hour == london_hour
    assert session_bounds(t, replace(cfg, asian_end="01:30")) is None
    step = timedelta(minutes=15)
    full = [bar_at(start + step*i) for i in range((london-start)//step)]
    candidate = bar_at(london, bid=2003)
    for missing in (False, True):
        engine = FeatureEngine(cfg, 15)
        for bar in (full[1:] if missing else full):
            engine.update(bar)
        result = engine.update(candidate)
        assert ("asian_high" in result.values) is not missing
        tail = engine.update(bar_at(stop-step))
        assert "asian_high" not in tail.values


def test_iqa_schema_reason_codes_and_registry():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(Path("schemas/phase_03b_signal.v1.schema.json").read_text())
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    replay = armed()
    boundary = replay.pending.entry_at
    replay.feed(replace(bar_at(boundary + timedelta(days=1)), available_at=boundary))
    serialized = [json.loads(canonical_json(s.as_json())) for s in replay.signals]
    assert serialized[-1]["reason_codes"] == ["INVALID_OR_INCOMPLETE_CANDLE"]
    for decision in serialized:
        validator.validate(decision)
    assert replay.signal_engine.config_hash == "6779bd7d4fefd41ed345f353bce7e1ab512c00783c73e7515e2435714eac6ad2"
