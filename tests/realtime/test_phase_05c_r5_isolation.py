"""R4 Delta QA regression probes with synthetic SDKs and disposable journals."""

from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone
import logging
import os
import sqlite3
from threading import Event, Timer
from time import monotonic_ns, sleep

import pytest

from test_phase_05c_r3_iqa_delta import (
    BINDING, START, Instrument, Sim, SimStop, SupervisedSimFeed, _recovery_backlog,
    attestation, seeded, state,
)
from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data import tick_capture
from xauusd.realtime.market_data.batch import ClockAnomaly, Page, ReadClock, utc_ms
from xauusd.realtime.market_data.sdk_worker import SDKWorker, SupervisedBatchAdapter
from xauusd.realtime.market_data.storage_limits import MIB, StorageLimits
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks
from xauusd.realtime.market_data.utc_reference import UTCObservation


class IsolationSDK:
    def __init__(self, *args):
        self.account = (42, "iqa")
        self.instrument = Instrument()

    def connect(self):
        pass

    def pages(self, low, high, *, max_calls, timer_ns):
        scenario = os.environ.get("R5_TEST_SCENARIO")
        recovery = max_calls == 4
        if (recovery and scenario == "recovery_block") or (not recovery and scenario == "capture_block"):
            sleep(60)
        if not recovery and scenario == "sdk_clock":
            raise ClockAnomaly("CLOCK_REGRESSION")
        now = utc_ms(datetime.now(timezone.utc))
        if not recovery and scenario == "future":
            now += 4000
        if not recovery and scenario == "backward_receipts":
            middle = low + 1000
            return Page(low, middle, now + 1, 0, ()), Page(middle, high, now, 0, ())
        return (Page(low, high, now, 0, ()),)

    def close(self):
        pass


def run_collector(path, *, seconds=6, pilot=False):
    stop = Event()
    timer = Timer(seconds, stop.set)
    adapter = SupervisedBatchAdapter("XAUUSD", "DEMO LIVE", 1, stop, factory=IsolationSDK)
    initial = utc_ms(adapter.clock())
    kwargs = {"clock_attestation": (initial, monotonic_ns(), {"source": "independent fixture"})}
    if pilot:
        kwargs = {
            "reference_provider": lambda timer: UTCObservation(utc_ms(adapter.clock()), timer(), timer(), "a" * 32),
            "storage_limits": StorageLimits(0, 512 * MIB),
        }
    timer.start()
    try:
        result = tick_capture._collect(adapter, path, stop, **kwargs)
    finally:
        timer.cancel()
        timer.join()
    return result, adapter.worker


def test_blocked_recovery_does_not_put_capture_in_worker_cooldown(tmp_path, monkeypatch, caplog):
    path = tmp_path / "blocked.db"
    _recovery_backlog(path)
    monkeypatch.setenv("R5_TEST_SCENARIO", "recovery_block")
    result, worker = run_collector(path)
    assert result is False
    assert "RECOVERY_SESSION_LOST" in caplog.text
    assert worker.restarts == 0 and worker.timeouts == 1 and worker.process is None
    replay_ticks(path, tmp_path / "replayed.db")


def test_quarter_second_configuration_is_rejected_before_connection(tmp_path):
    path = tmp_path / "short.db"
    _, accepted = seeded(path, seconds=120)
    sim = Sim(accepted)
    feed = SupervisedSimFeed(sim)
    feed.poll_seconds = .25
    with pytest.raises(ValueError, match="POLL_RECOVERY_HEADROOM"):
        tick_capture.collect_synthetic(feed, path, SimStop(sim, 5000), timer_ns=sim.timer,
                                       clock_attestation=attestation(sim))
    assert feed.connects == 0


def test_open_legacy_handle_cannot_publish_after_policy_activation(tmp_path):
    path = tmp_path / "handoff.db"
    with closing(TickJournal(path, BINDING, START)) as old, closing(
        TickJournal(path, BINDING, START, require_attestation=True)
    ):
        before = old.checkpoint()
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            old.ingest((Page(START, START + 1000, START + 2000, 0, ()),), START + 2000, before)
        assert old.checkpoint() == before


def test_worker_exposes_latency_segments(caplog):
    with caplog.at_level(logging.DEBUG, logger=SDKWorker.__module__):
        worker = SDKWorker(Event(), IsolationSDK)
        try:
            worker.request("connect", timeout=5)
            worker.request("pages", START, START + 1000, 4, timeout=.15)
        finally:
            worker.close()
    messages = [record.getMessage() for record in caplog.records if record.msg.startswith("sdk_latency")]
    pages = next(message for message in messages if "operation=pages" in message)
    values = {key: int(value) for key, value in (field.split("=") for field in pages.split()[3:])}
    assert sum(value for key, value in values.items() if key != "total_ns") == values["total_ns"]


@pytest.mark.parametrize("fault", ["future", "backward_receipts", "sdk_clock"])
def test_bad_payload_does_not_latch_supervisor_clock(tmp_path, monkeypatch, fault):
    path = tmp_path / "malformed.db"
    _recovery_backlog(path)
    before = state(path)
    monkeypatch.setenv("R5_TEST_SCENARIO", fault)
    result, worker = run_collector(path, pilot=True)
    assert result is False
    after = state(path)
    assert after["trust"] == "TRUSTED"
    assert (after["cursor"], after["candles"]) == (before["cursor"], before["candles"])
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT json_extract(payload, '$.reason') FROM inputs "
                          "WHERE kind='FAULT' ORDER BY id DESC LIMIT 1").fetchone() == ("SDK_INVALID_PAYLOAD",)
    assert worker.failure_counts["SDK_INVALID_PAYLOAD"] == 1


def test_blocked_foreground_preserves_capture_and_seal(tmp_path, monkeypatch):
    path = tmp_path / "foreground.db"
    _recovery_backlog(path)
    monkeypatch.setenv("R5_TEST_SCENARIO", "capture_block")
    with closing(TickJournal(path, BINDING, origin_for(path))) as journal:
        before = journal.checkpoint()
    result, worker = run_collector(path, seconds=12.5)
    assert result is False and worker.timeouts == 1
    with closing(TickJournal(path, BINDING, origin_for(path))) as journal:
        assert journal.checkpoint()[:2] == before[:2]
        fault, = journal.db.execute("SELECT payload FROM inputs WHERE kind='FAULT' ORDER BY id DESC LIMIT 1").fetchone()
        assert "SDK_TIMEOUT" in fault


def origin_for(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT json_extract(value, '$.origin_ms') FROM settings").fetchone()[0]


def test_attested_handoff_rollback_restart_and_replay(tmp_path):
    path = tmp_path / "owner.db"
    stamp = Sim(START)
    observation = UTCObservation(START, stamp.timer(), stamp.timer(), "a" * 32)
    newer = replace(observation, challenge="b" * 32)
    pages = (Page(START, START + 1000, START + 2000, 0, ()),)
    with closing(TickJournal(path, BINDING, START, require_attestation=True)) as old, closing(
        TickJournal(path, BINDING, START)
    ) as new:
        old.attest(observation, START, stamp.timer())
        new.db.execute("""
            CREATE TRIGGER reject_epoch BEFORE INSERT ON pilot_writer_epoch WHEN new.epoch=2
            BEGIN SELECT RAISE(ABORT, 'injected handoff rollback'); END
        """)
        before = old.checkpoint()
        with pytest.raises(sqlite3.IntegrityError, match="injected handoff rollback"):
            new.attest(newer, START, stamp.timer())
        assert old.checkpoint() == before
        old.ingest(pages, START + 2000, before)
        new.db.execute("DROP TRIGGER reject_epoch")
        new.attest(replace(newer, reference_ms=START + 2000), START + 2000, stamp.timer())
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            old.ingest(pages, START + 2000, old.checkpoint())
        with pytest.raises(RuntimeError, match="Stale batch collector"):
            old.append("FAULT", START + 2000, {"reason": "obsolete"})
    with closing(TickJournal(path, BINDING, START)) as reopened:
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            reopened.ingest(pages, START + 2000, reopened.checkpoint())
        with pytest.raises(ClockAnomaly, match="CLOCK_ATTESTATION_REPLAY"):
            reopened.attest(replace(newer, reference_ms=START + 2000), START + 2000, stamp.timer())
    replay_ticks(path, tmp_path / "replay.db")


def test_policy_transition_serializes_with_writer_transaction(tmp_path):
    from threading import Thread

    path = tmp_path / "race.db"
    entered = Event()
    release = Event()
    changed = Event()
    outcome = []

    def enable_policy():
        entered.set()
        with closing(TickJournal(path, BINDING, START, require_attestation=True)):
            changed.set()

    with closing(TickJournal(path, BINDING, START)) as old:
        def hold_transaction():
            release.set()
            assert entered.wait(2)

        old.db.create_function("hold_transaction", 0, hold_transaction)
        old.db.execute("CREATE TRIGGER hold_insert BEFORE INSERT ON inputs BEGIN SELECT hold_transaction(); END")

        def transition():
            assert release.wait(2)
            try:
                enable_policy()
            except Exception as error:
                outcome.append(error)

        competing = Thread(target=transition)
        competing.start()
        pages = (Page(START, START + 1000, START + 2000, 0, ()),)
        try:
            old.ingest(pages, START + 2000, old.checkpoint())
        finally:
            competing.join(5)
        assert not outcome and changed.is_set()
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            old.ingest((Page(START + 1000, START + 2000, START + 3000, 0, ()),),
                       START + 3000, old.checkpoint())


def test_overload_stops_with_durable_backlog_limit(tmp_path, monkeypatch, caplog):
    from xauusd.realtime.market_data import tick_journal

    path = tmp_path / "overloaded.db"
    monkeypatch.setattr(tick_journal, "MAX_ACTIVE_RECOVERY", 140)
    monkeypatch.setattr(tick_capture, "DEFERRED_STOP", 12)
    _, accepted = seeded(path, seconds=120)
    sim = Sim(accepted)
    feed = SupervisedSimFeed(sim)
    stop = SimStop(sim, 5000)
    feed.worker = SDKWorker(stop, IsolationSDK)
    append = TickJournal.append

    def delayed(journal, kind, *args, **kwargs):
        result = append(journal, kind, *args, **kwargs)
        if kind == "RECOVERY":
            sim.elapse(.350)
        return result

    def on_read(low, high, recovery):
        if recovery:
            sim.elapse(.130)

    feed.on_read = on_read
    monkeypatch.setattr(TickJournal, "append", delayed)
    assert tick_capture.collect_synthetic(feed, path, stop, timer_ns=sim.timer,
                                          clock_attestation=attestation(sim)) is False
    assert "RECOVERY_BACKLOG_LIMIT" in caplog.text
    with closing(TickJournal(path, BINDING, START)) as journal:
        metrics = journal.recovery_metrics(sim.wall_ms)
        assert metrics["active"] == 140 and metrics["deferred"] == 12
        assert journal.db.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_old_sqlite_protocol_cannot_publish_after_handoff(tmp_path):
    path = tmp_path / "protocol.db"
    seeded(path)
    with closing(sqlite3.connect(path)) as old:
        with closing(TickJournal(path, BINDING, START, require_attestation=True)):
            before = old.execute("SELECT count(*) FROM inputs").fetchone()
            with pytest.raises(sqlite3.OperationalError, match="no such function"):
                old.execute("INSERT INTO inputs(kind, at_ms, payload) VALUES ('BATCH', ?, '[]')", (START,))
            assert old.execute("SELECT count(*) FROM inputs").fetchone() == before


def test_ipc_delivery_deadline_reports_child_completion(monkeypatch, caplog):
    worker = SDKWorker(Event(), IsolationSDK)
    receive = worker._receive

    def delayed(pipe, result):
        sleep(.19)
        receive(pipe, result)

    with caplog.at_level(logging.DEBUG, logger=SDKWorker.__module__):
        try:
            worker.request("connect", timeout=5)
            monkeypatch.setattr(worker, "_receive", delayed)
            with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
                worker.request("pages", START, START + 1000, 4, timeout=.15)
        finally:
            worker.close()
    deadline = next(record.getMessage() for record in caplog.records if record.msg.startswith("sdk_deadline"))
    assert "worker_finished_ns=None" not in deadline
    assert worker.process is None


def test_supervisor_staleness_stops_a_late_success(tmp_path, caplog):
    path = tmp_path / "stale.db"
    cursor, accepted = seeded(path, seconds=120)
    sim = Sim(accepted + 1000)
    feed = SupervisedSimFeed(sim)
    stop = SimStop(sim, 10)
    feed.worker = SDKWorker(stop, IsolationSDK)
    feed.on_read = lambda *args: sim.elapse(3.1)
    assert tick_capture.collect_synthetic(feed, path, stop, timer_ns=sim.timer,
                                          clock_attestation=attestation(sim)) is False
    assert "CAPTURE_STALE" in caplog.text
    assert state(path)["cursor"] == cursor
