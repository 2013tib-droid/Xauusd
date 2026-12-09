"""Probe review independen F0 (B1): penutupan terjadwal tidak boleh menutupi bukti yang hilang."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from xauusd.research.calendar import Closure, MarketCalendar
from xauusd.research.config import load_config
from xauusd.research.market import Candle, OHLC, Quote
from xauusd.research.replay import Execution
from xauusd.research.risk import NewsStatus

T = datetime(2025, 2, 11, 9, tzinfo=timezone.utc)
STEP = timedelta(minutes=15)
CFG = load_config()
SIG = SimpleNamespace(entry_at=T, timestamp=T, session_end=None, feature_snapshot={"atr": 2.0}, strategy_id="S01",
                      source_strategy_id="S01", config_hash=CFG.hash, regime="TRENDING", timeframe="M15",
                      direction="LONG")


def bar(s):
    return Candle(s, s + STEP, s + STEP, OHLC(2000, 2000.5, 1999.5, 2000), OHLC(2000.2, 2000.7, 1999.7, 2000.2))


def run(closure, first_bar):
    ex = Execution(CFG, 15, 10_000, lambda _: NewsStatus.CLEAR, MarketCalendar((closure,)))
    ex.on_quote(Quote(T, 2000.0, 2000.2), SIG)
    if first_bar:
        ex.on_candle(bar(T))
    ex.on_quote(Quote(T + 4 * STEP, 2000.0, 2000.2), None)
    return [e["reason"] for e in ex.events if e["event"] == "EXIT"], ex


def test_missing_bar_before_closure_still_data_gap():
    exits, _ = run(Closure(T + STEP, T + 4 * STEP, T - timedelta(days=1)), first_bar=False)
    assert exits == ["DATA_GAP"]


def test_closure_known_only_after_reopen_still_data_gap():
    exits, _ = run(Closure(T + STEP, T + 4 * STEP, T + 5 * STEP), first_bar=True)
    assert exits == ["DATA_GAP"]


def test_known_closure_with_contiguous_evidence_resumes_both_cursors():
    exits, ex = run(Closure(T + STEP, T + 4 * STEP, T - timedelta(days=1)), first_bar=True)
    assert exits == [] and ex.positions[0].covered_until == ex.positions[0].stop_covered_until == T + 4 * STEP
