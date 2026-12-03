"""Independent adversarial tests for the pinned Phase 05C-R candidate."""

from collections import Counter
from datetime import timedelta, timezone
import json
import sqlite3
import subprocess
import sys

import pytest

from xauusd.realtime.market_data.batch import (
    IncompleteBatch, MT5TickBatchAdapter, utc_at, utc_ms,
)
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks


START = 1_767_225_600_000
BINDING = "independent-fixture"


def quote(offset, bid=2350.0, spread=0.25):
    return {
        "time": (START + offset) // 1000, "time_msc": START + offset,
        "bid": bid, "ask": bid + spread, "last": 0.0,
        "volume": 0, "flags": 6, "volume_real": 0.0,
    }


class Terminal:
    COPY_TICKS_ALL = 0

    def __init__(self, rows):
        self.rows = rows
        self.calls = 0
        self.visible_through = None
        self.disconnected = False
        self.disconnect_on_read = False

    def copy_ticks_from(self, symbol, start, count, flags):
        assert symbol == "XAUUSD" and start.tzinfo is timezone.utc
        self.calls += 1
        self.disconnected = self.disconnect_on_read
        low = utc_ms(start)
        return [
            row for row in self.rows
            if row["time_msc"] >= low
            and (self.visible_through is None or row["time_msc"] <= self.visible_through)
        ][:count]


def feed(terminal, now, monkeypatch):
    adapter = MT5TickBatchAdapter("XAUUSD", "DEMO LIVE", clock=lambda: utc_at(now))
    adapter.api = terminal

    def guard():
        from xauusd.realtime.adapters import AdapterError

        if terminal.disconnected:
            raise AdapterError("TEST_TERMINAL_DISCONNECTED")

    monkeypatch.setattr(adapter, "_account_guard", guard)
    return adapter


def ingest(journal, terminal, low, high, monkeypatch):
    now = START + high + 2000
    terminal.visible_through = now
    pages = feed(terminal, now, monkeypatch).pages(
        START + low, START + high, timer_ns=lambda: 0,
    )
    journal.ingest(pages, now, journal.checkpoint())


@pytest.fixture
def journal(tmp_path):
    result = TickJournal(tmp_path / "capture.db", BINDING, START)
    yield result
    result.close()


def stream():
    return [quote(offset, 2350 + (offset // 5000) % 4, 0.125 + (offset // 5000) % 2 / 4)
            for offset in range(5000, 65_000, 5000)]


def publish(journal, rows, monkeypatch):
    for end in (10_000, 20_000, 30_000, 40_000, 50_000, 60_000, 65_000):
        ingest(journal, Terminal(rows), max(0, end - 20_000), end, monkeypatch)


def test_reordered_overlap_preserves_observed_multiset(journal, monkeypatch):
    a, b, c = quote(1521), quote(1521, 2351.0), quote(1522)
    terminal = Terminal([c, a, b, a])
    ingest(journal, terminal, 0, 4000, monkeypatch)
    terminal.rows.reverse()
    ingest(journal, terminal, 0, 5000, monkeypatch)
    actual = Counter({(ts, json.loads(key)["bid"]): count for ts, key, count, first in
                      journal.db.execute("SELECT * FROM ticks") if first == START + 6000})
    assert actual == Counter({(START + 1521, 2350.0): 2, (START + 1521, 2351.0): 1,
                              (START + 1522, 2350.0): 1})
    assert journal.db.execute("SELECT reason FROM quality").fetchall() == [
        ("AMBIGUOUS_MULTIPLICITY",)]
    assert journal.db.execute("SELECT qualified, execution_allowed FROM batch_health").fetchone() == (0, 0)


@pytest.mark.parametrize("patch", [
    {"bid": float("nan")}, {"ask": float("inf")}, {"ask": "bad"}, {"ask": 2300},
    {"time_msc": START + 1000.5}, {"time": START // 1000},
])
def test_reject_bad_prices_and_precision(journal, monkeypatch, patch):
    with pytest.raises(IncompleteBatch, match="INVALID_TICK"):
        ingest(journal, Terminal([quote(1234) | patch]), 0, 5000, monkeypatch)
    assert journal.checkpoint()[0] == START
    assert journal.db.execute("SELECT count(*) FROM ticks").fetchone() == (0,)


@pytest.mark.parametrize("limit_count,budget,reason", [
    (4, 2, "SATURATED_SECOND"), (7, 2, "SATURATED_SECOND"), (7, 1, "PAGE_BUDGET"),
])
def test_full_page_failure_is_bounded(journal, monkeypatch, limit_count, budget, reason):
    terminal = Terminal([quote(777)] * limit_count)
    adapter = feed(terminal, START + 6000, monkeypatch)
    with pytest.raises(IncompleteBatch, match=reason):
        adapter.pages(START, START + 2000, limit=4, max_calls=budget, timer_ns=lambda: 0)
    assert terminal.calls <= budget
    assert journal.checkpoint() == (START, START, 0, 0, 0)


def test_full_page_with_boundary_witness(monkeypatch):
    terminal = Terminal([quote(995), quote(995, 2351.0), quote(999), quote(1000)])
    pages = feed(terminal, START + 3000, monkeypatch).pages(
        START, START + 1000, limit=4, timer_ns=lambda: 0,
    )
    assert [tick.event_ms - START for tick, _ in pages[0].ticks] == [995, 995, 999]


def test_empty_and_silent_short_reads_advance_with_unverified_coverage(journal, monkeypatch):
    ingest(journal, Terminal([]), 0, 5000, monkeypatch)
    assert journal.checkpoint()[0] == START + 5000
    raw = stream()
    missing = raw[2]
    publish_ends = (15_000, 25_000, 35_000, 45_000, 55_000, 65_000)
    for end in publish_ends:
        ingest(journal, Terminal([row for row in raw if row != missing]),
               max(0, end - 20_000), end, monkeypatch)
    assert journal.checkpoint()[0] == START + 65_000
    assert journal.db.execute(
        "SELECT coverage, qualified, execution_allowed FROM candle_quality"
    ).fetchall() == [("BATCH_UNVERIFIED", 0, 0)]
    # The terminal now has the omitted row, but it is outside the next overlap.
    ingest(journal, Terminal(raw), 50_000, 70_000, monkeypatch)
    assert journal.db.execute(
        "SELECT 1 FROM ticks WHERE event_ms=?", (missing["time_msc"],)
    ).fetchone() is None


def test_terminal_disconnect_after_return_holds_cursor(journal, monkeypatch):
    from xauusd.realtime.adapters import AdapterError

    terminal = Terminal([quote(500)])
    terminal.disconnect_on_read = True
    with pytest.raises(AdapterError, match="DISCONNECTED"):
        ingest(journal, terminal, 0, 5000, monkeypatch)
    assert journal.checkpoint()[-1] == 0
    terminal.disconnect_on_read = terminal.disconnected = False
    ingest(journal, terminal, 0, 5000, monkeypatch)
    assert journal.checkpoint()[0] == START + 5000


def test_independent_bid_ask_oracle_and_availability(journal, monkeypatch):
    raw = stream()
    publish(journal, list(reversed(raw)), monkeypatch)
    start, available, coverage, bid, ask, cutoff = journal.db.execute("SELECT * FROM candles").fetchone()
    members = sorted((r for r in raw if r["time_msc"] < START + 60_000),
                     key=lambda r: r["time_msc"])
    for field, serialized in (("bid", bid), ("ask", ask)):
        vector = [r[field] for r in members]
        assert json.loads(serialized) == [vector[0], max(vector), min(vector), vector[-1]]
    assert (start, available, coverage) == (START, START + 67_000, "BATCH_UNVERIFIED")
    assert available > cutoff > members[-1]["time_msc"]
    assert journal.db.execute("SELECT 1 FROM candles WHERE available_ms < ?", (available,)).fetchone() is None
    native = json.loads(bid)
    journal.append("NATIVE", available, [START, "COMPARABLE", native, 0.005])
    assert journal.db.execute("SELECT status,ask_status FROM reconciliation").fetchone() == (
        "MATCH", "NOT_VALIDATED")


def test_future_and_timezone_are_rejected(journal, monkeypatch):
    adapter = feed(Terminal([quote(9000)]), START + 7000, monkeypatch)
    with pytest.raises(IncompleteBatch, match="TIMESTAMP"):
        adapter.pages(START, START + 5000, timer_ns=lambda: 0)
    with pytest.raises(ValueError, match="UTC"):
        utc_ms(utc_at(START).astimezone(timezone(timedelta(hours=-5))))
    assert journal.checkpoint()[0] == START


@pytest.mark.xfail(strict=True, reason="IQA-01: correction omits ambiguous tie ordering")
def test_late_conflicting_close_must_flag_unverified_order(journal, monkeypatch):
    raw = stream()
    publish(journal, raw, monkeypatch)
    before = journal.db.execute("SELECT * FROM candles").fetchall()
    ingest(journal, Terminal([*raw, quote(55_000, 2358)]), 53_000, 70_000, monkeypatch)
    assert journal.db.execute("SELECT * FROM candles").fetchall() == before
    reasons = json.loads(journal.db.execute("SELECT reasons FROM corrections").fetchone()[0])
    assert "AMBIGUOUS_ORDER" in reasons


@pytest.mark.xfail(strict=True, reason="IQA-02: small backward wall-clock step accepted")
def test_wall_clock_regression_during_first_page_must_fail(monkeypatch):
    adapter = feed(Terminal([]), START + 8000, monkeypatch)
    clock = iter((utc_at(START + 8000), utc_at(START + 7500)))
    adapter.clock = lambda: next(clock)
    with pytest.raises(IncompleteBatch, match="CLOCK"):
        adapter.pages(START, START + 5000, timer_ns=lambda: 0)


def test_restart_after_partial_historical_recovery(journal, tmp_path, monkeypatch):
    path = tmp_path / "capture.db"
    raw = stream()
    ingest(journal, Terminal(raw), 0, 10_000, monkeypatch)
    journal.append("FAULT", START + 12_000, {"reason": "disconnect"})
    journal.append("RECONNECT", START + 42_000, None)
    ingest(journal, Terminal([]), 0, 30_000, monkeypatch)
    reopened = TickJournal(path, BINDING, START)
    try:
        assert reopened.checkpoint()[0:3] == (START + 30_000, START, START + 42_000)
        retained = [row for row in raw if row["time_msc"] >= START + 36_000]
        for low, high in ((15_000, 45_000), (30_000, 60_000), (45_000, 70_000)):
            ingest(reopened, Terminal(retained), low, high, monkeypatch)
        assert reopened.db.execute(
            "SELECT coverage, execution_allowed FROM candle_quality WHERE start_ms=?", (START,)
        ).fetchone() == ("RECOVERED_UNVERIFIED", 0)
        assert reopened.db.execute("SELECT count(*) FROM candles").fetchone() == (0,)
    finally:
        reopened.close()


def test_writer_lock_and_stale_checkpoint(journal, tmp_path, monkeypatch):
    contender = TickJournal(tmp_path / "capture.db", BINDING, START)
    try:
        checkpoint = contender.checkpoint()
        contender.db.execute("PRAGMA busy_timeout=1")
        journal.db.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            contender.append("FAULT", START + 1000, None, expected=checkpoint)
        journal.db.rollback()
        assert contender.checkpoint() == checkpoint
        ingest(journal, Terminal([quote(1250)]), 0, 5000, monkeypatch)
        with pytest.raises(RuntimeError, match="Concurrent"):
            contender.append("FAULT", START + 8000, None, expected=checkpoint)
        assert contender.checkpoint() == journal.checkpoint()
    finally:
        contender.close()


@pytest.mark.parametrize("commit", [False, True], ids=["before_commit", "after_commit"])
def test_hard_process_exit_and_resume(tmp_path, monkeypatch, commit):
    path = tmp_path / "crash.db"
    program = """
import os
import sys
from xauusd.realtime.market_data.batch import Page, Tick
from xauusd.realtime.market_data.tick_journal import TickJournal

path, binding, start, commit = sys.argv[1:]
start = int(start)
journal = TickJournal(path, binding, start)
apply = journal._apply
def crash_before_commit(*args):
    apply(*args)
    os._exit(17)

if commit == 'False':
    journal._apply = crash_before_commit
tick = Tick(start + 1250, 2350.0, 2350.25, 0.0, 0, 6, 0.0)
page = Page(start, start + 5000, start + 7000, 0, ((tick, 1),))
journal.ingest((page,), start + 7000, journal.checkpoint())
os._exit(17)
"""
    result = subprocess.run([sys.executable, "-c", program, str(path), BINDING, str(START), str(commit)],
                            check=False)
    assert result.returncode == 17
    reopened = TickJournal(path, BINDING, START)
    try:
        assert reopened.checkpoint()[0] == START + (5000 if commit else 0)
        for table in ("inputs", "ticks"):
            assert reopened.db.execute(f"SELECT count(*) FROM {table}").fetchone() == (int(commit),)
        ingest(reopened, Terminal([quote(1250)]), 0, 6000, monkeypatch)
        assert reopened.db.execute("SELECT multiplicity FROM ticks").fetchall() == [(1,)]
        assert reopened.db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    finally:
        reopened.close()


def test_late_correction_is_deterministic_and_prefix_immutable(journal, tmp_path, monkeypatch):
    raw = stream()
    publish(journal, raw, monkeypatch)
    before = journal.db.execute("SELECT * FROM candles").fetchall()
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        journal.db.execute("DELETE FROM candles")
    journal.db.rollback()
    ingest(journal, Terminal([*raw, quote(56_200, 2359)]), 53_000, 70_000, monkeypatch)
    corrected = journal.db.execute("SELECT * FROM corrections").fetchall()
    assert len(corrected) == 1 and "LATE_TICK" in json.loads(corrected[0][2])
    path = tmp_path / "replayed.db"
    replay_ticks(tmp_path / "capture.db", path)
    with sqlite3.connect(path) as replay:
        assert replay.execute("SELECT * FROM candles").fetchall() == before
        assert replay.execute("SELECT * FROM corrections").fetchall() == corrected


@pytest.mark.xfail(strict=True, reason="IQA-03: replay exposes incomplete destination after process death")
def test_interrupted_replay_must_not_publish_partial_output(journal, tmp_path, monkeypatch):
    ingest(journal, Terminal([quote(1250)]), 0, 5000, monkeypatch)
    ingest(journal, Terminal([quote(1250), quote(5250)]), 0, 10_000, monkeypatch)
    source = tmp_path / "capture.db"
    output = tmp_path / "output.db"
    program = """
import os
import sys
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks

append = TickJournal.append
def exit_after_first_commit(self, *args, **kwargs):
    append(self, *args, **kwargs)
    os._exit(19)

TickJournal.append = exit_after_first_commit
replay_ticks(*sys.argv[1:])
"""
    result = subprocess.run([sys.executable, "-c", program, str(source), str(output)], check=False)
    assert result.returncode == 19
    if output.exists():
        with sqlite3.connect(output) as partial:
            assert partial.execute("SELECT cursor_ms FROM state").fetchone() == (START + 5000,)
    assert not output.exists()


def test_batch_db_cannot_feed_dashboard_or_execution_api(journal, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from xauusd.realtime.__main__ import replay
    from web.quantlab.serve import create_dashboard_app

    publish(journal, stream(), monkeypatch)
    capture = tmp_path / "capture.db"
    execution = tmp_path / "execution.db"
    replay(execution, "mock", "v2")
    with TestClient(create_dashboard_app(execution, capture)) as attached, \
            TestClient(create_dashboard_app(execution)) as control:
        diagnostics_path = "/api/market-data/v1/snapshot"
        assert attached.get(diagnostics_path).status_code == 503
        assert control.get(diagnostics_path).status_code == 404
        for path in ("/api/v2/candles", "/api/v2/signals/history", "/api/v2/signals/latest"):
            actual, expected = attached.get(path), control.get(path)
            assert actual.status_code == expected.status_code == 200
            assert actual.json() == expected.json()
            assert expected.json()["items"]


def test_inherited_frames_are_aligned_and_causal(tmp_path):
    from datetime import datetime
    from xauusd.realtime.market_data.__main__ import fixture
    from xauusd.realtime.market_data.journal import snapshot

    path = tmp_path / "sampled.db"
    fixture(path)
    observed = datetime(2026, 4, 1, tzinfo=timezone.utc)
    minute_bars = snapshot(path, 1, 200, observed)["candles"]
    for frame in (1, 5, 15):
        bars = snapshot(path, frame, 5, observed)["candles"]
        assert bars
        for bar in bars:
            opened = datetime.fromisoformat(bar["opens_at"])
            closed = datetime.fromisoformat(bar["closes_at"])
            available = datetime.fromisoformat(bar["available_at"])
            assert utc_ms(opened) % (frame * 60_000) == 0
            assert closed - opened == timedelta(minutes=frame)
            assert available >= closed
            members = [m for m in minute_bars if bar["opens_at"] <= m["opens_at"] < bar["closes_at"]]
            assert len(members) == frame
            assert [datetime.fromisoformat(m["opens_at"]) for m in members] == [
                opened + timedelta(minutes=offset) for offset in range(frame)
            ]
            for side in ("bid", "ask"):
                assert bar[side] == {
                    "open": members[0][side]["open"],
                    "high": max(m[side]["high"] for m in members),
                    "low": min(m[side]["low"] for m in members),
                    "close": members[-1][side]["close"],
                }
        cutoff = datetime.fromisoformat(bars[-1]["available_at"]) - timedelta(microseconds=1)
        assert bars[-1] not in snapshot(path, frame, 200, cutoff)["candles"]
