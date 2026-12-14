"""Independent R5 probes. Inputs are synthetic and journals are disposable."""
from contextlib import closing
from datetime import datetime, timezone
from queue import Queue
import sqlite3
from threading import Event, Thread
from time import monotonic, monotonic_ns, sleep

import pytest

from test_phase_05c_r3_iqa_delta import BINDING, START, Instrument, Sim, SimStop, SupervisedSimFeed, attestation, seeded
from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data import tick_capture as capture
from xauusd.realtime.market_data.batch import Page, utc_ms
from xauusd.realtime.market_data.sdk_worker import SDKWorker, SupervisedBatchAdapter
from xauusd.realtime.market_data.storage_limits import MIB, StorageLimits
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks
from xauusd.realtime.market_data.utc_reference import UTCObservation


def query(path, sql):
    with closing(sqlite3.connect(path)) as connection:
        return connection.execute(sql).fetchall()


def bounds(path):
    return query(path, "SELECT cursor_ms, sealed_ms FROM state")[0]


def last_fault(path):
    return query(path, "SELECT json_extract(payload,'$.reason') FROM inputs WHERE kind='FAULT' ORDER BY id DESC LIMIT 1")


def virtual(path, *, age=1, seed=120, polls=20):
    seeded(path, seconds=seed)
    sim = Sim(START + (seed + 2 + age) * 1000)
    stop = SimStop(sim, polls)
    feed = SupervisedSimFeed(sim)
    feed.worker = SDKWorker(stop, object)

    def run(**kwargs):
        return capture.collect_synthetic(feed, path, stop, timer_ns=sim.timer,
                                         clock_attestation=attestation(sim), **kwargs)
    return sim, feed, run


@pytest.mark.parametrize("delay,expected", [(0.999, False), (1.001, True)])
def test_watchdog_after_first_capture(tmp_path, delay, expected):
    path = tmp_path / "capture.db"
    sim, feed, run = virtual(path, polls=2)
    calls = []

    def read(low, high, recovery):
        if high-low > 1000:
            calls.append(high)
            if len(calls) == 2:
                sim.elapse(delay)

    feed.on_read = read
    result = run()
    assert (result is False) == expected
    assert len(calls) == 2
    assert (bounds(path)[0] == calls[0]) == expected
    if expected:
        assert last_fault(path) == [("CAPTURE_STALE",)]


@pytest.mark.parametrize("point", ["before_transaction", "during_transaction"])
def test_publication_after_watchdog_expires(tmp_path, monkeypatch, point):
    """Characterize visibility of a late commit with otherwise valid input."""
    path = tmp_path / "capture.db"
    sim, _, run = virtual(path, seed=63)
    original = TickJournal.ingest
    writes = []

    def advance():
        writes.append(sim.timer())
        if len(writes) == 2:
            sim.elapse(1.2)

    if point == "before_transaction":
        def ingest(journal, *args, **kwargs):
            advance()
            return original(journal, *args, **kwargs)
        monkeypatch.setattr(TickJournal, "ingest", ingest)
    else:
        original_append = TickJournal.append

        def append(journal, kind, *args, **kwargs):
            if kind == "BATCH":
                journal.db.create_function("stall", 0, advance)
                journal.db.execute("CREATE TEMP TRIGGER IF NOT EXISTS stall_batch BEFORE INSERT ON inputs "
                                   "WHEN new.kind='BATCH' BEGIN SELECT stall(); END")
            return original_append(journal, kind, *args, **kwargs)
        monkeypatch.setattr(TickJournal, "append", append)
    before = bounds(path)
    assert run() is False
    print(point, before, bounds(path), last_fault(path), "batch_starts_ns", writes)
    assert len(writes) == 2
    assert bounds(path) == (before[0] + 2000, before[1] + 60_000)
    assert last_fault(path) == [("CAPTURE_COMMIT_OVERRUN",)]
    replay_ticks(path, tmp_path / "replay.db")


def test_real_sqlite_write_lock_is_bounded(tmp_path):
    path = tmp_path / "locked.db"
    sim, feed, run = virtual(path)
    before = bounds(path)
    elapsed = []
    with closing(sqlite3.connect(path)) as locker:
        def read(*args):
            locker.execute("BEGIN IMMEDIATE")
            elapsed.append(monotonic())
        feed.on_read = read
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            run()
        duration = monotonic() - elapsed[0]
        print("write_lock_elapsed_s", duration)
        assert .08 <= duration < .5
        assert bounds(path) == before


@pytest.mark.parametrize("mode,reason", [
    ("cursor", "CAPTURE_CURSOR_LAG_LIMIT"),
    ("age", "RECOVERY_BACKLOG_LIMIT"),
    ("overdue", "RECOVERY_BACKLOG_LIMIT"),
    ("disk", None),
])
def test_operational_stops_at_default_thresholds(tmp_path, mode, reason):
    path = tmp_path / "limits.db"
    sim, feed, run = virtual(path, age=301 if mode == "cursor" else 1)
    options = {}
    if mode in ("age", "overdue"):
        with sqlite3.connect(path) as db:
            if mode == "age":
                db.execute("UPDATE coverage_intervals SET start_ms=start_ms-1800000, "
                           "end_ms=end_ms-1800000, next_attempt_ms=? WHERE end_ms=?",
                           (sim.wall_ms + 100_000, START + 1000))
            else:
                db.execute("UPDATE coverage_intervals SET next_attempt_ms=? WHERE end_ms=?",
                           (sim.wall_ms - 1_200_000, START + 1000))
    if mode == "disk":
        options["storage_limits"] = StorageLimits(0, 128 * MIB + 1)
    assert run(**options) is False
    assert last_fault(path) == ([(reason,)] if reason else [])
    if mode in ("cursor", "disk"):
        assert not feed.reads
    if mode == "disk":
        assert feed.connects == 0


def test_nominal_steady_state_separate_from_burst(tmp_path, monkeypatch):
    path = tmp_path / "nominal.db"
    sim, feed, run = virtual(path, polls=1200)
    append = TickJournal.append
    counts = []

    def delayed(journal, kind, *args, **kwargs):
        result = append(journal, kind, *args, **kwargs)
        if kind == "RECOVERY":
            sim.elapse(.030)
        return result

    def read(low, high, recovery):
        if high-low <= 1000:
            sim.elapse(.130)
        elif sim.waits in (599, 1199):
            counts.append(query(path, "SELECT attempts, count(*) FROM coverage_intervals "
                                      "GROUP BY attempts ORDER BY attempts"))

    feed.on_read = read
    monkeypatch.setattr(TickJournal, "append", delayed)
    assert run() is None
    assert sim.waits == 1200 and len(counts) == 2
    print("steady_state_attempt_histograms", counts)
    first, last = (dict(row) for row in counts)
    assert last[3] - first[3] == 600
    assert all(last[n] == first[n] for n in [0, 1, 2])


class ReceiptSDK:
    account = (42, "iqa")
    instrument = Instrument()

    def __init__(self, fault):
        self.fault = fault

    def connect(self):
        pass

    def close(self):
        pass

    def pages(self, low, high, *, max_calls, timer_ns):
        now = utc_ms(datetime.now(timezone.utc))
        if self.fault == "late":
            sleep(.9)
        elif self.fault == "blocked":
            sleep(60)
        elif self.fault == "future":
            now += 10_000
        elif self.fault == "backward":
            sleep(.020)
            received = utc_ms(datetime.now(timezone.utc))
            return (Page(low, low+1000, received, 0, ()), Page(low+1000, high, received-1, 0, ()))
        elif self.fault == "malformed":
            return (Page(low, high, now, True, ()),)
        return (Page(low, high, now, 0, ()),)


@pytest.mark.parametrize("fault", ["late", "blocked", "future", "backward", "malformed", "supervisor"])
def test_spawned_receipt_failures_and_clock_latch(tmp_path, fault):
    path = tmp_path / "spawned.db"
    start = (utc_ms(datetime.now(timezone.utc)) // 60000 - 3) * 60000
    seeded(path, origin=start, seconds=40)
    before = bounds(path)
    stop = Event()
    adapter = SupervisedBatchAdapter("XAUUSD", "DEMO LIVE", 1, stop, factory=ReceiptSDK)
    adapter.worker.args = (fault,)
    if fault == "supervisor":
        wall = adapter.clock
        failed = Event()
        request = adapter.worker.request

        def invalidate(operation, *args, **kwargs):
            result = request(operation, *args, **kwargs)
            if operation == "pages":
                failed.set()
            return result

        adapter.worker.request = invalidate
        adapter.clock = lambda: None if failed.is_set() else wall()

    def reference(timer):
        now = utc_ms(datetime.now(timezone.utc))
        stamp = timer()
        return UTCObservation(now, stamp, stamp, "a" * 32)

    assert capture.collect_synthetic(adapter, path, stop, reference_provider=reference,
                                     storage_limits=StorageLimits(0, 512*MIB)) is False
    assert bounds(path) == before
    trust = query(path, "SELECT status FROM clock_trust")
    reason = ("CLOCK_INVALID_WALL" if fault == "supervisor" else
              "SDK_TIMEOUT" if fault in ("late", "blocked") else "SDK_INVALID_PAYLOAD")
    assert last_fault(path) == [(reason,)]
    assert trust == [("UNTRUSTED" if fault == "supervisor" else "TRUSTED",)]
    assert query(path, "SELECT result FROM coverage_reads ORDER BY rowid DESC LIMIT 1") == [("INCOMPLETE",)]
    replay_ticks(path, tmp_path / "replayed.db")


def test_latency_and_late_delivery(caplog, monkeypatch):
    worker = SDKWorker(Event(), ReceiptSDK, "valid")
    caplog.set_level("DEBUG", logger=SDKWorker.__module__)
    with closing(worker):
        worker.request("connect", timeout=5)
        worker.request("pages", START, START+1000, 4, timeout=.15)
        event = next(r.message for r in caplog.records if r.message.startswith("sdk_latency operation=pages"))
        fields = {k: int(v) for k, v in (item.split("=") for item in event.split()[3:])}
        total = fields.pop("total_ns")
        assert total == sum(fields.values()) and 0 < total < 150_000_000

        receive = worker._receive
        def withheld(pipe, result):
            late = Queue()
            receive(pipe, late)
            sleep(.220)
            result.put(late.get_nowait())

        monkeypatch.setattr(worker, "_receive", withheld)
        with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
            worker.request("pages", START, START+1000, 4, timeout=.15)
    event = next(r.message for r in caplog.records if r.message.startswith("sdk_deadline"))
    fields = {k: int(v) for k, v in (item.split("=") for item in event.split()[3:])}
    assert fields["worker_finished_ns"] < fields["deadline_ns"] <= fields["elapsed_ns"]
    assert worker.process is None


def test_concurrent_ownership_fences_stale_handle(tmp_path):
    path = tmp_path / "owners.db"
    with closing(TickJournal(path, BINDING, START, require_attestation=True)) as first:
        first.attest(UTCObservation(START, 100, 100, "a"*32), START, 100)
        completed = Queue()
        def take_over():
            try:
                with closing(TickJournal(path, BINDING, START)) as second:
                    second.attest(UTCObservation(START, 200, 200, "b"*32), START, 200)
                    second.ingest((Page(START, START+1000, START+2000, 0, ()),),
                                  START+2000, second.checkpoint())
                completed.put(None)
            except Exception as error:
                completed.put(error)
        thread = Thread(target=take_over)
        thread.start()
        assert completed.get(timeout=3) is None
        thread.join()
        checkpoint = first.checkpoint()
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            first.ingest((Page(START+1000, START+2000, START+3000, 0, ()),),
                         START+3000, checkpoint)
        assert first.checkpoint() == checkpoint
    replay_ticks(path, tmp_path / "owners-replay.db")


def test_open_r4_connection_fails_after_r5_migration(tmp_path):
    """Keep an actual pinned R4 Python handle alive across R5 policy activation."""
    import os
    from pathlib import Path
    import subprocess
    import sys

    baseline = Path(os.environ["IQA_R4_CHECKOUT"]).resolve()
    path = tmp_path / "mixed-protocol.db"
    seeded(path, seconds=1)
    code = """
from contextlib import closing
import sys
from xauusd.realtime.market_data.batch import Page
from xauusd.realtime.market_data.tick_journal import TickJournal
path = sys.argv[1]
origin = 1800000000000
binding = ["DEMO LIVE", 42, "iqa", {"symbol": "XAUUSD", "tick_size": .01}]
with closing(TickJournal(path, binding, origin)) as journal:
    print("ready", flush=True)
    input()
    try:
        journal.ingest((Page(origin+1000, origin+2000, origin+4000, 0, ()),),
                       origin+4000, journal.checkpoint())
    except Exception as error:
        print(type(error).__name__, str(error), flush=True)
"""
    env = dict(os.environ, PYTHONPATH=str(baseline))
    with subprocess.Popen([sys.executable, "-c", code, str(path)], cwd=baseline, env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
        try:
            assert child.stdout.readline().strip() == "ready"
            with closing(TickJournal(path, BINDING, START, require_attestation=True)) as owner:
                now = START+3000
                owner.attest(UTCObservation(now, 100, 100, "a"*32), now, 100)
            before = bounds(path)
            output, _ = child.communicate("\n", timeout=5)
            assert child.returncode == 0
            assert output.strip() == "OperationalError no such function: r5_writer_protocol"
            assert bounds(path) == before
        finally:
            if child.poll() is None:
                child.kill()
