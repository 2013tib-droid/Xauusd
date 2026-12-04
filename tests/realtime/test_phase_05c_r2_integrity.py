"""Adversarial checks for coverage, time, ambiguous prices and replay publication."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import errno
from itertools import permutations
import json
import sqlite3
import subprocess
import sys
from threading import Barrier

import pytest

from xauusd.realtime.market_data import tick_journal as storage
from xauusd.realtime.market_data.batch import (
    IncompleteBatch, MT5TickBatchAdapter, Page, Tick, utc_at,
)


START = 1_800_000_000_000
BINDING = ["R2 fixture", "XAUUSD"]


def tick(offset, bid=2350, ask=2350.25):
    return Tick(START + offset, bid, ask, 0, 0, 0, 0)


def page(low, high, rows=(), *, received=None):
    return Page(START + low, START + high, received or START + high + 2000, 0, tuple(rows))


def ingest(journal, low, high, rows=()):
    observation = page(low, high, rows)
    journal.ingest((observation,), observation.retrieved_ms, journal.checkpoint())


def snapshot(path, queries):
    with closing(sqlite3.connect(path)) as db:
        return [db.execute(query).fetchall() for query in queries]


@pytest.fixture
def journal(tmp_path):
    result = storage.TickJournal(tmp_path / "capture.db", BINDING, START)
    yield result
    result.close()


def test_unresolved_empty_and_missing_middle_and_tail_survive_restart(journal, tmp_path):
    observed = tick(8000)
    ingest(journal, 0, 5000)
    ingest(journal, 5000, 20_000, [(observed, 1)])
    ingest(journal, 20_000, 45_000)
    ingest(journal, 45_000, 70_000)
    assert journal.db.execute("""
        SELECT result, observed_rows, observed_first_ms, observed_last_ms FROM coverage_reads
        ORDER BY input_id LIMIT 2
    """).fetchall() == [
        ("EMPTY_UNVERIFIED", 0, None, None),
        ("OBSERVED_UNVERIFIED", 1, observed.event_ms, observed.event_ms),
    ]
    with closing(storage.TickJournal(tmp_path / "capture.db", BINDING, START)) as reopened:
        now = START + 90_000
        reopened.append("RECONNECT", now, None)
        first = reopened.next_recovery(now)
        assert first == (START, START + 5000, 0)
        reopened.recover(first, (page(0, 5000, received=now),), now, reopened.checkpoint())
        second = reopened.next_recovery(now)
        assert second == (START + 5000, START + 20_000, 0)
        rows = [(observed, 1), (tick(11_000), 2), (tick(19_999), 1)]
        recovered = (page(5000, 20_000, rows, received=now),)
        reopened.recover(second, recovered, now, reopened.checkpoint())
        with pytest.raises(ValueError, match="stale"):
            reopened.recover(second, recovered, now, reopened.checkpoint())
        assert reopened.checkpoint()[0] == START + 70_000
        assert reopened.db.execute("SELECT multiplicity FROM ticks ORDER BY event_ms").fetchall() == [
            (1,), (2,), (1,),
        ]
        assert reopened.db.execute("""
            SELECT coverage, attempts FROM coverage_intervals WHERE start_ms=?
        """, (START + 5000,)).fetchone() == ("UNVERIFIED", 1)
        assert reopened.db.execute("SELECT 1 FROM quality WHERE reason='SCHEDULED_CLOSURE'").fetchone() is None
        assert reopened.db.execute("SELECT DISTINCT execution_allowed FROM candle_quality").fetchall() == [(0,)]
    output = tmp_path / "replay.db"
    storage.replay_ticks(tmp_path / "capture.db", output)
    queries = ["SELECT * FROM " + name + " ORDER BY 1,2" for name in
               ("ticks", "coverage_intervals", "coverage_reads", "state", "quality")]
    assert snapshot(tmp_path / "capture.db", queries) == snapshot(output, queries)


def test_recovery_exhaustion_and_known_and_suspected_incomplete(journal):
    a = tick(1500)
    ingest(journal, 0, 5000, [(a, 1)])
    ingest(journal, 0, 25_000)
    assert journal.db.execute("""
        SELECT result, suspected_truncation FROM coverage_reads WHERE input_id=2
    """).fetchone() == ("EMPTY_UNVERIFIED", 1)
    journal.append("FAULT", START + 30_000, {"window": [START, START + 5000], "reason": "SATURATED_SECOND"})
    assert journal.db.execute("""
        SELECT result, suspected_truncation, detail FROM coverage_reads WHERE input_id=3
    """).fetchone() == ("INCOMPLETE", 1, "SATURATED_SECOND")
    for attempt in range(storage.RECOVERY_ATTEMPTS):
        now = START + (100 + attempt * 60) * 1000
        interval = journal.next_recovery(now)
        assert interval == (START, START + 5000, attempt)
        journal.recover(interval, (), now, journal.checkpoint(), failure="PAGE_BUDGET_EXHAUSTED")
        assert journal.next_recovery(now) is None
    assert journal.next_recovery(START + 1_000_000) is None
    assert journal.db.execute("""
        SELECT coverage, recovery_status, attempts FROM coverage_intervals WHERE start_ms=?
    """, (START,)).fetchone() == ("UNVERIFIED", "EXHAUSTED", 3)


def test_scan_and_coverage_rollback_together(journal):
    checkpoint = journal.checkpoint()
    journal.db.execute("""
        CREATE TRIGGER fail_state BEFORE UPDATE OF cursor_ms ON state
        BEGIN SELECT RAISE(ABORT, 'injected cursor failure'); END
    """)
    with pytest.raises(sqlite3.IntegrityError, match="injected"):
        ingest(journal, 0, 5000, [(tick(1500), 1)])
    assert journal.checkpoint() == checkpoint
    for table in ("coverage_intervals", "coverage_reads", "ticks", "inputs"):
        assert journal.db.execute("SELECT count(*) FROM " + table).fetchone() == (0,)


def test_late_endpoint_ambiguity_is_per_side_order_independent_and_replayable(tmp_path):
    results = []
    for i, order in enumerate(permutations([tick(3000, 2348), tick(55_000, 2350, 2351)])):
        path = tmp_path / f"source-{i}.db"
        with closing(storage.TickJournal(path, BINDING, START)) as journal:
            for low, high in ((0, 15_000), (15_000, 27_000), (27_000, 39_000), (39_000, 51_000), (51_000, 65_000)):
                rows = [(tick(t), 1) for t in (3000, 15_000, 25_000, 35_000, 45_000, 55_000)
                        if low <= t < high]
                ingest(journal, low, high, rows)
            before = journal.db.execute("SELECT * FROM candles").fetchall()
            assert len(before) == 1
            now = START + 90_000
            first = journal.next_recovery(now)
            journal.recover(first, (page(0, 15_000, [(tick(3000), 1), (tick(3000, 2348), 2)],
                                         received=now),), now, journal.checkpoint())
            # Preserve page partition and explicitly permute the late observations
            # within a single wider overlapping page.
            original = [(tick(t), 1) for t in (3000, 15_000, 25_000, 35_000, 45_000, 55_000)]
            ingest(journal, 0, 90_000, original + [(row, 2 if row.event_ms == START + 3000 else 1)
                                                  for row in order])
            assert journal.db.execute("SELECT * FROM candles").fetchall() == before
            reasons, bid, ask = map(json.loads, journal.db.execute(
                "SELECT reasons, bid, ask FROM corrections ORDER BY input_id DESC LIMIT 1").fetchone())
            assert "AMBIGUOUS_ORDER" in reasons
            assert bid == [None, 2350, 2348, 2350]
            assert ask == [2350.25, 2351, 2350.25, None]
        output = tmp_path / f"replay-{i}.db"
        storage.replay_ticks(path, output)
        queries = ["SELECT * FROM corrections ORDER BY input_id", "SELECT * FROM candles",
                   "SELECT * FROM ticks ORDER BY event_ms, fingerprint"]
        views = snapshot(output, queries)
        assert views == snapshot(path, queries)
        results.append(views)
    assert results[0] == results[1]


def test_legacy_coverage_migration_preserves_published_rows(journal, tmp_path):
    ingest(journal, 0, 5000, [(tick(2000), 1)])
    ingest(journal, 0, 10_000)
    expected = journal.db.execute("SELECT * FROM coverage_reads ORDER BY input_id").fetchall()
    with journal.db:
        for table in ("coverage_reads", "coverage_intervals", "coverage_schema"):
            journal.db.execute("DROP TABLE " + table)
    with closing(storage.TickJournal(tmp_path / "capture.db", BINDING, START)) as reopened:
        assert reopened.db.execute("SELECT * FROM coverage_reads ORDER BY input_id").fetchall() == expected
        assert reopened.checkpoint() == journal.checkpoint()


def adapter_with_clocks(wall, elapsed, rows=()):
    clock = iter(wall)
    timer = iter(elapsed)
    adapter = MT5TickBatchAdapter("XAUUSD", "DEMO LIVE", clock=lambda: utc_at(START + next(clock)))
    adapter.api = type("Terminal", (), {
        "COPY_TICKS_ALL": 0, "copy_ticks_from": lambda *args: rows,
    })()
    adapter._account_guard = lambda: None
    return adapter, lambda: next(timer)


@pytest.mark.parametrize(("wall", "elapsed", "error"), [
    ((8000, 7500), (0, 0), "CLOCK_REGRESSION"),
    ((8000, 11_000), (0, 0), "CLOCK_SKEW"),
    ((8000, 8000), (20, 10), "CLOCK_MONOTONIC_REGRESSION"),
    ((8000, 18_000), (0, 10_000_000_000), "PAGE_TIMEOUT"),
])
def test_read_clock_anomalies(wall, elapsed, error):
    adapter, timer = adapter_with_clocks(wall, elapsed)
    with pytest.raises(IncompleteBatch, match=error):
        adapter.pages(START, START + 5000, timer_ns=timer)


def test_identical_clock_samples_are_valid():
    adapter, timer = adapter_with_clocks((8000, 8000), (0, 0))
    assert adapter.pages(START, START + 5000, timer_ns=timer)[0].retrieved_ms == START + 8000


def test_clock_regression_between_saturated_parent_and_child():
    record = dict(time=START // 1000, time_msc=START + 950, bid=2350, ask=2351,
                  last=0, volume=0, flags=0, volume_real=0)
    adapter, timer = adapter_with_clocks((8000, 8000, 7500), (0, 0, 0), [record, record])
    with pytest.raises(IncompleteBatch, match="CLOCK_REGRESSION"):
        adapter.pages(START, START + 2000, limit=2, timer_ns=timer)


def test_kill_before_publication_and_restart(journal, tmp_path):
    ingest(journal, 0, 5000, [(tick(2000), 1)])
    source, output = tmp_path / "capture.db", tmp_path / "published.db"
    program = """
import sys
import threading
from xauusd.realtime.market_data import tick_journal as storage
def ready(*args):
    print("ready", flush=True)
    threading.Event().wait()
storage._publish_replay = ready
storage.replay_ticks(*sys.argv[1:])
"""
    with subprocess.Popen([sys.executable, "-c", program, str(source), str(output)],
                          stdout=subprocess.PIPE, text=True) as child:
        try:
            assert child.stdout.readline().strip() == "ready"
            child.kill()
            assert child.wait(timeout=10) != 0
        finally:
            if child.poll() is None:
                child.kill()
    assert not output.exists()
    orphan, = tmp_path.glob(".tick-replay-*/building.sqlite3")
    with pytest.raises(ValueError, match="private"):
        storage.replay_ticks(orphan, output)
    storage.replay_ticks(source, output)
    assert snapshot(output, ["PRAGMA integrity_check", "SELECT * FROM replay_complete"]) == [[("ok",)], [(1, 1)]]
    assert not list(tmp_path.glob("published.db-*"))


@pytest.mark.parametrize("failure", ["validation", "disk", "lock"])
def test_failed_replacement_preserves_completed_output(journal, tmp_path, monkeypatch, failure):
    ingest(journal, 0, 5000)
    source, output = tmp_path / "capture.db", tmp_path / "published.db"
    storage.replay_ticks(source, output)
    before = output.read_bytes()
    ingest(journal, 5000, 10_000)
    with closing(sqlite3.connect(output, isolation_level=None)) as blocker:
        if failure == "validation":
            def reject(_):
                raise sqlite3.DatabaseError("validation fault")
            monkeypatch.setattr(storage, "_integrity", reject)
            expected = sqlite3.DatabaseError
        elif failure == "disk":
            def disk_full(_):
                raise OSError(errno.ENOSPC, "disk full")
            monkeypatch.setattr(storage.os, "fsync", disk_full)
            expected = OSError
        else:
            blocker.execute("BEGIN EXCLUSIVE")
            expected = sqlite3.OperationalError
        with pytest.raises(expected):
            storage.replay_ticks(source, output, replace=True)
    assert output.read_bytes() == before
    assert not list(tmp_path.glob(".tick-replay-*"))


def test_existing_output_replacement_and_concurrent_no_clobber(journal, tmp_path, monkeypatch):
    ingest(journal, 0, 5000)
    source, output = tmp_path / "capture.db", tmp_path / "published.db"
    barrier = Barrier(2, timeout=10)
    publish = storage._publish_replay

    def racing_publish(*args):
        barrier.wait()
        publish(*args)

    def run():
        try:
            storage.replay_ticks(source, output)
        except FileExistsError:
            return "collision"
        return "published"

    with monkeypatch.context() as patches, ThreadPoolExecutor(2) as pool:
        patches.setattr(storage, "_publish_replay", racing_publish)
        assert sorted(pool.map(lambda _: run(), range(2))) == ["collision", "published"]
    ingest(journal, 5000, 10_000)
    storage.replay_ticks(source, output, replace=True)
    assert snapshot(output, ["PRAGMA integrity_check", "SELECT * FROM replay_complete"]) == [[("ok",)], [(2, 2)]]
    assert not list(tmp_path.glob(".tick-replay-*"))


def test_collector_blocks_decision_clock_regression_across_restart(tmp_path):
    from dataclasses import dataclass
    from types import SimpleNamespace

    from xauusd.realtime.market_data.tick_capture import collect_synthetic as collect

    @dataclass
    class Instrument:
        symbol: str = "XAUUSD"

    path = tmp_path / "collector.db"
    binding = ["fixture", 42, "stub", {"symbol": "XAUUSD"}]
    with closing(storage.TickJournal(path, binding, START)) as journal:
        ingest(journal, 0, 5000)
    # Restart behind the persisted decision time, then reconnect and regress
    # between the successful page receipt and its publication decision.
    wall = iter((6500, 6500, 12_000, 12_000, 12_000, 12_000, 11_500, 11_500))

    class Adapter:
        api = None
        poll_seconds = 1
        source = SimpleNamespace(environment="fixture")
        account = (42, "stub")
        instrument = Instrument()

        def clock(self):
            return utc_at(START + next(wall))

        def connect(self):
            self.api = object()

        def close(self):
            self.api = None

        def pages(self, low, high, *, timer_ns, read_clock):
            read_clock.sample()
            receipt, _ = read_clock.sample()
            return (Page(low, high, receipt, 0, ()),)

    class Stop:
        waits = 0

        def is_set(self):
            return self.waits == 2

        def wait(self, delay):
            self.waits += 1

    collect(Adapter(), path, Stop(), timer_ns=lambda: 0)
    assert snapshot(path, [
        "SELECT cursor_ms, accepted_ms FROM state",
        "SELECT kind, at_ms FROM inputs ORDER BY id",
        "SELECT result, detail FROM coverage_reads ORDER BY input_id",
    ]) == [
        [(START + 5000, START + 7000)],
        [("BATCH", START + 7000), ("FAULT", START + 6500), ("RECONNECT", START + 12_000),
         ("FAULT", START + 11_500)],
        [("EMPTY_UNVERIFIED", None), ("INCOMPLETE", "CLOCK_REGRESSION")],
    ]


def test_collector_recovers_outside_overlap_with_one_backfill_budget(tmp_path):
    from dataclasses import dataclass
    from types import SimpleNamespace

    from xauusd.realtime.market_data.tick_capture import collect_synthetic as collect

    @dataclass
    class Instrument:
        symbol: str = "XAUUSD"

    path = tmp_path / "collector.db"
    binding = ["fixture", 42, "stub", {"symbol": "XAUUSD"}]
    with closing(storage.TickJournal(path, binding, START)) as journal:
        for low, high in ((0, 5000), (5000, 10_000), (10_000, 40_000), (40_000, 70_000)):
            ingest(journal, low, high)
    now = START + 100_000
    requests = []

    class Adapter:
        api = None
        poll_seconds = 1
        source = SimpleNamespace(environment="fixture")
        account = (42, "stub")
        instrument = Instrument()

        def clock(self):
            return utc_at(now)

        def connect(self):
            self.api = object()

        def close(self):
            self.api = None

        def pages(self, low, high, *, timer_ns, read_clock):
            requests.append((low, high))
            receipt, _ = read_clock.sample()
            rows = ((tick(4999), 1),) if low == START else ()
            return (Page(low, high, receipt, 0, rows),)

    class OnePoll:
        done = False

        def is_set(self):
            return self.done

        def wait(self, delay):
            self.done = True

    collect(Adapter(), path, OnePoll(), timer_ns=lambda: 0)
    assert requests == [(START + 55_000, START + 98_000), (START, START + 5000)]
    assert snapshot(path, [
        "SELECT kind FROM inputs ORDER BY id DESC LIMIT 2",
        "SELECT event_ms FROM ticks",
        "SELECT DISTINCT execution_allowed FROM candle_quality",
    ]) == [[("RECOVERY",), ("BATCH",)], [(START + 4999,)], [(0,)]]


def test_sqlite_disk_full_discards_staging_database(journal, tmp_path, monkeypatch):
    source, output = tmp_path / "capture.db", tmp_path / "published.db"
    ingest(journal, 0, 5000, [(tick(offset), 1) for offset in range(1, 1500)])
    append = storage.TickJournal.append

    def limit_pages(self, *args, **kwargs):
        current = self.db.execute("PRAGMA page_count").fetchone()[0]
        self.db.execute(f"PRAGMA max_page_count={current}")
        return append(self, *args, **kwargs)

    monkeypatch.setattr(storage.TickJournal, "append", limit_pages)
    with pytest.raises(sqlite3.DatabaseError) as error:
        storage.replay_ticks(source, output)
    assert error.value.sqlite_errorcode == sqlite3.SQLITE_FULL
    assert not output.exists()
    assert not list(tmp_path.glob(".tick-replay-*"))
