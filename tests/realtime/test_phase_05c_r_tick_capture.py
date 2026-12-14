import json
import sqlite3
from datetime import timedelta, timezone
from types import SimpleNamespace

import numpy as np
import pytest

from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data.batch import (
    IncompleteBatch, MINUTE, SECOND, MT5TickBatchAdapter, Page, Tick, utc_at, utc_ms,
)
from xauusd.realtime.market_data.tick_capture import collect_synthetic as collect
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks


BASE = 1_740_000_000_000
NOW = BASE + 10 * MINUTE
DTYPE = [(name, dtype) for name, dtype in (
    ("time", "i8"), ("bid", "f8"), ("ask", "f8"), ("last", "f8"),
    ("volume", "i8"), ("time_msc", "i8"), ("flags", "u4"), ("volume_real", "f8"),
)]


def quote(offset, bid=2000):
    return Tick(BASE + offset, float(bid), bid + 0.25, 0.0, 0, 6, 0.0)


def rows(ticks):
    return np.array([(t.event_ms // SECOND, t.bid, t.ask, t.last, t.volume, t.event_ms,
                      t.flags, t.volume_real) for t in ticks], dtype=DTYPE)


class SDK:
    ACCOUNT_TRADE_MODE_DEMO = 0
    COPY_TICKS_ALL = 0
    TIMEFRAME_M1 = 1
    connected = True
    trading_disabled = True
    chart_mode = 0

    def __init__(self, ticks=()):
        self.ticks = list(ticks)
        self.calls = []
        self.native = [{"time": BASE // SECOND, "open": 2000.0, "high": 2000.0,
                        "low": 2000.0, "close": 2000.0}]

    def initialize(self, *, timeout):
        return True

    def shutdown(self):
        pass

    def terminal_info(self):
        return SimpleNamespace(connected=self.connected, tradeapi_disabled=self.trading_disabled)

    def account_info(self):
        return SimpleNamespace(trade_mode=0, login=1, server="stub")

    def symbol_info(self, symbol):
        return SimpleNamespace(chart_mode=self.chart_mode, name=symbol, visible=True,
                               currency_base="XAU", currency_profit="USD", trade_contract_size=100,
                               trade_tick_size=0.01, volume_min=0.01, volume_max=10, volume_step=0.01)

    def copy_ticks_from(self, symbol, start, count, flags):
        assert start.tzinfo is timezone.utc
        self.calls.append((utc_ms(start), count))
        return rows([t for t in self.ticks if t.event_ms >= utc_ms(start)][:count])

    def copy_rates_range(self, symbol, timeframe, start, end):
        assert timeframe == self.TIMEFRAME_M1 and start == end
        return self.native

    def symbol_info_tick(self, symbol):
        tick = self.ticks[-1]
        return SimpleNamespace(time_msc=tick.event_ms, time=tick.event_ms // SECOND,
                               bid=tick.bid, ask=tick.ask)


def adapter(sdk, clock=lambda: utc_at(NOW)):
    result = MT5TickBatchAdapter("XAUUSD", "DEMO LIVE", clock=clock)
    result.api = sdk
    return result


@pytest.fixture
def journal(tmp_path):
    result = TickJournal(tmp_path / "ticks.sqlite", "fixture", BASE)
    yield result
    result.close()


def ingest(journal, low, high, ticks=(), *, received=None):
    at = BASE + high + SECOND if received is None else received
    journal.ingest((Page(BASE + low, BASE + high, at, 42, tuple(ticks)),), at, journal.checkpoint())


def regular_ticks():
    return [quote(second * SECOND) for second in range(5, 65, 5)]


def publish(journal, ticks=None):
    raw = regular_ticks() if ticks is None else ticks
    for high in (10_000, 20_000, 30_000, 40_000, 50_000, 60_000, 65_000):
        low = max(0, high - 25_000)
        ingest(journal, low, high, [(t, 1) for t in raw if BASE + low <= t.event_ms < BASE + high])


def test_snapshot_misses_intermediate_spike(journal):
    ticks = sorted([*regular_ticks(), quote(29_500, 2050)])
    feed = adapter(SDK(ticks[:5]))
    assert feed.api.symbol_info_tick("XAUUSD").bid == 2000
    feed.api.ticks = ticks[:7]
    assert feed.api.symbol_info_tick("XAUUSD").bid == 2000
    for high in (10_000, 20_000, 30_000, 40_000, 50_000, 60_000, 65_000):
        now = BASE + high + 1000
        feed.clock = lambda: utc_at(now)
        feed.api.ticks = [tick for tick in ticks if tick.event_ms <= now]
        pages = feed.pages(BASE + max(0, high - 25_000), BASE + high, timer_ns=lambda: 0)
        journal.ingest(pages, now, journal.checkpoint())
    assert json.loads(journal.db.execute("SELECT bid FROM candles").fetchone()[0])[1] == 2050


def test_equal_timestamps_and_ambiguous_multiplicity(journal):
    a, b = quote(5000), quote(5000, 2001)
    feed = adapter(SDK([a, a, b]))
    pages = feed.pages(BASE, BASE + 10_000, timer_ns=lambda: 0)
    assert pages[0].ticks == ((a, 2), (b, 1))
    ingest(journal, 0, 10_000, pages[0].ticks)
    ingest(journal, 0, 20_000, ((a, 2), (b, 1)))
    ingest(journal, 0, 30_000, ((a, 1), (b, 1)))
    ingest(journal, 25_000, 65_000)
    assert journal.db.execute("SELECT multiplicity, first_receipt_ms FROM ticks ORDER BY multiplicity").fetchall() == [
        (1, BASE + 11_000), (2, BASE + 11_000),
    ]
    reasons = {row[0] for row in journal.db.execute("SELECT reason FROM quality")}
    assert {"AMBIGUOUS_MULTIPLICITY", "AMBIGUOUS_ORDER", "OVERLAP_DISAGREEMENT"} <= reasons
    assert not journal.db.execute("SELECT * FROM candles").fetchall()


def test_pagination_uses_whole_seconds_and_preserves_boundary_duplicates():
    ticks = [quote(i * SECOND) for i in range(8)] + [quote(8000), quote(8000), quote(9000)]
    sdk = SDK(ticks)
    pages = adapter(sdk).pages(BASE, BASE + 9000, limit=4, timer_ns=lambda: 0)
    assert [(p.start_ms, p.end_ms) for p in pages] == [
        (p.start_ms, pages[i + 1].start_ms if i + 1 < len(pages) else BASE + 9000)
        for i, p in enumerate(pages)]
    assert pages[0].start_ms == BASE
    assert sum(count for page in pages for _, count in page.ticks) == 10
    assert pages[-1].ticks[-1] == (quote(8000), 2)
    assert all(limit == 4 for _, limit in sdk.calls)


@pytest.mark.parametrize("count,max_calls,reason", [(4, 32, "SATURATED_SECOND"), (20, 1, "PAGE_BUDGET")])
def test_saturation_leaves_cursor_unchanged(journal, count, max_calls, reason):
    feed = adapter(SDK([quote(50)] * count))
    before = journal.checkpoint()
    with pytest.raises(IncompleteBatch, match=reason):
        feed.pages(BASE, BASE + 3000, limit=4, max_calls=max_calls, timer_ns=lambda: 0)
    assert journal.checkpoint() == before


def test_out_of_order_and_late_correction_preserve_published_prefix(journal):
    publish(journal)
    before = journal.db.execute("SELECT * FROM candles").fetchall()
    late = quote(57_000, 2050)
    feed = adapter(SDK([quote(60_000), late, quote(55_000)]),
                   clock=lambda: utc_at(BASE + 71_000))
    pages = feed.pages(BASE + 55_000, BASE + 70_000, timer_ns=lambda: 0)
    journal.ingest(pages, BASE + 71_000, journal.checkpoint())
    assert journal.db.execute("SELECT * FROM candles").fetchall() == before
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        journal.db.execute("UPDATE candles SET bid='[]'")
    journal.db.rollback()
    reasons, bid = journal.db.execute("SELECT reasons,bid FROM corrections").fetchone()
    assert "LATE_TICK" in json.loads(reasons) and json.loads(bid)[1] == 2050


def test_atomicity_and_restart(tmp_path):
    path = tmp_path / "atomic.sqlite"
    journal = TickJournal(path, "stub", BASE)
    before = journal.checkpoint()
    journal.db.executescript("""
        CREATE TRIGGER abort_cursor BEFORE UPDATE OF cursor_ms ON state
        BEGIN SELECT RAISE(ABORT, 'interrupted write'); END;
    """)
    with pytest.raises(sqlite3.IntegrityError):
        ingest(journal, 0, 10_000, [(quote(5000), 1)])
    assert not journal.db.execute("SELECT * FROM ticks").fetchall()
    assert journal.checkpoint() == before
    journal.db.execute("DROP TRIGGER abort_cursor")
    journal.close()
    journal = TickJournal(path, "stub", BASE)
    assert journal.checkpoint() == before
    ingest(journal, 0, 10_000, [(quote(5000), 1)])
    with pytest.raises(RuntimeError, match="Concurrent"):
        journal.append("RECONNECT", BASE + 11_000, None, expected=before)
    journal.close()
    with pytest.raises(RuntimeError, match="binding"):
        TickJournal(path, "different account", BASE)


def test_recovery_is_journaled_without_publishing_recovered_minutes(journal):
    journal.append("FAULT", BASE + 10_000, "MT5_TERMINAL_DISCONNECTED")
    journal.append("RECONNECT", BASE + 61_000, None)
    publish(journal)
    assert journal.db.execute("SELECT count(*) FROM ticks").fetchone()[0] == 12
    assert journal.db.execute("SELECT count(*) FROM candles").fetchone()[0] == 0
    assert "RECOVERED_UNVERIFIED" in {row[0] for row in journal.db.execute("SELECT coverage FROM candle_quality")}


def test_partial_start_and_open_candle(tmp_path):
    journal = TickJournal(tmp_path / "partial.sqlite", "stub", BASE + 100)
    ingest(journal, 0, 10_000, [(quote(5000), 1)])
    assert journal.db.execute("SELECT reason FROM quality WHERE start_ms=?", (BASE,)).fetchall() == [
        ("PARTIAL_START",),
    ]
    assert journal.db.execute("SELECT count(*) FROM candles").fetchone()[0] == 0
    journal.close()


def test_native_reconciliation_distinguishes_bid_and_ask(journal):
    publish(journal)
    sdk = SDK()
    feed = adapter(sdk)
    result, prices = feed.native_bid_m1(BASE)
    journal.append("NATIVE", NOW, [BASE, result, prices, 0.005])
    sdk.native[0]["high"] = 2001
    result, prices = feed.native_bid_m1(BASE)
    journal.append("NATIVE", NOW, [BASE, result, prices, 0.005])
    sdk.native[0]["time"] += 3600
    assert feed.native_bid_m1(BASE) == ("INCOMPARABLE", None)
    sdk.chart_mode = 1
    assert feed.native_bid_m1(BASE) == ("INCOMPARABLE", None)
    assert journal.db.execute("SELECT status, ask_status FROM reconciliation").fetchall() == [
        ("MATCH", "NOT_VALIDATED"), ("MISMATCH", "NOT_VALIDATED")]
    with pytest.raises(ValueError, match="closed candles"):
        journal.append("NATIVE", BASE, [BASE, "MISSING", None, 0.005])


def test_timestamp_skew_and_invalid_source_epoch():
    sdk = SDK([quote(2000)])
    feed = adapter(sdk, clock=lambda: utc_at(BASE + SECOND))
    with pytest.raises(IncompleteBatch, match="TIMESTAMP"):
        feed.pages(BASE, BASE + SECOND, timer_ns=lambda: 0)
    clocks = iter([utc_at(NOW), utc_at(NOW + 3000)])
    feed.clock = lambda: next(clocks)
    with pytest.raises(IncompleteBatch, match="CLOCK_SKEW"):
        feed.pages(BASE, BASE + SECOND, timer_ns=lambda: 0)
    with pytest.raises(ValueError, match="UTC"):
        utc_ms(utc_at(NOW).astimezone(timezone(timedelta(hours=3))))
    bad = rows([quote(2000)])
    bad[0]["time"] += 3600
    with pytest.raises(ValueError, match="Invalid MT5 tick"):
        Tick.from_row(bad[0])


def test_explicit_closure_and_unexplained_gap(tmp_path):
    journal = TickJournal(tmp_path / "session.sqlite", "stub", BASE, [(BASE, BASE + MINUTE)])
    ingest(journal, 0, 125_000)
    assert journal.db.execute("SELECT start_ms, reason FROM quality ORDER BY start_ms").fetchall() == [
        (BASE, "SCHEDULED_CLOSURE"), (BASE + MINUTE, "UNEXPLAINED_GAP")]
    journal.close()


def test_prefix_replay_and_execution_isolation(tmp_path):
    origin = tmp_path / "capture.sqlite"
    journal = TickJournal(origin, "fixture", BASE)
    publish(journal)
    publish_at = journal.db.execute("SELECT available_ms FROM candles").fetchone()[0]
    assert journal.db.execute("SELECT start_ms FROM candles WHERE available_ms<=?",
                              (publish_at - 1,)).fetchall() == []
    prefix = tmp_path / "prefix.sqlite"
    replay_ticks(origin, prefix)
    ingest(journal, 55_000, 70_000, [(quote(55_000), 1), (quote(58_000, 2050), 1), (quote(60_000), 1)])
    full = tmp_path / "full.sqlite"
    replay_ticks(origin, full)
    with sqlite3.connect(prefix) as p, sqlite3.connect(full) as f:
        assert p.execute("SELECT * FROM candles").fetchall() == f.execute("SELECT * FROM candles").fetchall()
        assert f.execute("SELECT qualified,execution_allowed FROM candle_quality").fetchall() == [(0, 0)]
        assert not f.execute("SELECT name FROM sqlite_master WHERE name LIKE '%signal%'").fetchall()
        for table in ("inputs", "state", "ticks", "quality", "candles", "corrections"):
            assert f.execute(f"SELECT * FROM {table}").fetchall() == journal.db.execute(
                f"SELECT * FROM {table}").fetchall()
    with pytest.raises(FileExistsError):
        replay_ticks(origin, full)
    journal.close()


def test_collector_reconnect_and_batch_api_only(tmp_path, monkeypatch):
    sdk = SDK()
    monkeypatch.setattr("xauusd.realtime.mt5.import_module", lambda _: sdk)
    clock = [BASE + 10_000]
    sdk.ticks = [tick for tick in regular_ticks() if tick.event_ms <= clock[0]]
    feed = MT5TickBatchAdapter("XAUUSD", "DEMO LIVE", clock=lambda: utc_at(clock[0]))
    # The batch transport must never read a sampled quote.
    monkeypatch.setattr(sdk, "symbol_info_tick", lambda _: pytest.fail("read snapshot"))
    path = tmp_path / "loop.sqlite"

    class Stop:
        waits = 0

        def is_set(self):
            return self.waits >= 4

        def wait(self, seconds):
            self.waits += 1
            clock[0] += 10_000
            sdk.connected = self.waits != 1
            sdk.ticks = [tick for tick in regular_ticks() if tick.event_ms <= clock[0]]

    collect(feed, path, Stop(), timer_ns=lambda: (clock[0] - BASE) * 1_000_000)
    with sqlite3.connect(path) as db:
        assert [row[0] for row in db.execute("SELECT kind FROM inputs ORDER BY id")] == [
            "BATCH", "FAULT", "RECONNECT", "BATCH", "BATCH"]
        assert db.execute("SELECT max(event_ms) FROM ticks").fetchone()[0] > BASE + 30_000
    sdk.trading_disabled = False
    with pytest.raises(AdapterError, match="PYTHON_TRADING"):
        adapter(sdk).pages(BASE, BASE + SECOND, timer_ns=lambda: 0)
