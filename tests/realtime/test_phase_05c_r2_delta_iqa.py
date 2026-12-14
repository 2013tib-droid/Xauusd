"""Independent synthetic probes against the pinned Phase 05C-R2 candidate."""

from contextlib import closing
from dataclasses import dataclass
import sqlite3
import subprocess
import sys
from threading import Event, Thread
from types import SimpleNamespace

import pytest

from xauusd.realtime.market_data import tick_journal as storage
from xauusd.realtime.market_data.batch import (
    IncompleteBatch, Page, utc_at,
)
from xauusd.realtime.market_data.tick_capture import collect_synthetic as collect

from test_phase_05c_r_independent_qa import START, Terminal, feed, quote


def empty_scan(journal, low, high, now):
    journal.ingest((Page(low, high, now, 0, ()),), now, journal.checkpoint())


@pytest.mark.parametrize("reverse", [False, True])
def test_both_boundaries_share_no_inferred_market_order(tmp_path, monkeypatch, reverse):
    rows = [
        quote(1000), quote(1000, 2349.75, 0.5),
        *[quote(t) for t in (10_000, 20_000, 30_000, 40_000, 50_000)],
        quote(59_999), quote(59_999, spread=0.5),
    ]
    terminal = Terminal(rows[::-1] if reverse else rows)
    path = tmp_path / "source.db"
    with closing(storage.TickJournal(path, "IQA", START)) as journal:
        for low, high in ((0, 10_000), (10_000, 20_000), (20_000, 30_000),
                          (30_000, 40_000), (40_000, 50_000), (50_000, 60_000),
                          (60_000, 65_000)):
            now = START + high + 2000
            terminal.visible_through = now
            pages = feed(terminal, now, monkeypatch).pages(
                START + low, START + high, timer_ns=lambda: 0,
            )
            journal.ingest(pages, now, journal.checkpoint())
        bid, ask, observations, ambiguous = journal._prices(START)
        assert ambiguous and len(observations) == len(rows)
        assert bid == (None, 2350, 2349.75, 2350)
        assert ask == (2350.25, 2350.5, 2350.25, None)
        assert journal.db.execute("SELECT * FROM candles").fetchall() == []
        assert journal.db.execute("SELECT reason FROM quality ORDER BY reason").fetchall() == [
            ("AMBIGUOUS_ASK_CLOSE",), ("AMBIGUOUS_BID_OPEN",), ("AMBIGUOUS_ORDER",),
        ]
    output = tmp_path / "replay.db"
    storage.replay_ticks(path, output)
    with closing(sqlite3.connect(output)) as db:
        assert db.execute("SELECT count(*) FROM ticks").fetchone() == (len(rows),)
        assert db.execute("SELECT * FROM replay_complete").fetchone() == (7, 7)
        assert db.execute("PRAGMA journal_mode").fetchone() == ("delete",)
    assert sorted(p.name for p in tmp_path.glob("replay.db*")) == ["replay.db"]


def test_duplicate_counts_are_maximum_of_replies(tmp_path, monkeypatch):
    with closing(storage.TickJournal(tmp_path / "dup.db", "IQA", START)) as journal:
        for high, count in [(3000, 2), (4000, 1), (5000, 3), (6000, 2)]:
            now = START + high + 2000
            adapter = feed(Terminal([quote(2000)] * count), now, monkeypatch)
            pages = adapter.pages(START, START + high, timer_ns=lambda: 0)
            journal.ingest(pages, now, journal.checkpoint())
        assert journal.db.execute("SELECT multiplicity FROM ticks").fetchall() == [(3,)]
        assert journal.db.execute(
            "SELECT observed_rows, suspected_truncation FROM coverage_reads ORDER BY input_id"
        ).fetchall() == [(2, 0), (1, 1), (3, 0), (2, 1)]
        assert journal.db.execute(
            "SELECT DISTINCT coverage FROM coverage_intervals"
        ).fetchall() == [("UNVERIFIED",)]


@dataclass
class Instrument:
    symbol: str = "XAUUSD"


class CollectorFeed:
    poll_seconds = 1
    source = SimpleNamespace(environment="fixture")
    account = (42, "stub")
    instrument = Instrument()

    def __init__(self, stamps):
        self.api = None
        self.stamps = iter(stamps)

    def clock(self):
        return utc_at(START + next(self.stamps))

    def connect(self):
        self.api = object()

    def close(self):
        self.api = None

    def pages(self, low, high, *, timer_ns, read_clock):
        read_clock.sample()
        received, _ = read_clock.sample()
        return (Page(low, high, received, 0, ()),)


class Polls:
    def __init__(self, limit):
        self.remaining = limit

    def is_set(self):
        return self.remaining == 0

    def wait(self, _):
        self.remaining -= 1


def test_detector_rejects_persistent_forward_step_across_reconnect(tmp_path):
    path = tmp_path / "capture.db"
    binding = ["fixture", 42, "stub", {"symbol": "XAUUSD"}]
    with closing(storage.TickJournal(path, binding, START)) as journal:
        empty_scan(journal, START, START + 5000, START + 7000)
    # A one-hour step at the publication boundary. No monotonic time elapses.
    # The next connection observes the same wrong UTC plateau.
    adapter = CollectorFeed([8000, 8000, 8000, 8000, 3_608_000, 3_608_000]
                            + [3_608_000] * 12)
    collect(adapter, path, Polls(2), timer_ns=lambda: 0)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute(
            "SELECT detail FROM coverage_reads WHERE result='INCOMPLETE'"
        ).fetchall() == [("CLOCK_SKEW",)]
        assert db.execute("SELECT cursor_ms, accepted_ms FROM state").fetchone() == (
            START + 5000, START + 7000,
        )


def test_synchronous_read_waits_for_sdk_even_after_budget(monkeypatch):
    entered, release, returned = Event(), Event(), Event()
    clock = [0]
    outcome = []

    class BlockingTerminal(Terminal):
        def copy_ticks_from(self, *args):
            entered.set()
            assert release.wait(5)
            return []

    adapter = feed(BlockingTerminal([]), START + 7000, monkeypatch)
    adapter.clock = lambda: utc_at(START + 7000 + clock[0] // 1_000_000)

    def run():
        try:
            adapter.pages(START, START + 5000, timer_ns=lambda: clock[0])
        except IncompleteBatch as error:
            outcome.append(str(error))
        finally:
            returned.set()

    thread = Thread(target=run, daemon=True)
    thread.start()
    try:
        assert entered.wait(2)
        clock[0] = 11_000_000_000
        assert not returned.wait(0.1)
    finally:
        release.set()
        thread.join(5)
    assert outcome == ["PAGE_TIMEOUT"]


def test_persistent_recovery_clock_failure_starves_later_intervals(tmp_path):
    path = tmp_path / "capture.db"
    binding = ["fixture", 42, "stub", {"symbol": "XAUUSD"}]
    with closing(storage.TickJournal(path, binding, START)) as journal:
        for offset in (0, 1000, 2000, 3000):
            empty_scan(journal, START + offset, START + offset + 1000, START + offset + 2000)
        empty_scan(journal, START + 4000, START + 84_000, START + 86_000)
    attempts = []

    class RecoveryClockFeed(CollectorFeed):
        def clock(self):
            return utc_at(START + self.wall)

        def pages(self, low, high, **kwargs):
            if high <= START + 4000:
                attempts.append(low)
                kwargs["read_clock"].sample()
                self.wall -= 500
                kwargs["read_clock"].sample()
            return super().pages(low, high, **kwargs)

        def connect(self):
            self.wall = 86_000
            super().connect()

    collect(RecoveryClockFeed(()), path, Polls(5), timer_ns=lambda: 0)
    same_interval = len(set(attempts)) == 1
    assert not (same_interval and len(attempts) > storage.RECOVERY_ATTEMPTS), attempts


def test_recovery_capacity_keeps_up_with_default_poll(tmp_path):
    # SQLite integration run for ten synthetic minutes. One leaf per scan,
    # empty responses, no SDK latency and one recovery opportunity per poll.
    path = tmp_path / "capacity.db"
    with closing(storage.TickJournal(path, "IQA", START)) as journal:
        for second in range(1, 601):
            high = START + 1000 * second
            now = high + 2000
            empty_scan(journal, max(START, high - 16_000), high, now)
            interval = journal.next_recovery(now)
            if interval:
                low, end, _ = interval
                journal.recover(interval, (Page(low, end, now, 0, ()),),
                                now, journal.checkpoint())
            if second in (300, 600):
                counts = journal.db.execute(
                    "SELECT attempts, count(*) FROM coverage_intervals GROUP BY attempts"
                ).fetchall()
                pages = journal.db.execute("PRAGMA page_count").fetchone()[0]
                page_size = journal.db.execute("PRAGMA page_size").fetchone()[0]
                print(f"poll={second} attempts={counts} bytes={pages * page_size}")
        assert journal.db.execute(
            "SELECT DISTINCT coverage FROM coverage_intervals"
        ).fetchall() == [("UNVERIFIED",)]
        overdue = journal.db.execute(
            "SELECT count(*) FROM coverage_intervals WHERE attempts=0 AND next_attempt_ms <= ?",
            (now,),
        ).fetchone()[0]
        assert overdue == 0, f"{overdue} due intervals have never been retried"


def test_overlapping_fault_and_scan_ranges_survive_restart(tmp_path):
    path = tmp_path / "ranges.db"
    with closing(storage.TickJournal(path, "IQA", START)) as journal:
        for high in (10_000, 12_000):
            journal.append("FAULT", START + high + 2000,
                           {"reason": "PAGE_BUDGET_EXHAUSTED", "window": [START, START + high]})
        empty_scan(journal, START, START + 10_000, START + 15_000)
        empty_scan(journal, START + 10_000, START + 60_000, START + 62_000)
        now = START + 100_000
        for _ in range(6):
            interval = journal.next_recovery(now)
            journal.recover(interval, (), now, journal.checkpoint(), failure="SYNTHETIC_EMPTY_FAILURE")
            now += 60_000
    with closing(storage.TickJournal(path, "IQA", START)) as journal:
        assert journal.next_recovery(now) is None  # Remaining adjacent interval is still in overlap.
        assert journal.db.execute(
            "SELECT start_ms, end_ms, recovery_status, coverage FROM coverage_intervals ORDER BY 1,2"
        ).fetchall() == [
            (START, START + 10_000, "EXHAUSTED", "UNVERIFIED"),
            (START, START + 12_000, "EXHAUSTED", "UNVERIFIED"),
            (START + 10_000, START + 60_000, "PENDING", "UNVERIFIED"),
        ]


def test_recovery_loses_race_to_capture_without_partial_writes(tmp_path):
    path = tmp_path / "race.db"
    with (closing(storage.TickJournal(path, "IQA", START)) as recovery,
          closing(storage.TickJournal(path, "IQA", START)) as capture):
        empty_scan(capture, START, START + 1000, START + 3000)
        empty_scan(capture, START + 1000, START + 50_000, START + 52_000)
        now = START + 80_000
        interval = recovery.next_recovery(now)
        token = recovery.checkpoint()
        empty_scan(capture, START + 50_000, START + 51_000, now)
        with pytest.raises(RuntimeError, match="Concurrent batch collector"):
            recovery.recover(interval, (Page(*interval[:2], now, 0, ()),), now, token)
        assert recovery.next_recovery(now) == interval
        assert recovery.db.execute(
            "SELECT count(*) FROM inputs WHERE kind='RECOVERY'"
        ).fetchone() == (0,)


def test_persistent_silent_omission_stays_unverified_after_exhaustion(tmp_path, monkeypatch):
    path = tmp_path / "silent.db"
    omitted = quote(3000, 2351)
    observed = [quote(1000), quote(4500)]
    provider_truth = [observed[0], omitted, observed[1]]
    terminal = Terminal(observed)
    with closing(storage.TickJournal(path, "IQA", START)) as journal:
        now = START + 7000
        pages = feed(terminal, now, monkeypatch).pages(START, START + 5000, timer_ns=lambda: 0)
        journal.ingest(pages, now, journal.checkpoint())
        empty_scan(journal, START + 5000, START + 40_000, START + 42_000)
        for offset in (67_000, 127_000, 187_000):
            now = START + offset
            interval = journal.next_recovery(now)
            assert interval[:2] == (START, START + 5000)
            pages = feed(terminal, now, monkeypatch).pages(*interval[:2], timer_ns=lambda: 0)
            journal.recover(interval, pages, now, journal.checkpoint())
        assert journal.db.execute("SELECT count(*) FROM ticks").fetchone() == (len(provider_truth) - 1,)
        assert journal.db.execute(
            "SELECT result, suspected_truncation FROM coverage_reads WHERE end_ms=?",
            (START + 5000,),
        ).fetchall() == [("OBSERVED_UNVERIFIED", 0)] * 4
        assert journal.db.execute(
            "SELECT coverage, recovery_status FROM coverage_intervals WHERE start_ms=?", (START,),
        ).fetchone() == ("UNVERIFIED", "EXHAUSTED")
        assert journal.db.execute("SELECT qualified, execution_allowed FROM batch_health").fetchone() == (0, 0)


def test_replay_reads_uncheckpointed_source_and_rejects_destination_sidecars(tmp_path):
    source, output = tmp_path / "wal-source.db", tmp_path / "output.db"
    with closing(storage.TickJournal(source, "IQA", START)) as journal:
        empty_scan(journal, START, START + 1000, START + 3000)
        assert (tmp_path / "wal-source.db-wal").stat().st_size > 0
        storage.replay_ticks(source, output)
        with closing(sqlite3.connect(output)) as reader:
            assert reader.execute("SELECT * FROM replay_complete").fetchone() == (1, 1)
            assert reader.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
            reader.execute("BEGIN IMMEDIATE")
            before = output.read_bytes()
            empty_scan(journal, START + 1000, START + 2000, START + 4000)
            with pytest.raises(sqlite3.OperationalError, match="sidecars"):
                storage.replay_ticks(source, output, replace=True)
            assert output.read_bytes() == before
            assert reader.execute("SELECT * FROM replay_complete").fetchone() == (1, 1)
        assert not list(tmp_path.glob(".tick-replay-*"))


def test_directory_sync_failure_never_leaves_a_replaced_output_behind_an_error(tmp_path, monkeypatch):
    # Q6-F1: dulu tes ini mengunci perilaku cacat (error dilempar padahal output
    # sudah (2, 2)). Kontrak kini: flush direktori yang gagal tidak mengganti output.
    source, output = tmp_path / "source.db", tmp_path / "output.db"
    with closing(storage.TickJournal(source, "IQA", START)) as journal:
        empty_scan(journal, START, START + 1000, START + 3000)
        storage.replay_ticks(source, output)
        empty_scan(journal, START + 1000, START + 2000, START + 4000)

        def fail_sync(_):
            raise OSError("injected directory fsync failure")

        monkeypatch.setattr(storage, "_sync_directory", fail_sync)
        with pytest.raises(OSError, match="injected directory fsync"):
            storage.replay_ticks(source, output, replace=True)
        with closing(sqlite3.connect(output)) as db:
            assert db.execute("SELECT * FROM replay_complete").fetchone() == (1, 1)
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not list(tmp_path.glob(".tick-replay-*"))


def test_thirty_day_scheduler_model_matches_short_sqlite_run():
    """Model the due-time queue without waiting for real time or writing every row."""
    from collections import deque

    delay = storage.RECOVERY_DELAY_MS // 1000
    pending = [0] * storage.RECOVERY_ATTEMPTS
    queue = deque()
    exhausted = 0
    horizon = 30 * 24 * 60 * 60
    for poll in range(1, horizon + 1):
        # At most one retry per poll. A retry due on the same poll as a
        # first attempt has the earlier interval start and sorts first.
        if queue and queue[0][0] <= poll:
            _, attempts = queue.popleft()
            pending[attempts] -= 1
            attempts += 1
            if attempts == storage.RECOVERY_ATTEMPTS:
                exhausted += 1
            else:
                queue.append((poll + delay, attempts))
                pending[attempts] += 1
        queue.append((poll + delay, 0))
        pending[0] += 1
        if poll == 600:
            assert (pending, exhausted) == ([291, 155, 77], 77)
    assert (pending, exhausted) == ([1_182_772, 643_060, 349_624], 416_544)
    assert len(queue) == 2_175_456


def test_orphan_can_be_removed_after_producer_exits(tmp_path):
    source, output = tmp_path / "source.db", tmp_path / "output.db"
    with closing(storage.TickJournal(source, "IQA", START)) as journal:
        empty_scan(journal, START, START + 1000, START + 3000)
    program = """
import os
import sys

from xauusd.realtime.market_data import tick_journal
tick_journal._publish_replay = lambda *_: os._exit(19)
tick_journal.replay_ticks(*sys.argv[1:])
"""
    child = subprocess.run([sys.executable, "-c", program, str(source), str(output)],
                           timeout=20, check=False)
    assert child.returncode == 19
    assert not output.exists()
    orphan, = tmp_path.glob(".tick-replay-*")
    staged, = orphan.iterdir()
    with closing(sqlite3.connect(staged)) as db:
        assert db.execute("SELECT * FROM replay_complete").fetchone() == (1, 1)
    staged.unlink()
    orphan.rmdir()
    storage.replay_ticks(source, output)
    assert output.exists()
    assert not list(tmp_path.glob(".tick-replay-*"))


def test_rename_failure_preserves_preexisting_complete_output(tmp_path, monkeypatch):
    source, output = tmp_path / "source.db", tmp_path / "output.db"
    with closing(storage.TickJournal(source, "IQA", START)) as journal:
        empty_scan(journal, START, START + 1000, START + 3000)
        storage.replay_ticks(source, output)
        previous = output.read_bytes()
        empty_scan(journal, START + 1000, START + 2000, START + 4000)

        def fail_rename(staged, target):
            assert target == output and staged.parent.parent == tmp_path
            raise PermissionError("injected rename denial")

        # W-NAT-02: di Windows rename memakai semantik POSIX, bukan os.replace;
        # suntikkan di primitif rename tunggal yang dipakai kedua OS.
        monkeypatch.setattr(storage, "_rename_replacement", fail_rename)
        with pytest.raises(PermissionError, match="injected rename denial"):
            storage.replay_ticks(source, output, replace=True)
        assert output.read_bytes() == previous
        assert not list(tmp_path.glob(".tick-replay-*"))
