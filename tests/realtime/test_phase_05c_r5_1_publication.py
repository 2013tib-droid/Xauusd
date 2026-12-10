"""Synthetic deadline injections against the original foreground entry point."""

from contextlib import closing
from inspect import signature
import json
import sqlite3
from threading import Event, Thread
from time import perf_counter, sleep

from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from qa.phase_05c_r5.test_independent import bounds, last_fault, query, virtual
from test_phase_05c_r3_iqa_delta import BINDING, START, Sim
from xauusd.realtime.market_data.api import PATH, add_market_data_route
from xauusd.realtime.market_data.batch import Page
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks
from xauusd.realtime.market_data.utc_reference import UTCObservation


def payload_state(path):
    return {
        table: query(path, f"SELECT * FROM {table}{where} ORDER BY 1, 2")
        for table, where in (
            ("inputs", " WHERE kind='BATCH'"), ("ticks", ""), ("candles", ""),
            ("quality", ""), ("corrections", ""), ("coverage_reads", " WHERE result != 'INCOMPLETE'"),
        )
    }


@pytest.mark.parametrize("point", ["begin", "lock", "staged", "precommit", "equal", "timely"])
def test_foreground_transaction_deadline(tmp_path, monkeypatch, point):
    path = tmp_path / "capture.db"
    sim, _, run = virtual(path, seed=63, polls=2)
    begin_called, lock_held = Event(), Event()
    connections = sqlite3.connect
    original_append = TickJournal.append
    original_apply = TickJournal._apply
    before = None
    before_payload = None
    count = 0
    waiter = None
    lock_errors = []
    begin_seconds = []

    def lock_database():
        try:
            with closing(connections(path)) as db:
                db.execute("BEGIN IMMEDIATE")
                lock_held.set()
                assert begin_called.wait(2)
                sleep(.025)
                sim.elapse(1.2)
                db.rollback()
        except Exception as error:
            lock_errors.append(error)

    class Connection(sqlite3.Connection):
        def execute(self, sql, *args):
            if count == 2 and sql == "BEGIN IMMEDIATE" and before is not None and not begin_called.is_set():
                if point in ("begin", "equal", "timely"):
                    sim.elapse({"begin": 1.2, "equal": 1, "timely": .999}[point])
                # W-NAT-10: perf_counter, bukan monotonic. Di Python 3.12 Windows
                # monotonic() beresolusi ~15,6 ms sehingga 25 ms nyata bisa terbaca 16 ms.
                start = perf_counter()
                begin_called.set()
                result = super().execute(sql, *args)
                begin_seconds.append(perf_counter() - start)
                return result
            if count == 2 and sql.startswith("INSERT INTO capture_publication_pending") and point == "precommit":
                result = super().execute(sql, *args)
                sim.elapse(1.2)
                return result
            return super().execute(sql, *args)

    def append(journal, kind, *args, **kwargs):
        nonlocal count, before, before_payload, waiter
        if kind == "BATCH":
            count += 1
        if kind == "BATCH" and count == 2:
            before = bounds(path)
            before_payload = payload_state(path)
            if point == "lock":
                waiter = Thread(target=lock_database)
                waiter.start()
                assert lock_held.wait(2)
            # R5 lacks the marker INSERT. Its last derived UPDATE provides
            # the corresponding pre-COMMIT injection via the staging wrapper.
        return original_append(journal, kind, *args, **kwargs)

    def stage(journal, *args):
        original_apply(journal, *args)
        if count == 2 and (point == "staged" or (point == "precommit" and not journal.db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='capture_publication_pending'"
        ).fetchone())):
            sim.elapse(1.2)

    monkeypatch.setattr(sqlite3, "connect", lambda *a, **kw: connections(*a, factory=Connection, **kw))
    monkeypatch.setattr(TickJournal, "append", append)
    monkeypatch.setattr(TickJournal, "_apply", stage)
    try:
        result = run()
    finally:
        if waiter:
            begin_called.set()
            waiter.join(2)
            assert not waiter.is_alive() and not lock_errors
    assert count == 2 and begin_called.is_set()
    if point == "lock":
        assert begin_seconds[0] >= .020
    # Unpatch the injection before replaying historical inputs.
    monkeypatch.undo()
    if point == "timely":
        assert result is None
        assert bounds(path) == (before[0] + 1000, before[1] + 60_000)
        assert query(path, "SELECT qualified, execution_allowed FROM batch_health") == [(0, 0)]
    else:
        assert result is False
        assert bounds(path) == before
        assert payload_state(path) == before_payload
        assert last_fault(path) == [("CAPTURE_STALE",)]
    output = tmp_path / "replay.db"
    replay_ticks(path, output)
    assert bounds(output) == bounds(path)
    assert payload_state(output) == payload_state(path)


def test_in_flight_commit_overrun_is_ineligible(tmp_path, monkeypatch):
    path = tmp_path / "capture.db"
    sim, _, run = virtual(path, seed=63, polls=2)
    append = TickJournal.append
    count = 0
    fired = []
    before_fault = []
    before = bounds(path)

    def traced_append(journal, kind, *args, **kwargs):
        nonlocal count
        if kind != "BATCH":
            if kind == "FAULT":
                before_fault.extend(query(path, "SELECT * FROM batch_health"))
            return append(journal, kind, *args, **kwargs)
        count += 1

        def trace(sql):
            if count == 2 and sql == "COMMIT" and not fired:
                fired.append(sql)
                sim.elapse(1.2)

        journal.db.set_trace_callback(trace)
        try:
            return append(journal, kind, *args, **kwargs)
        finally:
            journal.db.set_trace_callback(None)

    monkeypatch.setattr(TickJournal, "append", traced_append)
    assert run() is False
    assert fired == ["COMMIT"]
    assert before_fault == []
    assert bounds(path) == (before[0] + 2000, before[1] + 60_000)
    assert last_fault(path) == [("CAPTURE_COMMIT_OVERRUN",)]
    for view in ("batch_health", "tick_timing", "candle_quality", "unverified_coverage_ranges"):
        assert query(path, f"SELECT * FROM {view}") == []
    output = tmp_path / "replay.db"
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(path, output)
    assert not output.exists()
    app = FastAPI()
    add_market_data_route(app, path)
    with TestClient(app) as client:
        assert client.get(PATH).status_code == 503
    with closing(TickJournal(path, BINDING, START)) as reopened:
        assert query(path, "SELECT * FROM batch_health") == []
        with pytest.raises(sqlite3.IntegrityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
            reopened.append("CLOCK_ATTESTED", reopened.checkpoint()[3], {"source": "test"})


def test_deadline_keeps_attested_writer_fencing(tmp_path):
    sim = Sim(START)
    path = tmp_path / "owners.db"
    with closing(TickJournal(path, BINDING, START, require_attestation=True)) as old, closing(
        TickJournal(path, BINDING, START)
    ) as current:
        for writer, challenge in ((old, "a" * 32), (current, "b" * 32)):
            writer.attest(UTCObservation(START, sim.timer(), sim.timer(), challenge), START, sim.timer())
        checkpoint = current.checkpoint()
        pages = (Page(START, START + 1000, START + 2000, 0, ()),)
        timing = {}
        if "deadline_ns" in signature(TickJournal.ingest).parameters:
            timing = {"deadline_ns": sim.timer() + 1, "timer_ns": sim.timer}
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            old.ingest(pages, START + 2000, checkpoint, **timing)
        assert current.checkpoint() == checkpoint
        current.ingest(pages, START + 2000, checkpoint, **timing)
        assert bounds(path)[0] == START + 1000
        assert query(path, "SELECT qualified, execution_allowed FROM batch_health") == [(0, 0)]
    replay_ticks(path, tmp_path / "replay.db")


# ---------------------------------------------------------------------------
# R51-IQA-01/02/03: diintegrasikan dari codex/coordinated-collector
# (`9023a40`, `82f5177`) di atas R5.2. Tiga tes pertama dipindahkan dari cabang
# itu; tes terakhir menambah kontrol bahwa ACK yang berhasil tidak meninggalkan
# jejak gerbang skema.
# ---------------------------------------------------------------------------

def test_ack_lock_failure_stops_and_records_fault_when_lock_releases(tmp_path, monkeypatch):
    path = tmp_path / "capture.db"
    _, _, run = virtual(path, seed=63, polls=2)
    append = TickJournal.append
    connect = sqlite3.connect
    locked = []

    def contend(journal, kind, *args, **kwargs):
        if kind != "BATCH":
            return append(journal, kind, *args, **kwargs)
        timer = kwargs["timer_ns"]
        calls = 0

        def lock_at_ack():
            nonlocal calls
            calls += 1
            if calls == 4:  # sesudah COMMIT payload, sebelum transaksi ACK
                holder = connect(path, timeout=0, isolation_level=None)
                holder.execute("BEGIN IMMEDIATE")
                locked.append(holder)
            return timer()

        try:
            return append(journal, kind, *args, **dict(kwargs, timer_ns=lock_at_ack))
        finally:
            for holder in locked:
                holder.close()

    monkeypatch.setattr(TickJournal, "append", contend)
    assert run() is False
    assert len(locked) == 1
    assert last_fault(path) == [("CAPTURE_ACK_FAILED",)]
    assert query(path, "SELECT * FROM batch_health") == []
    assert len(query(path, "SELECT * FROM capture_publication_pending")) == 1
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(path, tmp_path / "refused.db")


@pytest.mark.parametrize("late", ["before_commit", "inside_commit"])
def test_recovery_publication_obeys_capture_deadline(tmp_path, monkeypatch, late):
    from test_phase_05c_r3_iqa_delta import _due_backlog
    from xauusd.realtime.market_data.tick_journal import CaptureDeadlineExpired

    path = tmp_path / "capture.db"
    sim = _due_backlog(path)
    now = sim.wall_ms
    output = tmp_path / "replay.db"
    with closing(TickJournal(path, BINDING, START)) as journal:
        before = journal.checkpoint()
        interval = journal.next_recovery(now)
        low, high, _ = interval
        pages = (Page(low, high, now, 0, ()),)
        deadline = sim.timer() + 1

        def trace(sql):
            if sql == "COMMIT" and late == "inside_commit":
                sim.mono_ns = deadline
            elif sql.startswith("INSERT INTO capture_publication_pending") and late == "before_commit":
                sim.mono_ns = deadline

        journal.db.set_trace_callback(trace)
        with pytest.raises(CaptureDeadlineExpired) as caught:
            journal.recover(interval, pages, now, before, deadline_ns=deadline, timer_ns=sim.timer)
        assert journal.checkpoint()[:2] == before[:2]
        if late == "before_commit":
            assert not caught.value.committed
            assert journal.checkpoint() == before
            assert journal.next_recovery(now) == interval
        else:
            assert caught.value.committed
            assert query(path, "SELECT * FROM batch_health") == []
            # R51-IQA-02: R5 meneruskan settings apa adanya ke konstruktornya.
            # Signature tanpa versi itu menolak sebelum membaca input apa pun.
            config = json.loads(query(path, "SELECT value FROM settings")[0][0])
            with pytest.raises(TypeError, match="publication_unconfirmed"):
                TickJournal(output, **config)
    if late == "inside_commit":
        with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
            replay_ticks(path, output)
        assert not output.exists()
    else:
        replay_ticks(path, output)
        assert bounds(output) == before[:2]


def test_reopen_upgrades_an_existing_quarantine_without_publishing(tmp_path):
    path = tmp_path / "capture.db"
    with closing(TickJournal(path, BINDING, START)) as journal, journal.db:
        # Karantina R5.1/R5.2 punya marker dan bentuk settings asli.
        journal.db.execute("INSERT INTO capture_publication_pending VALUES (1)")
        assert "publication_unconfirmed" not in json.loads(journal.config)
    with closing(TickJournal(path, BINDING, START)):
        stored = query(path, "SELECT value FROM settings")[0][0]
        assert json.loads(stored)["publication_unconfirmed"] is True
        assert query(path, "SELECT * FROM capture_publication_pending") == [(1,)]
        assert query(path, "SELECT * FROM batch_health") == []
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(path, tmp_path / "refused.db")


def test_timely_ack_restores_plain_settings(tmp_path):
    sim = Sim(START)
    path = tmp_path / "capture.db"
    with closing(TickJournal(path, BINDING, START)) as journal:
        pages = (Page(START, START + 1000, START + 2000, 0, ()),)
        journal.ingest(pages, START + 2000, journal.checkpoint(), deadline_ns=sim.timer() + 10**9,
                       timer_ns=sim.timer)
        assert query(path, "SELECT value FROM settings") == [(journal.config,)]
    assert query(path, "SELECT * FROM capture_publication_pending") == []
    # Journal yang tidak dikarantina tetap terbuka dengan konstruktor tanpa kunci baru.
    config = json.loads(query(path, "SELECT value FROM settings")[0][0])
    assert "publication_unconfirmed" not in config
    replay_ticks(path, tmp_path / "replay.db")
