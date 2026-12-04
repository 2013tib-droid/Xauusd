"""Independent R5.1 closure probes for R5-QA-01. Synthetic inputs, disposable journals.

Written for the closure review. Borrowed helpers: ``Sim``, ``SimStop``, ``SupervisedSimFeed``,
``attestation`` and ``seeded`` from the inherited R3 QA module, and ``virtual`` from the
original R5 independent QA module (``qa/phase_05c_r5/test_independent.py``, unchanged).
All assertions in this file were written independently of the candidate's own tests.

Run from an R5.1 checkout with ``PYTHONPATH=.:tests/realtime``. Legacy probes need
``IQA_R5_CHECKOUT`` pointing at a pinned R5 checkout (4bd69794...).
"""
from contextlib import closing
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import textwrap
from threading import Event, Thread
from time import monotonic, monotonic_ns, sleep

import pytest

from qa.phase_05c_r5.test_independent import bounds, last_fault, query, virtual
from test_phase_05c_r3_iqa_delta import BINDING, START
from xauusd.realtime.market_data import tick_capture as capture
from xauusd.realtime.market_data import tick_journal as tj
from xauusd.realtime.market_data.batch import Page, Tick
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks
from xauusd.realtime.market_data.utc_reference import UTCObservation

VIEWS = ("batch_health", "tick_timing", "candle_quality", "unverified_coverage_ranges")
NON_FAULT = ("BATCH", "RECOVERY", "RECONNECT", "NATIVE", "CLOCK_ATTESTED")
ROOT = Path(__file__).resolve().parents[2]
BASE_NS = 10**12


# --------------------------------------------------------------------------- helpers

class Clock:
    """Deterministic monotonic clock. ``set`` is callable from SQL via ``adv``."""

    def __init__(self, ns=BASE_NS):
        self.ns = ns

    def __call__(self):
        return self.ns


def tick(ms, bid=2000.0):
    return Tick(ms, bid, bid + 0.2, 0.0, 1, 0, 0.0)


def pages(low_s, high_s):
    """One-second pages with a tick every 5 s, receipt 100 ms after each page end."""
    result = []
    for s in range(low_s, high_s):
        low, high = START + s * 1000, START + (s + 1) * 1000
        ticks = ((tick(low, 2000.0 + s / 100),) if s % 5 == 0 else ())
        result.append(Page(low, high, high + 100, 0, tuple((t, 1) for t in ticks)))
    return tuple(result)


def seed(path):
    """65 s of ticks: minute 0 sealed with a candle; eligible, confirmed state."""
    with closing(TickJournal(path, BINDING, START)) as journal:
        for s in range(65):
            batch = pages(s, s + 1)
            journal.ingest(batch, batch[-1].retrieved_ms, journal.checkpoint())
    assert query(path, "SELECT count(*) FROM candles") == [(1,)]


TARGET = pages(65, 126)   # second minute; seals minute 1 and creates a candle
TARGET_AT = TARGET[-1].retrieved_ms


def snapshot(path):
    tables = ("state", "inputs", "ticks", "candles", "quality", "corrections",
              "coverage_reads", "coverage_intervals", "capture_publication_pending")
    with closing(sqlite3.connect(path)) as db:
        present = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        return {t: db.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall()
                for t in tables if t in present}


def views(path_or_db):
    if isinstance(path_or_db, sqlite3.Connection):
        return {v: path_or_db.execute(f"SELECT * FROM {v}").fetchall() for v in VIEWS}
    with closing(sqlite3.connect(Path(path_or_db).as_uri() + "?mode=ro", uri=True)) as db:
        return views(db)


def marker(path):
    return query(path, "SELECT input_id FROM capture_publication_pending")


def assert_quarantined(path, tmp_path, label="q"):
    assert marker(path), "pending marker must persist"
    assert all(rows == [] for rows in views(path).values())
    out = tmp_path / f"{label}-replay.db"
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(path, out)
    assert not out.exists()


def assert_unchanged(before, path):
    after = snapshot(path)
    assert after == before


def journal_with_deadline(path, clock, busy=.1):
    j = TickJournal(path, BINDING, START, busy_timeout=busy)
    j.db.create_function("adv", 1, lambda ns: setattr(clock, "ns", ns) or 0)
    return j


# ------------------------------------------------- 1. deadline enforcement (journal level)

@pytest.mark.parametrize("offset,accepted", [(-1, True), (0, False), (1, False)])
def test_entry_boundary_is_exclusive(tmp_path, offset, accepted):
    """Equality expires. One nanosecond before the deadline publishes."""
    path = tmp_path / "j.db"
    seed(path)
    clock = Clock()
    deadline = clock.ns - offset
    before = snapshot(path)
    with closing(journal_with_deadline(path, clock)) as j:
        if accepted:
            j.ingest(TARGET, TARGET_AT, j.checkpoint(), deadline_ns=deadline, timer_ns=clock)
        else:
            with pytest.raises(tj.CaptureDeadlineExpired) as info:
                j.ingest(TARGET, TARGET_AT, j.checkpoint(), deadline_ns=deadline, timer_ns=clock)
            assert info.value.committed is False and str(info.value) == "CAPTURE_STALE"
    if accepted:
        assert bounds(path) == (START + 126_000, START + 120_000)
        assert marker(path) == []
        assert len(views(path)["candle_quality"]) == 2
    else:
        assert_unchanged(before, path)


@pytest.mark.parametrize("point", ["staging_ticks", "staging_state", "marker"])
@pytest.mark.parametrize("exact", [True, False])
def test_expiry_during_staging_rolls_back_everything(tmp_path, point, exact):
    """Advance time from inside the write transaction via SQL triggers."""
    path = tmp_path / "j.db"
    seed(path)
    clock = Clock()
    deadline = clock.ns + 1_000_000_000
    target = deadline if exact else deadline + 7
    table, event = {"staging_ticks": ("ticks", "INSERT"), "staging_state": ("state", "UPDATE"),
                    "marker": ("capture_publication_pending", "INSERT")}[point]
    before = snapshot(path)
    with closing(journal_with_deadline(path, clock)) as j:
        j.db.execute(f"CREATE TEMP TRIGGER pause AFTER {event} ON main.{table} BEGIN SELECT adv({target}); END")
        with pytest.raises(tj.CaptureDeadlineExpired) as info:
            j.ingest(TARGET, TARGET_AT, j.checkpoint(), deadline_ns=deadline, timer_ns=clock)
        assert info.value.committed is False
        assert clock.ns == target
        assert not j.db.in_transaction
    assert_unchanged(before, path)


def _hold_lock(path, held, release_after, released):
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        held.set()
        if release_after is None:
            released.wait(10)
        else:
            sleep(release_after)
        db.execute("ROLLBACK")


def real_clock(deadline_ms):
    t0 = monotonic_ns()
    timer = lambda: BASE_NS + (monotonic_ns() - t0)
    return timer, BASE_NS + int(deadline_ms * 1e6)


@pytest.mark.parametrize("case", ["busy_expired", "acquired_late", "busy_not_expired", "acquired_timely"])
def test_write_lock_acquisition(tmp_path, case):
    """A real competing SQLite write lock; the timer is real monotonic time."""
    path = tmp_path / "j.db"
    seed(path)
    before = snapshot(path)
    held, released = Event(), Event()
    release_after, busy, deadline_ms = {
        "busy_expired": (None, .1, 40),        # SQLITE_BUSY after 100 ms, deadline at 40 ms
        "acquired_late": (.25, 5, 40),         # lock granted ~250 ms, deadline at 40 ms
        "busy_not_expired": (None, .1, 10_000),
        "acquired_timely": (.05, 5, 10_000),
    }[case]
    j = TickJournal(path, BINDING, START, busy_timeout=busy)
    checkpoint = j.checkpoint()
    locker = Thread(target=_hold_lock, args=(path, held, release_after, released))
    locker.start()
    assert held.wait(2)
    try:
        timer, deadline = real_clock(deadline_ms)
        start = monotonic()
        if case in ("busy_expired", "acquired_late"):
            with pytest.raises(tj.CaptureDeadlineExpired) as info:
                j.ingest(TARGET, TARGET_AT, checkpoint, deadline_ns=deadline, timer_ns=timer)
            assert info.value.committed is False
        elif case == "busy_not_expired":
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                j.ingest(TARGET, TARGET_AT, checkpoint, deadline_ns=deadline, timer_ns=timer)
        else:
            j.ingest(TARGET, TARGET_AT, checkpoint, deadline_ns=deadline, timer_ns=timer)
        waited = monotonic() - start
        j.db.close()
    finally:
        released.set()
        locker.join(5)
    print(case, "waited_s", round(waited, 4))
    assert waited >= (.08 if release_after is None else release_after * .8)
    if case == "acquired_timely":
        assert bounds(path) == (START + 126_000, START + 120_000) and marker(path) == []
    else:
        assert_unchanged(before, path)


# --------------------------------------------- 2. case C: late physical COMMIT, quarantine

def late_commit(path, clock, *, exact=True):
    """Payload COMMIT returns at/after the deadline (time injected at the COMMIT statement)."""
    deadline = clock.ns + 1_000_000_000
    with closing(journal_with_deadline(path, clock)) as j:
        def trace(sql):
            if sql == "COMMIT":
                clock.ns = deadline if exact else deadline + 5
        j.db.set_trace_callback(trace)
        with pytest.raises(tj.CaptureDeadlineExpired) as info:
            j.ingest(TARGET, TARGET_AT, j.checkpoint(), deadline_ns=deadline, timer_ns=clock)
        assert info.value.committed is True and str(info.value) == "CAPTURE_COMMIT_OVERRUN"


@pytest.mark.parametrize("exact", [True, False])
def test_late_commit_is_durable_but_ineligible_everywhere(tmp_path, exact):
    path = tmp_path / "j.db"
    seed(path)
    eligible_before = views(path)
    assert eligible_before["candle_quality"] and eligible_before["batch_health"]
    late_commit(path, Clock(), exact=exact)
    # Physical durability: the payload and the marker committed atomically together.
    assert bounds(path) == (START + 126_000, START + 120_000)
    batch_id = query(path, "SELECT max(id) FROM inputs WHERE kind='BATCH'")[0][0]
    assert marker(path) == [(batch_id,)]
    assert query(path, "SELECT count(*) FROM candles") == [(2,)]
    # Eligibility: every supported diagnostic consumer fails closed, including prior data.
    assert_quarantined(path, tmp_path)
    # CLI replay entry point fails closed.
    out = tmp_path / "cli-replay.db"
    cli = subprocess.run([sys.executable, "-m", "xauusd.realtime.market_data.tick_capture", "replay",
                          "--db", str(path), "--output", str(out)], cwd=ROOT, capture_output=True, text=True,
                         env=dict(os.environ, PYTHONPATH=str(ROOT)))
    assert cli.returncode == 1 and "CAPTURE_PUBLICATION_UNCONFIRMED" in cli.stderr
    assert not out.exists()


def test_quarantine_survives_reopen_and_blocks_all_non_fault_inputs(tmp_path):
    path = tmp_path / "j.db"
    seed(path)
    late_commit(path, Clock())
    for attempt in range(3):          # repeated restarts never clear the marker
        with closing(TickJournal(path, BINDING, START)) as j:
            for kind in NON_FAULT:
                payload = {"source": "x"} if kind == "CLOCK_ATTESTED" else None
                with pytest.raises(sqlite3.IntegrityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
                    j.append(kind, j.checkpoint()[3], payload)
            j.append("FAULT", j.checkpoint()[3], {"reason": f"PROBE_{attempt}", "window": None})
        assert_quarantined(path, tmp_path, f"r{attempt}")
    with closing(TickJournal(path, BINDING, START, require_attestation=True)) as j:
        with pytest.raises(sqlite3.IntegrityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
            j.attest(UTCObservation(START + 200_000, BASE_NS, BASE_NS, "c" * 32), START + 200_000, BASE_NS)
    assert_quarantined(path, tmp_path, "pilot")


def test_only_the_acknowledgement_deletes_the_marker():
    """Static check: one INSERT and one DELETE of the marker, both inside append()."""
    src = (ROOT / "xauusd/realtime/market_data/tick_journal.py").read_text()
    statements = [line.strip() for line in src.splitlines() if "capture_publication_pending" in line]
    writes = [s for s in statements if any(w in s.upper() for w in ("INSERT", "DELETE", "DROP", "UPDATE"))]
    assert writes == [
        'self.db.execute("INSERT INTO capture_publication_pending VALUES (?)", (input_id,))',
        'self.db.execute("DELETE FROM capture_publication_pending WHERE input_id=?", (input_id,))',
    ]
    users = subprocess.run(["grep", "-rln", "--include=*.py", "--include=*.js", "--include=*.mjs", "--include=*.html", "capture_publication_pending", "xauusd", "web", "scripts"],
                           cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert users == ["xauusd/realtime/market_data/tick_journal.py"]
    importers = subprocess.run(["grep", "-rlE", "--include=*.py", "--include=*.js", "--include=*.mjs", "tick_journal|TickJournal", "xauusd", "web"],
                               cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert sorted(importers) == ["xauusd/realtime/market_data/tick_capture.py",
                                 "xauusd/realtime/market_data/tick_journal.py"]


def test_market_data_api_never_reads_the_tick_journal(tmp_path):
    from xauusd.realtime.market_data.journal import snapshot as api_snapshot
    from datetime import datetime, timezone
    path = tmp_path / "j.db"
    seed(path)
    late_commit(path, Clock())
    with pytest.raises(ValueError, match="Expected a Phase 05C market data journal"):
        api_snapshot(path, 5, 10, datetime(2027, 1, 15, tzinfo=timezone.utc))


# ------------------------------------------- 3. acknowledgement, readers and contention

def test_readers_before_during_and_after_acknowledgement(tmp_path):
    path = tmp_path / "j.db"
    seed(path)
    baseline = views(path)
    clock = Clock()
    deadline = clock.ns + 1_000_000_000
    seen = {}
    pinned = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, isolation_level=None)
    with closing(journal_with_deadline(path, clock)) as j:
        j.db.create_function("observe_staging", 0, lambda: seen.setdefault("staging", views(path)) and 0)
        j.db.execute("CREATE TEMP TRIGGER watch AFTER INSERT ON main.capture_publication_pending "
                     "BEGIN SELECT observe_staging(); END")

        def trace(sql):
            if sql.startswith("DELETE FROM capture_publication_pending") and "ack" not in seen:
                seen["ack"] = views(path)
                seen["ack_marker"] = marker(path)
                seen["ack_bounds"] = bounds(path)
                out = tmp_path / "mid-replay.db"
                try:
                    replay_ticks(path, out)
                    seen["ack_replay"] = "ALLOWED"
                except ValueError as error:
                    seen["ack_replay"] = str(error)
                # A reader that opens its snapshot now keeps it across the acknowledgement.
                pinned.execute("BEGIN")
                seen["pinned_in"] = views(pinned)
        j.db.set_trace_callback(trace)
        j.ingest(TARGET, TARGET_AT, j.checkpoint(), deadline_ns=deadline, timer_ns=clock)
    # During staging (uncommitted) a reader sees exactly the prior confirmed data.
    assert seen["staging"] == baseline
    # Between payload COMMIT and acknowledgement: physical advance, zero eligible rows.
    assert seen["ack_bounds"] == (START + 126_000, START + 120_000)
    assert seen["ack_marker"] and all(rows == [] for rows in seen["ack"].values())
    assert seen["ack_replay"] == "CAPTURE_PUBLICATION_UNCONFIRMED"
    assert all(rows == [] for rows in seen["pinned_in"].values())
    # The reader that pinned its snapshot mid-acknowledgement still sees nothing.
    assert all(rows == [] for rows in views(pinned).values())
    pinned.execute("COMMIT")
    after = views(pinned)
    pinned.close()
    assert marker(path) == []
    assert len(after["candle_quality"]) == 2 and after["batch_health"][0][:2] == (START + 126_000, START + 120_000)
    replay_ticks(path, tmp_path / "after.db")


@pytest.mark.parametrize("failure", ["lock_contention", "rollback"])
def test_acknowledgement_failure_leaves_quarantine(tmp_path, failure):
    path = tmp_path / "j.db"
    seed(path)
    clock = Clock()
    deadline = clock.ns + 1_000_000_000
    held, released = Event(), Event()
    locker = None
    with closing(journal_with_deadline(path, clock)) as j:
        if failure == "rollback":
            j.db.execute("CREATE TEMP TRIGGER ack_fail BEFORE DELETE ON main.capture_publication_pending "
                         "BEGIN SELECT RAISE(ABORT, 'INJECTED_ACK_FAILURE'); END")
            expected = (sqlite3.IntegrityError, "INJECTED_ACK_FAILURE")
        else:
            def trace(sql):
                nonlocal locker
                if sql.startswith("DELETE FROM capture_publication_pending") and locker is None:
                    locker = Thread(target=_hold_lock, args=(path, held, None, released))
                    locker.start()
                    assert held.wait(2)
            j.db.set_trace_callback(trace)
            expected = (sqlite3.OperationalError, "locked")
        try:
            with pytest.raises(expected[0], match=expected[1]):
                j.ingest(TARGET, TARGET_AT, j.checkpoint(), deadline_ns=deadline, timer_ns=clock)
            assert clock.ns < deadline          # the payload COMMIT itself was timely
            assert not j.db.in_transaction
        finally:
            released.set()
            if locker:
                locker.join(5)
    assert bounds(path) == (START + 126_000, START + 120_000)
    assert_quarantined(path, tmp_path)
    with closing(TickJournal(path, BINDING, START)) as j:
        assert marker(path)
    assert_quarantined(path, tmp_path, "reopened")


# ---------------------------------------------------------- 4. collector-level probes

def _collector(path, seed_seconds=63):
    return virtual(path, seed=seed_seconds, polls=2)


@pytest.mark.parametrize("offset,stale", [(-1, False), (0, True)])
def test_collector_pause_before_transaction_exact_boundary(tmp_path, monkeypatch, offset, stale):
    """Pause inside ingest, after the collector's own watchdog check, to deadline+offset."""
    path = tmp_path / "c.db"
    sim, _, run = _collector(path)
    original = TickJournal.ingest
    calls, before = [], {}

    def ingest(journal, pages_, at_ms, checkpoint, **kw):
        calls.append(kw.get("deadline_ns"))
        if len(calls) == 2:
            before.update(snapshot(path))
            delta = kw["deadline_ns"] + offset - sim.mono_ns
            sim.mono_ns += delta                 # wall and monotonic advance together
            sim.wall_ms += delta // 1_000_000
        return original(journal, pages_, at_ms, checkpoint, **kw)

    monkeypatch.setattr(TickJournal, "ingest", ingest)
    result = run()
    monkeypatch.undo()
    assert len(calls) == 2 and all(c is not None for c in calls)
    after = snapshot(path)
    if stale:
        assert result is False
        # state = (id, cursor, sealed, recovery_until, accepted); FAULT may raise recovery_until only.
        assert [r[:3] + r[4:] for r in after["state"]] == [r[:3] + r[4:] for r in before["state"]]
        for table in ("ticks", "candles", "quality", "corrections", "capture_publication_pending"):
            assert after[table] == before[table], table
        assert [r for r in after["inputs"] if r[1] != "FAULT"] == [r for r in before["inputs"] if r[1] != "FAULT"]
        assert last_fault(path) == [("CAPTURE_STALE",)]
        fault_window = query(path, "SELECT json_extract(payload,'$.window') FROM inputs ORDER BY id DESC LIMIT 1")
        assert fault_window[0][0] is not None
    else:
        assert result is None
        assert after["state"][0][1] > before["state"][0][1]
    assert marker(path) == []
    replay_ticks(path, tmp_path / "replay.db")


def test_collector_late_commit_with_fault_recording_failure(tmp_path, monkeypatch, caplog):
    """Case C, and the separate FAULT cannot be written (write lock held by another process)."""
    path = tmp_path / "c.db"
    sim, _, run = _collector(path)
    original = TickJournal.append
    count, held, released, lockers = [0], Event(), Event(), []

    def append(journal, kind, *args, **kw):
        if kind == "BATCH":
            count[0] += 1
            if count[0] == 2:
                def trace(sql):
                    if sql == "COMMIT":
                        sim.elapse(1.5)
                journal.db.set_trace_callback(trace)
                try:
                    return original(journal, kind, *args, **kw)
                finally:
                    journal.db.set_trace_callback(None)
                    t = Thread(target=_hold_lock, args=(path, held, None, released))
                    t.start()
                    lockers.append(t)
                    assert held.wait(2)
        return original(journal, kind, *args, **kw)

    monkeypatch.setattr(TickJournal, "append", append)
    try:
        assert run() is False
    finally:
        released.set()
        for t in lockers:
            t.join(5)
    monkeypatch.undo()
    assert "capture_deadline_fault_not_recorded" in caplog.text
    assert query(path, "SELECT count(*) FROM inputs WHERE json_extract(payload,'$.reason') LIKE 'CAPTURE_%'") == [(0,)]
    assert_quarantined(path, tmp_path)


def test_collector_ack_overrun_keeps_timely_payload_eligible(tmp_path, monkeypatch):
    """Documented case: payload COMMIT observed timely, acknowledgement completes late."""
    path = tmp_path / "c.db"
    sim, _, run = _collector(path)
    original = TickJournal.append
    count, seen = [0], {}

    def append(journal, kind, *args, **kw):
        if kind == "BATCH":
            count[0] += 1
            if count[0] == 2:
                def trace(sql):
                    if sql.startswith("DELETE FROM capture_publication_pending"):
                        seen["deadline"] = kw["deadline_ns"]
                        seen["at_ack"] = sim.timer()
                        seen["views_mid"] = views(path)
                        sim.elapse(3600)          # an hour-long pause during the acknowledgement
                journal.db.set_trace_callback(trace)
                try:
                    return original(journal, kind, *args, **kw)
                finally:
                    journal.db.set_trace_callback(None)
        return original(journal, kind, *args, **kw)

    monkeypatch.setattr(TickJournal, "append", append)
    assert run() is False
    monkeypatch.undo()
    assert seen["at_ack"] < seen["deadline"]
    assert all(rows == [] for rows in seen["views_mid"].values())
    assert last_fault(path) == [("CAPTURE_ACK_OVERRUN",)]
    assert marker(path) == []
    health = views(path)["batch_health"]
    assert health and health[0][4] == "FAULT" and health[0][-2:] == (0, 0)
    replay_ticks(path, tmp_path / "replay.db")


# ------------------------------------------------- 5. process termination and restart

CHILD = textwrap.dedent("""
    import os, signal, sys
    from contextlib import closing
    sys.path[:0] = [sys.argv[1], sys.argv[1] + "/tests/realtime"]
    from qa.phase_05c_r5_1.test_closure import Clock, TARGET, TARGET_AT, journal_with_deadline
    path, mode = sys.argv[2], sys.argv[3]
    clock = Clock()
    deadline = clock.ns + 1_000_000_000
    j = journal_with_deadline(path, clock)
    def trace(sql):
        if mode == "before_ack" and sql.startswith("DELETE FROM capture_publication_pending"):
            os.kill(os.getpid(), signal.SIGKILL)
        if mode == "late_then_kill" and sql == "COMMIT":
            clock.ns = deadline + 1
    j.db.set_trace_callback(trace)
    try:
        j.ingest(TARGET, TARGET_AT, j.checkpoint(), deadline_ns=deadline, timer_ns=clock)
    except Exception as error:
        print(type(error).__name__, error, flush=True)
        os.kill(os.getpid(), signal.SIGKILL)   # no fault, no cleanup
    print("UNREACHABLE", flush=True)
""")


@pytest.mark.parametrize("mode", ["before_ack", "late_then_kill"])
def test_sigkill_between_commit_and_acknowledgement(tmp_path, mode):
    path = tmp_path / "k.db"
    seed(path)
    child = subprocess.run([sys.executable, "-c", CHILD, str(ROOT), str(path), mode],
                           cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert child.returncode == -signal.SIGKILL, child.stderr
    assert "UNREACHABLE" not in child.stdout
    if mode == "late_then_kill":
        assert child.stdout.startswith("CaptureDeadlineExpired CAPTURE_COMMIT_OVERRUN")
    assert bounds(path) == (START + 126_000, START + 120_000)
    assert_quarantined(path, tmp_path)
    # Restart a collector on the quarantined journal: it cannot publish or clear the marker.
    before = snapshot(path)
    from test_phase_05c_r3_iqa_delta import Sim
    sim = Sim(START + 200_000)
    with pytest.raises(sqlite3.IntegrityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        capture.collect_synthetic(_feed(sim), path, _stop(sim), timer_ns=sim.timer,
                                  clock_attestation=_attest(sim))
    after = snapshot(path)
    assert after["state"] == before["state"] and after["capture_publication_pending"] == before["capture_publication_pending"]
    assert [r for r in after["inputs"] if r[1] != "FAULT"] == [r for r in before["inputs"] if r[1] != "FAULT"]
    assert_quarantined(path, tmp_path, "restart")


def _feed(sim):
    from test_phase_05c_r3_iqa_delta import SupervisedSimFeed
    from xauusd.realtime.market_data.sdk_worker import SDKWorker
    feed = SupervisedSimFeed(sim)
    feed.worker = SDKWorker(_stop(sim), object)
    return feed


def _stop(sim):
    from test_phase_05c_r3_iqa_delta import SimStop
    return SimStop(sim, 2)


def _attest(sim):
    from test_phase_05c_r3_iqa_delta import attestation
    return attestation(sim)


# ------------------------------------------- 6. writers: stale, handoff, legacy R5

def test_handoff_attempt_between_commit_and_ack_is_refused(tmp_path):
    path = tmp_path / "h.db"
    seed(path)
    clock = Clock()
    obs = lambda ch: (UTCObservation(START + 130_000, BASE_NS, BASE_NS, ch), START + 130_000, BASE_NS)
    with closing(journal_with_deadline(path, clock)) as a, closing(
            TickJournal(path, BINDING, START, require_attestation=True)) as b:
        a.attest(*obs("a" * 32))
        epoch = query(path, "SELECT epoch FROM pilot_writer_epoch")
        seen = {}

        def trace(sql):
            if sql.startswith("DELETE FROM capture_publication_pending") and "b" not in seen:
                try:
                    b.attest(*obs("b" * 32))
                    seen["b"] = "ATTESTED"
                except sqlite3.IntegrityError as error:
                    seen["b"] = str(error)
        a.db.set_trace_callback(trace)
        a.ingest(TARGET, START + 130_000, a.checkpoint(), deadline_ns=clock.ns + 10**9, timer_ns=clock)
        a.db.set_trace_callback(None)
        assert seen["b"] == "CAPTURE_PUBLICATION_UNCONFIRMED"
        assert query(path, "SELECT epoch FROM pilot_writer_epoch") == epoch
        assert marker(path) == [] and views(path)["candle_quality"]
        # After acknowledgement, a proper handoff fences A even with a deadline.
        b.attest(*obs("d" * 32))
        before = snapshot(path)
        more = (Page(START + 126_000, START + 127_000, START + 130_500, 0, ()),)
        with pytest.raises((ValueError, RuntimeError)):
            a.ingest(more, START + 130_500, a.checkpoint(), deadline_ns=clock.ns + 10**9, timer_ns=clock)
        assert_unchanged(before, path)
        b.ingest(more, START + 130_500, b.checkpoint(), deadline_ns=clock.ns + 10**9, timer_ns=clock)
        assert marker(path) == []


def test_concurrent_handoff_race_preserves_invariants(tmp_path):
    """B waits on the write lock while A publishes. Either order is acceptable;
    the marker must be gone exactly when A acknowledged, and B never clears it."""
    outcomes = []
    for i in range(15):
        path = tmp_path / f"race{i}.db"
        seed(path)
        clock = Clock()
        obs = lambda ch: (UTCObservation(START + 130_000, BASE_NS, BASE_NS, ch), START + 130_000, BASE_NS)
        with closing(TickJournal(path, BINDING, START, require_attestation=True)):
            pass
        with closing(journal_with_deadline(path, clock, busy=5)) as a:
            a.attest(*obs("a" * 32))
            started, result = Event(), {}

            def contender():
                started.set()
                try:
                    with closing(TickJournal(path, BINDING, START, require_attestation=True,
                                             busy_timeout=5)) as b:
                        b.attest(*obs("b" * 32))
                    result["b"] = "ATTESTED"
                except sqlite3.IntegrityError as error:
                    result["b"] = str(error)

            def pause():
                if not started.is_set():
                    Thread(target=contender, daemon=True).start()
                    started.wait(1)
                    sleep(.01)
                return 0
            a.db.create_function("pause", 0, pause)
            a.db.execute("CREATE TEMP TRIGGER p AFTER INSERT ON main.capture_publication_pending "
                         "BEGIN SELECT pause(); END")
            a.ingest(TARGET, START + 130_000, a.checkpoint(), deadline_ns=clock.ns + 10**9, timer_ns=clock)
            for _ in range(500):
                if "b" in result:
                    break
                sleep(.01)
            outcomes.append(result["b"])
            assert result["b"] in ("ATTESTED", "CAPTURE_PUBLICATION_UNCONFIRMED")
            assert marker(path) == []
            assert bounds(path) == (START + 126_000, START + 120_000)
            assert query(path, "SELECT epoch FROM pilot_writer_epoch") == [(2 if result["b"] == "ATTESTED" else 1,)]
    print("race_outcomes", {o: outcomes.count(o) for o in set(outcomes)})


LEGACY = textwrap.dedent("""
    import json, sys
    from contextlib import closing
    from xauusd.realtime.market_data.batch import Page, Tick
    from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks
    from xauusd.realtime.market_data.utc_reference import UTCObservation
    path, mode, extra = sys.argv[1], sys.argv[2], sys.argv[3]
    START = 1800000000000
    BINDING = json.loads(extra)
    def pg(s):
        lo, hi = START + s*1000, START + (s+1)*1000
        return Page(lo, hi, hi+100, 0, ((Tick(lo, 2100.0, 2100.2, 0.0, 1, 0, 0.0), 1),))
    try:
        if mode == "replay":
            replay_ticks(path, sys.argv[4])
            print("REPLAYED")
        elif mode == "ingest":
            with closing(TickJournal(path, BINDING, START)) as j:
                c = j.checkpoint()
                j.ingest((pg(c[0]//1000 - START//1000),), c[0] + 1100, c)
            print("INGESTED")
        elif mode == "attest_ingest":
            with closing(TickJournal(path, BINDING, START, require_attestation=True)) as j:
                c = j.checkpoint()
                now = c[3] + 1000
                j.attest(UTCObservation(now, 5, 5, "e"*32), now, 5)
                c = j.checkpoint()
                j.ingest((pg(c[0]//1000 - START//1000),), c[0] + 1100, c)
            print("INGESTED")
        elif mode == "hold":
            with closing(TickJournal(path, BINDING, START)) as j:
                print("ready", flush=True)
                input()
                c = j.checkpoint()
                j.ingest((pg(c[0]//1000 - START//1000),), c[0] + 1100, c)
            print("INGESTED")
    except Exception as error:
        print(type(error).__name__, error)
""")


def legacy(path, mode, *more, stdin=None):
    r5 = Path(os.environ["IQA_R5_CHECKOUT"]).resolve()
    import json
    args = [sys.executable, "-c", LEGACY, str(path), mode, json.dumps(BINDING), *map(str, more)]
    env = dict(os.environ, PYTHONPATH=str(r5))
    if stdin is not None:
        return subprocess.Popen(args, cwd=r5, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    return subprocess.run(args, cwd=r5, env=env, capture_output=True, text=True, timeout=60).stdout.strip()


def test_legacy_r5_writer_cannot_write_into_quarantine(tmp_path):
    path = tmp_path / "l.db"
    seed(path)
    late_commit(path, Clock())
    before = snapshot(path)
    assert legacy(path, "ingest") == "IntegrityError CAPTURE_PUBLICATION_UNCONFIRMED"
    assert_unchanged(before, path)


def test_open_legacy_r5_handle_is_fenced_by_quarantine(tmp_path):
    path = tmp_path / "l.db"
    seed(path)
    with legacy(path, "hold", stdin=True) as child:
        try:
            assert child.stdout.readline().strip() == "ready"
            late_commit(path, Clock())
            before = snapshot(path)
            out, _ = child.communicate("\n", timeout=30)
        finally:
            if child.poll() is None:
                child.kill()
    assert out.strip() == "IntegrityError CAPTURE_PUBLICATION_UNCONFIRMED"
    assert_unchanged(before, path)


def test_legacy_r5_replay_does_not_honor_quarantine(tmp_path):
    """Characterization (expected to PASS while the gap exists): pre-R5.1 replay code
    copies an unconfirmed late commit into an artifact whose views expose it."""
    path = tmp_path / "l.db"
    seed(path)
    late_commit(path, Clock())
    out = tmp_path / "legacy-replay.db"
    assert legacy(path, "replay", out) == "REPLAYED"
    assert bounds(out) == (START + 126_000, START + 120_000)
    exposed = views(out)
    assert len(exposed["candle_quality"]) == 2 and exposed["batch_health"]


def test_legacy_r5_writer_publishes_without_deadline_on_migrated_journal(tmp_path):
    """Characterization (expected to PASS while the gap exists): no version fence
    stops a pre-R5.1 process from attesting and publishing without a deadline."""
    path = tmp_path / "l.db"
    seed(path)
    with closing(TickJournal(path, BINDING, START, require_attestation=True)) as j:
        j.attest(UTCObservation(START + 66_000, BASE_NS, BASE_NS, "a" * 32), START + 66_000, BASE_NS)
        j.ingest(pages(65, 66), START + 66_100, j.checkpoint(), deadline_ns=BASE_NS + 10**9, timer_ns=Clock())
    assert query(path, "SELECT 1 FROM sqlite_master WHERE name='capture_publication_pending'") == [(1,)]
    before = bounds(path)
    assert legacy(path, "attest_ingest") == "INGESTED"
    assert bounds(path)[0] == before[0] + 1000
    assert marker(path) == []
