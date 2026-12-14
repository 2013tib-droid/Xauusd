from dataclasses import replace
from datetime import datetime, timedelta
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from xauusd.indicators import ema
from xauusd.research.config import EXPERIMENTS, TIMEFRAMES, canonical_json, load_config
from xauusd.research.features import FeatureEngine, Indicators, session_bounds
from xauusd.research.market import OHLC, Quote, UTC
from xauusd.research.replay import Replay
from xauusd.research.risk import NewsStatus
from xauusd.research.signals import SignalEngine
from xauusd.research.strategies import Proposal, arbitrate, classify
from xauusd.research.synthetic import (
    INITIAL_EQUITY, SCENARIOS, candle, clear_synthetic_news, event_stream, fixtures, run_suite,
)

CFG = load_config()
LONDON_OPEN = datetime(2026, 3, 29, 7, tzinfo=UTC)


def make_replay(minutes, strategy, events, cfg=CFG, news=clear_synthetic_news, equity=INITIAL_EQUITY):
    replay = Replay(cfg, minutes, strategy, initial_equity=equity, news=news)
    for e in events:
        replay.feed(e)
    return replay


def signal_bar(minutes=15):
    bars = list(fixtures("bullish_reclaim", minutes))
    i = next(i for i, bar in enumerate(bars) if bar.opens_at == LONDON_OPEN)
    return bars[:i + 1], bars[i + 1]


def signal_with(history, bar, cfg=CFG, strategy="S01", news=clear_synthetic_news, equity=INITIAL_EQUITY):
    engine = SignalEngine(cfg, 15, strategy, news)
    for event in [*history, bar]:
        result = engine.on_candle(event, equity=equity, positions=0)
    return result


def test_ema_atr_adx_independent_hand_calculation_and_legacy_ema_parity():
    cfg = replace(CFG, ema_fast=2, ema_slow=3, atr_period=3, adx_period=2)
    source = [OHLC(c, h, l, c) for h, l, c in [(11, 9, 10), (13, 10, 12), (14, 11, 13),
                                               (13, 9, 10), (12, 8, 9), (15, 9, 14)]]
    indicator = Indicators(cfg)
    values = [indicator.update(bar) for bar in source]
    assert values[0] == {"ema_fast": None, "ema_slow": None, "atr": None, "adx": None}
    assert values[1]["ema_fast"] == pytest.approx(34 / 3)
    assert values[2]["ema_slow"] == pytest.approx(12)
    assert values[2]["atr"] == pytest.approx(8 / 3)
    assert values[3]["atr"] == pytest.approx(28 / 9)
    # First DX is 100. Next smoothed DM+ = 0.75 and DM- = 1, so DX = 100/7.
    assert values[2]["adx"] is None
    assert values[3]["adx"] == pytest.approx((100 + 100 / 7) / 2)
    assert values[4]["adx"] == pytest.approx((values[3]["adx"] + 500 / 11) / 2)
    for key, period in (("ema_fast", 2), ("ema_slow", 3)):
        expected = ema(pd.Series([b.close for b in source]), period).to_numpy()
        assert [row[key] for row in values[period-1:]] == pytest.approx(expected[period-1:])


def test_bollinger_donchian_and_trailing_ratios():
    engine = FeatureEngine(CFG, 15)
    bars = list(fixtures("london_expansion", 15))
    frames = [engine.update(b).values for b in bars]
    i = next(i for i, bar in enumerate(bars) if bar.opens_at == LONDON_OPEN)
    frame = frames[i]
    samples = np.array([b.bid.close for b in bars[i - 19:i + 1]])
    assert frame["bb_upper"] == pytest.approx(samples.mean() + 2 * samples.std(ddof=0))
    assert frame["bb_lower"] == pytest.approx(samples.mean() - 2 * samples.std(ddof=0))
    assert frame["donchian_high"] == max(b.bid.high for b in bars[i - 20:i])
    assert frame["donchian_high"] < bars[i].bid.close < bars[i].bid.high
    assert frame["donchian_low"] == min(b.bid.low for b in bars[i - 20:i])
    baseline = sum(f["atr"] for f in frames[i - 21:i - 1]) / 20
    assert frame["contraction"] == pytest.approx(frames[i - 1]["atr"] / baseline)
    assert frame["expansion"] == pytest.approx(frame["atr"] / frames[i - 1]["atr"])


@pytest.mark.parametrize("minutes", TIMEFRAMES)
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_standalone_and_adaptive_routes(minutes, scenario):
    source, direction = SCENARIOS[scenario]
    events = event_stream(list(fixtures(scenario, minutes)))
    strategies = EXPERIMENTS if source is None else tuple(dict.fromkeys((source, "S04", "S05")))
    signals = {s: make_replay(minutes, s, events).signals for s in strategies}
    if source is None:
        assert all(s.direction == "NO_TRADE" for decisions in signals.values() for s in decisions)
        assert any(s.regime == "VOLATILITY_EXPANSION" for s in signals["S05"])
        return
    standalone = next(row for row in signals[source] if row.direction == direction)
    adaptive = next(row for row in signals["S05"] if row.timestamp == standalone.timestamp)
    assert (adaptive.source_strategy_id, adaptive.direction) == (source, direction)
    assert adaptive.feature_snapshot == standalone.feature_snapshot
    if scenario == "london_expansion":
        assert tuple(p.strategy_id for p in adaptive.candidates) == ("S03", "S04")
        assert "PRIORITY_SELECTED" in adaptive.reason_codes
    if scenario == "london_only":
        assert adaptive.feature_snapshot["contraction"] > CFG.contraction_ratio
    if source == "S04":
        assert datetime.fromisoformat(adaptive.feature_snapshot["asian_closed_at"]) < adaptive.timestamp


def test_regime_thresholds_and_deterministic_arbitration():
    features = {"h1_ema_fast": 1, "h1_ema_slow": 2, "h1_adx": 20, "expansion": 1, "atr": 1, "spread": 0.15}
    for change, expected in [
        ({}, "RANGING"), ({"h1_adx": 22}, "UNKNOWN"), ({"h1_adx": 25}, "TRENDING"),
        ({"h1_adx": 25, "expansion": 1.2}, "VOLATILITY_EXPANSION"),
        ({"spread": 0.151, "expansion": 1.2}, "DISLOCATED"), ({"h1_adx": None}, "UNKNOWN"),
    ]:
        assert classify(features | change, CFG) == expected
    s3, s4 = Proposal("S03", 1, "A"), Proposal("S04", 1, "B")
    assert arbitrate((s4, s3), CFG.priority) == (s3, "PRIORITY_SELECTED")
    assert arbitrate((s3, s4), ("S04", "S03", "S02", "S01")) == (s4, "PRIORITY_SELECTED")
    assert arbitrate((s3, replace(s4, side=-1)), CFG.priority) == (None, "OPPOSING_SIGNALS")


@pytest.mark.parametrize("minutes", TIMEFRAMES)
def test_h1_as_of_and_contiguous_partition(minutes):
    bars = list(fixtures("london_expansion", minutes))
    engine = FeatureEngine(CFG, minutes)
    h1 = [engine.update(bar) for bar in bars]
    i = next(i for i, b in enumerate(bars) if b.opens_at == LONDON_OPEN)
    before, after = h1[i-1].values, h1[i].values
    assert before["h1_closed_at"] == after["h1_closed_at"] == LONDON_OPEN.isoformat()
    assert before["h1_ema_fast"] == after["h1_ema_fast"]
    assert before["h1_adx"] == after["h1_adx"] == 0
    engine = FeatureEngine(CFG, minutes)
    for bar in bars[:i-2]:
        engine.update(bar)
    broken = engine.update(bars[i-1])
    assert {"MISSING_CANDLE", "INCOMPLETE_H1"} <= set(broken.reasons)
    assert broken.values["h1_closed_at"] is None
    assert broken.values["h1_adx"] is None
    assert "INCOMPLETE_H1" in engine.update(bars[i]).reasons


@pytest.mark.parametrize("offset,flag,reason", [
    (1, True, "ENTRY_BOUNDARY_MISSED"), (61, True, "STALE_CANDLE"),
    (-1, True, "INVALID_OR_INCOMPLETE_CANDLE"), (0, False, "INVALID_OR_INCOMPLETE_CANDLE"),
])
def test_availability_and_completeness_fail_closed(offset, flag, reason):
    history, bar = signal_bar()
    result = signal_with(history, replace(bar, available_at=bar.closes_at + timedelta(seconds=offset), complete=flag))
    assert result.direction == "NO_TRADE"
    assert reason in result.reason_codes
    assert result.entry_at is None


@pytest.mark.parametrize("day,asia_hours,london_utc", [(28, 7, 8), (29, 6, 7)])
def test_spring_dst(day, asia_hours, london_utc):
    stamp = datetime(2026, 3, day, 12, tzinfo=UTC)
    start, end, london, _ = session_bounds(stamp, CFG)
    assert end - start == timedelta(hours=asia_hours)
    assert london.hour == london_utc


def test_fall_dst_and_invalid_wall_edges():
    fall = datetime(2026, 10, 25, 12, tzinfo=UTC)
    start, end, london, _ = session_bounds(fall, CFG)
    assert end - start == timedelta(hours=8)
    assert london.hour == 8
    cfg = replace(CFG, asian_end="01:30")
    assert session_bounds(fall, cfg) is None  # fold
    assert session_bounds(LONDON_OPEN, cfg) is None  # gap


def test_exact_session_window_and_missing_asian_slot():
    bars = list(fixtures("london_only", 15))
    i = next(i for i, bar in enumerate(bars) if bar.opens_at == LONDON_OPEN)
    assert signal_with(bars[:i], bars[i], strategy="S04").direction == "LONG"
    cfg = replace(CFG, london_start="08:15", london_end="08:30")
    early = signal_with(bars[:i], bars[i], cfg=cfg, strategy="S04")
    assert "SESSION_RANGE_UNAVAILABLE" in early.reason_codes
    at_end = signal_with(bars[:i+1], bars[i+1], cfg=cfg, strategy="S04")
    assert "SESSION_RANGE_UNAVAILABLE" in at_end.reason_codes
    _, asia_end, _, _ = session_bounds(LONDON_OPEN, CFG)
    broken = [b for b in bars[:i] if b.closes_at != asia_end]
    result = signal_with(broken, bars[i], strategy="S04")
    assert result.direction == "NO_TRADE"
    assert "asian_high" not in result.feature_snapshot


@pytest.mark.parametrize("news,equity,reason", [
    (None, INITIAL_EQUITY, "NEWS_UNAVAILABLE"),
    (lambda _: NewsStatus.BLOCKED, INITIAL_EQUITY, "NEWS_BLACKOUT"),
    (clear_synthetic_news, 1, "UNDERSIZED_OR_OVER_BUDGET"),
])
def test_gate_without_calendar_blackout_and_insufficient_equity(news, equity, reason):
    history, bar = signal_bar()
    signal = signal_with(history, bar, news=news, equity=equity)
    assert (signal.direction, signal.risk, signal.score) == ("NO_TRADE", None, None)
    assert reason in signal.reason_codes


def test_spread_at_close_and_open_and_exact_entry_quotes():
    history, bar = signal_bar()
    ask = OHLC(*(getattr(bar.bid, field) + 1 for field in ("open", "high", "low", "close")))
    assert signal_with(history, replace(bar, ask=ask)).regime == "DISLOCATED"
    replay = make_replay(15, "S01", event_stream([*history, bar]))
    assert replay.pending is not None
    replay.feed(Quote(bar.closes_at, 2100, 2101))
    assert replay.execution.events == [
        {"event": "REJECTED", "timestamp": bar.closes_at.isoformat(),
         "signal_timestamp": bar.closes_at.isoformat(), "reason": "SPREAD_ATR_LIMIT"}
    ]


def test_fill_reanchors_bracket_and_sizes_cost_inclusive_risk():
    history, bar = signal_bar()
    cfg = replace(CFG, commission_per_lot=7.0, slippage=0.01)
    replay = make_replay(15, "S01", event_stream([*history, bar]), cfg)
    signal = replay.pending
    replay.feed(Quote(bar.closes_at, 2100, 2100.02))
    entry = replay.execution.events[-1]
    assert entry["timestamp"] == entry["signal_timestamp"] == bar.closes_at.isoformat()
    assert entry["reference_price"] == pytest.approx(2100.03)
    assert entry["reference_price"] != signal.risk.reference_price
    distance = 1.5 * signal.feature_snapshot["atr"]
    assert entry["sl"] == pytest.approx(2100.03 - distance)
    assert entry["tp"] == pytest.approx(2100.03 + 2 * distance)
    assert entry["budget_usd"] == 25
    assert entry["planned_loss_usd"] == pytest.approx(entry["lot"] * (100 * distance + 8))
    assert entry["planned_loss_usd"] <= 25 < entry["planned_loss_usd"] + 0.01 * (100 * distance + 8)


@pytest.mark.parametrize("strategy,scenario", [("S01", "bullish_reclaim"), ("S01", "bearish_reclaim")])
def test_ambiguous_ohlc_prefers_stop_for_long_and_short(strategy, scenario):
    bars = list(fixtures(scenario, 15))
    last = bars[-4]
    replay = make_replay(15, strategy, event_stream(bars[:-3]))
    assert replay.pending is not None
    wide = candle(last.closes_at, 15, last.bid.close, half_range=10)
    for event in event_stream([wide]):
        replay.feed(event)
    enter, exit_ = replay.execution.events
    assert exit_["reason"] == "STOP"
    assert not exit_["at_open"]
    assert exit_["price"] == enter["sl"]
    assert exit_["observed_at"] == wide.available_at.isoformat()
    assert not replay.execution.positions


def test_short_uses_bid_for_entry_ask_for_exit():
    bars = list(fixtures("bearish_reclaim", 15))[:-3]
    replay = make_replay(15, "S01", event_stream(bars))
    t = bars[-1].closes_at
    replay.feed(Quote(t, 2000, 2000.02))
    position, = replay.execution.positions
    sl = position.plan.sl
    assert position.plan.reference_price == 2000
    bid = OHLC(2000, sl - 0.01, 1999.9, 2000)
    ask = OHLC(2000.02, sl + 0.01, 1999.92, 2000.02)
    next_bar = candle(t, 15, 2000)
    replay.feed(replace(next_bar, bid=bid, ask=ask))
    assert replay.execution.events[-1]["price"] == sl
    assert replay.execution.events[-1]["reason"] == "STOP"
    assert CFG.hash == replay.execution.events[0]["config_hash"]


def test_time_stop_uses_observed_open_at_120_minutes():
    history, bar = signal_bar()
    bars = [candle(bar.closes_at + timedelta(minutes=15 * n), 15, bar.bid.close) for n in range(9)]
    replay = make_replay(15, "S01", event_stream([*history, bar, *bars]))
    entry, exit_ = replay.execution.events[:2]
    assert exit_["reason"] == "TIME_STOP"
    t_in, t_out = map(datetime.fromisoformat, (entry["timestamp"], exit_["observed_at"]))
    assert t_out - t_in == timedelta(minutes=120)
    assert exit_["price"] == bars[8].bid.open


def test_missing_open_and_missing_coverage_have_no_assumed_fills():
    history, bar = signal_bar()
    stamp = bar.closes_at
    replay = make_replay(15, "S01", event_stream([*history, bar]))
    replay.feed(Quote(stamp + timedelta(minutes=15), 2100, 2100.02))
    assert replay.execution.events[0]["reason"] == "ENTRY_QUOTE_MISSING"
    assert not replay.execution.positions
    replay = make_replay(15, "S01", event_stream([*history, bar]))
    replay.feed(Quote(stamp, 2100, 2100.02))
    replay.feed(Quote(stamp + timedelta(minutes=15), 2090, 2090.02))
    assert replay.execution.events[-1]["reason"] == "DATA_GAP"
    assert replay.execution.events[-1]["price"] == 2090
    assert not replay.execution.positions


def test_entry_boundary_is_not_retroactive_or_replayed():
    history, bar = signal_bar()
    replay = make_replay(15, "S01", event_stream([*history, bar]))
    replay.feed(Quote(bar.closes_at, 2100, 2100.02))
    with pytest.raises(ValueError, match="availability"):
        replay.feed(Quote(bar.closes_at, 2100, 2100.02))
    with pytest.raises(ValueError, match="timezone-aware"):
        Quote(datetime(2026, 1, 1), 2000, 2000.02)


def test_open_rechecks_news_and_position_limit():
    history, bar = signal_bar()
    calls = []

    def news(timestamp):
        calls.append(timestamp)
        return NewsStatus.CLEAR if len(calls) == 1 else NewsStatus.BLOCKED

    replay = make_replay(15, "S01", event_stream([*history, bar]), news=news)
    replay.feed(Quote(bar.closes_at, 2100, 2100.02))
    assert calls == [bar.closes_at, bar.closes_at]
    assert replay.execution.events[-1]["reason"] == "NEWS_BLACKOUT"
    engine = SignalEngine(CFG, 15, "S01", clear_synthetic_news)
    for event in [*history, bar]:
        signal = engine.on_candle(event, equity=INITIAL_EQUITY, positions=1)
    assert "POSITION_LIMIT" in signal.reason_codes


@pytest.mark.parametrize("minutes", TIMEFRAMES)
def test_prefix_invariance_suffix_changes_and_deterministic_replay(minutes):
    bars = list(fixtures("london_expansion", minutes))
    cutoff = LONDON_OPEN + timedelta(minutes=minutes)
    prefix = [b for b in bars if b.opens_at <= cutoff]
    suffix = [b for b in bars if b.opens_at > cutoff]
    events = event_stream(bars)
    truncated_events = [event for event in events if
                        (event.timestamp if isinstance(event, Quote) else event.available_at) <= cutoff]
    variants = [events, event_stream(prefix + [
        candle(b.opens_at, minutes, 2050, half_range=50) for b in suffix
    ])]
    shortened = make_replay(minutes, "S05", truncated_events)
    for variant in variants:
        full = make_replay(minutes, "S05", variant)
        assert full.signals[:len(shortened.signals)] == shortened.signals
        assert full.execution.events[:len(shortened.execution.events)] == shortened.execution.events
    repeated = make_replay(minutes, "S05", events)
    original = make_replay(minutes, "S05", events)
    assert canonical_json([s.as_json() for s in repeated.signals]) == canonical_json(
        [s.as_json() for s in original.signals])
    assert repeated.execution.events == original.execution.events


def test_schema_validation():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(Path("schemas/phase_03b_signal.v1.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    bars = list(fixtures("london_expansion", 15))
    replay = make_replay(15, "S05", event_stream(bars))
    for signal in replay.signals:
        validator.validate(json.loads(canonical_json(signal.as_json())))
    signal = next(s.as_json() for s in replay.signals if s.risk)
    with pytest.raises(jsonschema.ValidationError):
        validator.validate({**signal, "risk": None})
    with pytest.raises(jsonschema.ValidationError):
        validator.validate({**signal, "direction": "NO_TRADE"})


def test_registry_coverage():
    assert replace(CFG, contraction_ratio=0.75).hash != CFG.hash
    registry = run_suite(CFG, "0" * 40)
    assert {(e["timeframe"], e["strategy_id"], e["scenario"]) for e in registry["experiments"]} == {
        (f"M{tf}", s, f) for tf in TIMEFRAMES for s in EXPERIMENTS for f in SCENARIOS
    }
    assert all(e["config_hash"] == CFG.hash for e in registry["experiments"])


@pytest.mark.parametrize("kwargs", [
    {"ema_fast": 50}, {"risk_pct": 101}, {"contraction_ratio": 1.01}, {"expansion_ratio": 0.8},
    {"max_positions": 0}, {"max_hold_minutes": 7}, {"london_start": "06:00"},
    {"asian_start": "00:00:01"}, {"priority": ("S01", "S01", "S02", "S03")},
])
def test_invalid_config(kwargs):
    with pytest.raises(ValueError):
        replace(CFG, **kwargs)


@pytest.mark.parametrize("gap,reason", [(-15, "STOP_GAP"), (15, "TARGET_GAP")])
def test_gap_fill_uses_executable_open_for_stop_and_order_price_for_target(gap, reason):
    history, bar = signal_bar()
    replay = make_replay(15, "S01", event_stream([*history, bar]))
    stamp = bar.closes_at
    covered = candle(stamp, 15, 2000)
    for event in event_stream([covered]):
        replay.feed(event)
    entry = replay.execution.events[0]
    replay.feed(Quote(covered.closes_at, 2000 + gap, 2000.02 + gap))
    exit_ = replay.execution.events[-1]
    assert exit_["reason"] == reason
    assert exit_["at_open"]
    assert exit_["price"] == (2000 + gap if gap < 0 else entry["tp"])


def test_ohlc_inconsistent_with_observed_open_invalidates_close():
    history, bar = signal_bar()
    events = [e for e in event_stream([*history, bar])
              if not isinstance(e, Quote) or e.timestamp != bar.opens_at]
    events.insert(-1, Quote(bar.opens_at, 2500, 2500.02))
    replay = make_replay(15, "S01", events)
    assert replay.signals[-1].reason_codes == ("INVALID_OR_INCOMPLETE_CANDLE",)
    assert replay.pending is None


def test_ohlc_from_entry_interval_is_not_known_at_entry():
    history, bar = signal_bar()
    valid_open = 2000.0
    tight = candle(bar.closes_at, 15, valid_open)
    wide = replace(tight, bid=replace(tight.bid, high=2100, low=1900),
                   ask=replace(tight.ask, high=2100.02, low=1900.02))
    left = make_replay(15, "S01", event_stream([*history, bar, tight]))
    right = make_replay(15, "S01", event_stream([*history, bar, wide]))
    assert (left.execution.events[0],) == tuple(right.execution.events[:1])
    assert left.execution.positions
    assert right.execution.events[-1]["reason"] == "STOP"
