"""Independent delta QA: adversarial checks on the ACTUAL v2 SQLite writer, receipt and latest API.

Run from a checkout of the audited realtime or integrated candidate:
    cd <candidate> && python -m pytest -q <this file>
Nothing in the candidate is modified. The clock is an independent controlled object whose
wall, monotonic and synchronization readings can be moved separately.
"""
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import threading

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "tests" / "realtime"), str(ROOT)]

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from test_phase_05a_latency_v2 import BUY, LATEST, SOURCE, entry_quote, make_v2, warm_input  # noqa: E402
from xauusd.realtime.adapters import event_for  # noqa: E402
from xauusd.realtime.api_v2 import create_v2_app  # noqa: E402
from xauusd.realtime import publication_v2  # noqa: E402
from xauusd.realtime.storage import Journal, ReconciliationError  # noqa: E402
from synthetic_watermark import SyntheticWatermark
from xauusd.realtime.timing_v2 import ClockReading, Synchronization, WriterTiming  # noqa: E402

US = timedelta(microseconds=1)
MS = timedelta(milliseconds=1)
S = timedelta(seconds=1)
ZERO = timedelta(0)
WINDOW = 5 * S  # entry window of the frozen v2 contract (close + 5 s)


class Clock:
    """Wall, monotonic and reference sync are independent knobs."""

    def __init__(self, origin, watermark=None, *, max_age=20 * S, max_error=1_000 * US):
        self.origin, self.true = origin, origin
        self.wall_step = ZERO          # OS wall adjustment relative to true time
        self.mono_skew_ns = 0          # monotonic irregularity
        self.trusted, self.uncertainty, self.offset = True, ZERO, ZERO
        self.sync_age = None           # pin the sync anchor at an earlier true time
        self.timing = WriterTiming(self.read, self.sync, max_age=max_age, max_error=max_error, watermark=watermark)

    def set(self, true):
        self.true = true

    def _ns(self, t):
        return (t - self.origin) // US * 1000

    def read(self):
        return ClockReading(self.true + self.wall_step, self._ns(self.true) + self.mono_skew_ns)

    def sync(self):
        t = self.true if self.sync_age is None else self.true - self.sync_age
        return Synchronization(ClockReading(t, self._ns(t)), self.uncertainty, self.offset, self.trusted)


@pytest.fixture(scope="module")
def prefix_db(tmp_path_factory):
    prefix, strict = warm_input(BUY)
    path = tmp_path_factory.mktemp("dqa") / "prefix.db"
    watermark = SyntheticWatermark(path.with_suffix(".anchor"))
    watermark.provision()
    clock = Clock(prefix[0].received_at, watermark)
    with Journal(path, make_v2(), writer_timing=clock.timing) as journal:
        for event in prefix:
            clock.set(event.received_at)
            journal.append(event)
    return path, strict.timestamp, clock.origin


@pytest.fixture
def rig(prefix_db, tmp_path):
    source, close, origin = prefix_db
    path = tmp_path / "w.db"
    shutil.copyfile(source, path)
    shutil.copyfile(source.with_suffix(".anchor"), path.with_suffix(".anchor"))
    clock = Clock(origin, SyntheticWatermark(path.with_suffix(".anchor")))
    clock.set(close)
    journal = Journal(path, make_v2(), writer_timing=clock.timing)
    api = TestClient(create_v2_app(path, clock=lambda: clock.read().wall, writer_timing=clock.timing))
    assert journal.append(event_for(SOURCE, "HEARTBEAT", close))
    try:
        yield journal, api, clock, close, path
    finally:
        try:
            journal.close()
        except Exception:
            pass


def latest(api):
    r = api.get(LATEST)
    if r.status_code != 200:
        return {"http": r.status_code}
    row, = r.json()["items"]
    return row


def state(api):
    return latest(api).get("current_eligibility", latest(api).get("http"))


def eligible_quote(journal, clock, close, at=S):
    clock.set(close + at)
    assert journal.append(entry_quote(BUY, close, 1))


def assert_not_actionable(api):
    row = latest(api)
    if "http" in row:
        assert row["http"] == 503
        return
    assert row["current_eligibility"] != "ELIGIBLE"
    assert row["validated_executable_reference"] is None
    assert row["candidate_entry_plan"] is None


# ---------------------------------------------------------------- baseline

def test_baseline_eligible_then_exact_expiry(rig):
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    clock.set(close + WINDOW - US)
    assert state(api) == "ELIGIBLE"
    clock.set(close + WINDOW)
    assert state(api) == "EXPIRED"


# ------------------------------------------------- processing / commit overrun

def test_processing_starts_before_expiry_finishes_after_in_persist(rig, monkeypatch):
    """Overrun injected in _persist (not apply) still withholds release."""
    journal, api, clock, close, path = rig
    clock.set(close + WINDOW - MS)
    persist = journal._persist

    def slow(offset, result):
        persist(offset, result)
        clock.set(close + WINDOW + US)

    monkeypatch.setattr(journal, "_persist", slow)
    assert journal.append(entry_quote(BUY, close, 1))
    monkeypatch.undo()
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM v2_release").fetchone()[0] == 0
    clock.set(close + WINDOW - MS)  # even if a reader's wall reads earlier, nothing was released
    assert_not_actionable(api)


def test_transient_clock_fault_at_processing_finish_withholds(rig, monkeypatch):
    """The finish-of-processing reading is checked on its own (mutant R09): a wall/monotonic
    disagreement beyond the budget at that instant withholds release, even if the clock looks
    healthy again by the post-commit check."""
    journal, api, clock, close, path = rig
    clock.set(close + S)
    real = publication_v2.Publication.prepare

    def glitch(self, processor, offset):
        clock.wall_step = 5 * MS
        try:
            return real(self, processor, offset)
        finally:
            clock.wall_step = ZERO

    monkeypatch.setattr(publication_v2.Publication, "prepare", glitch)
    assert journal.append(entry_quote(BUY, close, 1))
    monkeypatch.undo()
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM v2_release").fetchone()[0] == 0
    assert_not_actionable(api)


def test_release_transaction_commit_crosses_expiry(rig, monkeypatch):
    """Release check passes, then the release COMMIT completes after expiry: reader must not see ELIGIBLE."""
    journal, api, clock, close, _ = rig
    clock.set(close + WINDOW - MS)
    real = publication_v2.Publication.release

    def late_release(self):
        real(self)                       # receipt written with a pre-expiry 'committed' reading
        clock.set(close + WINDOW)        # commit of the release transaction completes at expiry

    monkeypatch.setattr(publication_v2.Publication, "release", late_release)
    assert journal.append(entry_quote(BUY, close, 1))
    assert_not_actionable(api)


def test_reader_inside_processing_and_release_transactions_sees_no_eligibility(rig, monkeypatch):
    journal, api, clock, close, path = rig
    clock.set(close + S)
    seen = []
    apply = journal.processor.apply

    def observe_apply(event):
        out = apply(event)
        seen.append(("in-processing", state(api)))
        return out

    real_release = publication_v2.Publication.release

    def observe_release(self):
        seen.append(("post-commit-pre-release", state(api)))
        real_release(self)
        seen.append(("release-uncommitted", state(api)))

    monkeypatch.setattr(journal.processor, "apply", observe_apply)
    monkeypatch.setattr(publication_v2.Publication, "release", observe_release)
    assert journal.append(entry_quote(BUY, close, 1))
    monkeypatch.undo()
    assert all(s != "ELIGIBLE" for _, s in seen), seen
    assert [k for k, _ in seen] == ["in-processing", "post-commit-pre-release", "release-uncommitted"]
    assert state(api) == "ELIGIBLE"


def test_lock_contention_on_release_fails_closed(rig, monkeypatch):
    journal, api, clock, close, path = rig
    clock.set(close + S)
    journal.connection.execute("PRAGMA busy_timeout = 200")
    blocker = sqlite3.connect(path, isolation_level=None)
    real_release = publication_v2.Publication.release
    started = []

    def contended(self):
        if not started:
            started.append(1)
        real_release(self)

    # Take the write lock after the diagnostic commit and before the release transaction.
    real_tx = journal.transaction
    calls = []

    @contextmanager
    def tx():
        calls.append(1)
        if len(calls) == 2:
            blocker.execute("BEGIN IMMEDIATE")
        with real_tx():
            yield

    monkeypatch.setattr(journal, "transaction", tx)
    with pytest.raises(sqlite3.OperationalError):
        journal.append(entry_quote(BUY, close, 1))
    monkeypatch.undo()
    blocker.rollback()
    blocker.close()
    assert_not_actionable(api)


def test_queue_backlog_older_event_never_released(rig):
    journal, api, clock, close, _ = rig
    clock.set(close + WINDOW + 10 * MS)  # writer picks the quote up from a backlog after expiry
    assert journal.append(entry_quote(BUY, close, 1))
    assert_not_actionable(api)


# ------------------------------------------------------------- clock behaviour

@pytest.mark.parametrize("step_us", (1, 900))
def test_small_forward_wall_steps_shorten_window(rig, step_us):
    """Within max_error a forward wall step is tolerated, but expiry uses max(monotonic, wall)."""
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    clock.wall_step = timedelta(microseconds=step_us)
    clock.set(close + WINDOW - clock.wall_step - US)
    assert state(api) == "ELIGIBLE"
    clock.set(close + WINDOW - clock.wall_step)
    assert_not_actionable(api)


@pytest.mark.parametrize("step_us", (-1, -900))
def test_any_backward_wall_step_against_fresh_sync_withdraws(rig, step_us):
    """Observed: the read-time sync anchor makes even a 1 us backward wall step fail closed."""
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    clock.wall_step = timedelta(microseconds=step_us)
    clock.set(close + 2 * S)
    assert_not_actionable(api)


def test_backward_wall_step_at_expiry_cannot_extend_window(rig):
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    clock.set(close + WINDOW)          # monotonic says expired
    clock.wall_step = -900 * US        # wall stepped back below expiry, within max_error
    assert_not_actionable(api)


@pytest.mark.parametrize("step", (-2 * MS, 2 * MS, -S, S))
def test_wall_step_beyond_error_budget_withdraws_released_entry(rig, step):
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    clock.wall_step = step
    assert_not_actionable(api)


def test_monotonic_regression_withdraws(rig):
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    clock.mono_skew_ns = -10_000_000_000  # monotonic jumps backwards
    assert_not_actionable(api)


def test_small_monotonic_regression_within_error_budget_withdraws(rig):
    """A 100 us monotonic step back passes the wall/monotonic disagreement budget (1 ms) and the
    expiry max(); only the explicit regression rule rejects it (mutant R05)."""
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    clock.mono_skew_ns = -100_000
    assert_not_actionable(api)


@pytest.mark.parametrize("knob", ("untrusted", "uncertainty", "offset", "sync-stale"))
def test_uncertain_or_expired_clock_evidence_at_read(rig, knob):
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    if knob == "untrusted":
        clock.trusted = False
    elif knob == "uncertainty":
        clock.uncertainty = 1_001 * US
    elif knob == "offset":
        clock.offset = 1_001 * US
    else:
        clock.sync_age = 21 * S       # reference sample older than max_age
    assert_not_actionable(api)


def test_uncertainty_shrinks_window_conservatively(rig):
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    clock.uncertainty = 500 * US
    clock.set(close + WINDOW - 500 * US)
    assert_not_actionable(api)
    clock.set(close + WINDOW - 501 * US)
    assert state(api) == "ELIGIBLE"


@pytest.fixture
def short_rig(prefix_db, tmp_path):
    source, close, origin = prefix_db
    path = tmp_path / "short.db"
    shutil.copyfile(source, path)
    shutil.copyfile(source.with_suffix(".anchor"), path.with_suffix(".anchor"))
    clock = Clock(origin, SyntheticWatermark(path.with_suffix(".anchor")), max_age=3 * S)
    clock.set(close)
    journal = Journal(path, make_v2(), writer_timing=clock.timing)
    api = TestClient(create_v2_app(path, clock=lambda: clock.read().wall, writer_timing=clock.timing))
    assert journal.append(event_for(SOURCE, "HEARTBEAT", close))
    yield journal, api, clock, close, path
    journal.close()


def test_receipt_ages_out_without_any_new_append(short_rig):
    """Receipt sync anchor older than max_age stops eligibility inside the entry window, with no new append."""
    journal, api, clock, close, _ = short_rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    clock.set(close + S + 3 * S - US)
    assert state(api) == "ELIGIBLE"
    clock.set(close + S + 3 * S)       # receipt anchor exactly max_age old; window still open
    assert_not_actionable(api)


def test_restart_never_renews_pre_restart_publication(rig):
    """After a writer restart a signal published before the restart cannot acquire a receipt."""
    journal, api, clock, close, path = rig
    journal.close()
    with Journal(path, make_v2(), writer_timing=clock.timing) as again:
        clock.set(close + S)
        assert again.append(entry_quote(BUY, close, 1))
        assert_not_actionable(api)


# -------------------------------------------------------- restart / replay / rollback

def test_crash_between_commit_and_release_then_restart(rig, monkeypatch):
    journal, api, clock, close, path = rig
    clock.set(close + S)

    def crash(self):
        raise KeyboardInterrupt("simulated process death before final disposition")

    monkeypatch.setattr(publication_v2.Publication, "release", crash)
    with pytest.raises(KeyboardInterrupt):
        journal.append(entry_quote(BUY, close, 1))
    monkeypatch.undo()
    assert_not_actionable(api)
    with Journal(path, make_v2(), writer_timing=clock.timing) as restarted:
        assert_not_actionable(api)
        clock.set(close + 2 * S)
        assert restarted.append(event_for(SOURCE, "HEARTBEAT", close + 2 * S))
        assert_not_actionable(api)   # committed-but-unreleased entry never acquires a receipt


def test_released_entry_withdrawn_on_restart_even_without_close(rig):
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    # Process dies: no close(); a new writer instance takes over.
    restarted = Journal(path, make_v2(), writer_timing=clock.timing)
    assert_not_actionable(api)
    restarted.close()


def test_stale_state_invalidation_is_immediately_visible(rig):
    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    clock.set(close + 2 * S)
    assert journal.append(entry_quote(BUY, close + 2 * S - S, 0, sequence="2", drift=.01))
    row = latest(api)
    assert row["current_eligibility"] == "INVALIDATED"
    assert row["validated_executable_reference"] is None


def test_file_rollback_to_released_state_after_invalidation(rig):
    """Local-write rollback of the whole database (journal + checkpoint + receipt) to an earlier
    eligible state, within the same writer session and entry window."""
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    journal.connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    snap = path.with_suffix(".snap")
    shutil.copyfile(path, snap)
    clock.set(close + 2 * S)
    assert journal.append(entry_quote(BUY, close + S, 0, sequence="2", drift=.01))
    assert state(api) == "INVALIDATED"
    journal.connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    journal.close()   # writer stops (close withdraws its receipt in the live file)
    shutil.copyfile(snap, path)
    for suffix in ("-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
    assert_not_actionable(api)
    with pytest.raises(ReconciliationError, match="watermark"):
        Journal(path, make_v2(), writer_timing=clock.timing)


def test_virtual_writer_cannot_reopen_observed_journal_and_unbound_api_withholds(rig):
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    with pytest.raises(ReconciliationError):
        Journal(path, make_v2())
    other = Clock(clock.origin, clock.timing.watermark)
    other.set(clock.true)
    foreign = TestClient(create_v2_app(path, clock=lambda: other.read().wall, writer_timing=other.timing))
    assert_not_actionable(foreign)   # different trusted-clock session (cross-process stand-in)
    assert_not_actionable(TestClient(create_v2_app(path, clock=lambda: clock.read().wall)))


# ------------------------------------------------------------ tampering

def _tamper(path, sql, args=()):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute(sql, args)
    db.close()


def test_receipt_tamper_cannot_outlive_current_clock(rig):
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    receipts = json.loads(sqlite3.connect(path).execute("SELECT receipts FROM v2_release").fetchone()[0])
    for r in receipts.values():
        r["sync"]["wall"] = (close + 100 * S).isoformat()  # forged far-future anchor
    _tamper(path, "UPDATE v2_release SET receipts = ?", (json.dumps(receipts),))
    clock.set(close + WINDOW)
    assert_not_actionable(api)


def test_checkpoint_tamper_detected_against_receipt(rig):
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    _tamper(path, "UPDATE checkpoint SET status = json_set(status, '$.generation', 99)")
    assert_not_actionable(api)


def test_coordinated_checkpoint_and_receipt_tamper_bound_by_audit_journal(rig):
    """Resurrect an invalidated entry by rewriting checkpoint AND receipt consistently.
    The latest committed audit transition still disagrees, so the API must refuse."""
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    db = sqlite3.connect(path, isolation_level=None)
    good_market, good_release = db.execute(
        "SELECT c.market, r.receipts FROM checkpoint c, v2_release r").fetchone()
    db.close()
    clock.set(close + 2 * S)
    assert journal.append(entry_quote(BUY, close + S, 0, sequence="2", drift=.01))
    assert state(api) == "INVALIDATED"
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("BEGIN IMMEDIATE")
    db.execute("UPDATE checkpoint SET market = ?", (good_market,))
    cp = publication_v2.checkpoint(db)
    from xauusd.realtime.models import encode
    db.execute("INSERT OR REPLACE INTO v2_release VALUES (1, ?, ?, ?, ?)",
               (cp[0], encode(cp), clock.timing.session, good_release))
    db.execute("COMMIT")
    db.close()
    assert_not_actionable(api)


def test_journal_checkpoint_offset_mismatch_is_503(rig):
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    _tamper(path, "UPDATE checkpoint SET event_id = event_id - 1")
    assert latest(api) == {"http": 503}


# ---------------------------------------------------------- concurrency

def test_concurrent_readers_never_observe_eligible_after_expiry(rig):
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    stop, bad = threading.Event(), []

    def reader():
        local = TestClient(create_v2_app(path, clock=lambda: clock.read().wall, writer_timing=clock.timing))
        while not stop.is_set():
            row = latest(local)
            if row.get("current_eligibility") == "ELIGIBLE" and clock.true >= close + WINDOW:
                bad.append(row)

    threads = [threading.Thread(target=reader) for _ in range(3)]
    for t in threads:
        t.start()
    for i in range(40):
        clock.set(close + S + i * 150 * MS)
        journal.append(event_for(SOURCE, "HEARTBEAT", close + S + i * 150 * MS))
    stop.set()
    for t in threads:
        t.join()
    assert not bad


def test_second_writer_fences_first(rig):
    journal, api, clock, close, path = rig
    second = Journal(path, make_v2(), writer_timing=clock.timing)
    clock.set(close + S)
    with pytest.raises(ReconciliationError):
        journal.append(entry_quote(BUY, close, 1))
    assert_not_actionable(api)
    second.close()


@pytest.mark.parametrize("damage", ("journal", "checkpoint", "missing", "corrupt"))
def test_watermark_inconsistent_durable_state(rig, damage):
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    if damage == "journal":
        _tamper(path, "DELETE FROM market_events WHERE id = (SELECT max(id) FROM market_events)")
    elif damage == "checkpoint":
        _tamper(path, "UPDATE checkpoint SET event_id = event_id - 1")
    elif damage == "missing":
        clock.timing.watermark.path.unlink()
    else:
        clock.timing.watermark.path.write_bytes(b"corrupted")
    assert_not_actionable(api)
    with pytest.raises(ReconciliationError):
        Journal(path, make_v2(), writer_timing=clock.timing)


@pytest.mark.parametrize("advanced", (False, True))
def test_interrupted_watermark_update(rig, monkeypatch, advanced):
    journal, api, clock, close, path = rig
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    store = clock.timing.watermark
    cas = store.compare_and_set

    def interrupted(expected, value):
        if advanced:
            assert cas(expected, value)
        raise KeyboardInterrupt("interrupted external update")

    monkeypatch.setattr(store, "compare_and_set", interrupted)
    clock.set(close + 2 * S)
    with pytest.raises(KeyboardInterrupt):
        journal.append(event_for(SOURCE, "HEARTBEAT", close + 2 * S))
    assert_not_actionable(api)
    monkeypatch.undo()
    journal.connection.close()  # no graceful receipt withdrawal
    restarted = Clock(clock.origin, SyntheticWatermark(store.path))
    restarted.set(clock.true)
    if advanced:
        with pytest.raises(ReconciliationError, match="watermark"):
            Journal(path, make_v2(), writer_timing=restarted.timing)
    else:
        with Journal(path, make_v2(), writer_timing=restarted.timing):
            assert_not_actionable(TestClient(create_v2_app(
                path, clock=lambda: restarted.true, writer_timing=restarted.timing,
            )))


def test_receipt_checkpoint_binding_precedes_watermark_check(rig):
    journal, _, clock, close, path = rig
    eligible_quote(journal, clock, close)
    signal_id = next(iter(journal.processor.entries))
    _tamper(path, "UPDATE v2_release SET checkpoint = 'invalid'")
    with pytest.raises(ReconciliationError, match="receipt differs"):
        publication_v2.released(journal.connection, signal_id, close + WINDOW, clock.timing)


def test_release_rejects_superseded_staged_checkpoint(rig, monkeypatch):
    journal, _, clock, close, path = rig
    real_tx = journal.transaction
    calls = 0

    @contextmanager
    def tx():
        nonlocal calls
        calls += 1
        if calls == 2:
            _tamper(path, "UPDATE checkpoint SET status = json_set(status, '$.generation', 99)")
        with real_tx():
            yield

    with monkeypatch.context() as patch:
        patch.setattr(journal, "transaction", tx)
        clock.set(close + S)
        with pytest.raises(ReconciliationError, match="superseded v2 release"):
            journal.append(entry_quote(BUY, close, 1))


def test_api_checks_committed_transition_before_release(rig, monkeypatch):
    from xauusd.realtime import api_v2

    journal, api, clock, close, _ = rig
    eligible_quote(journal, clock, close)

    def reject(*_):
        raise ReconciliationError("injected invalid audit transition")

    monkeypatch.setattr(api_v2, "verify_committed_entry", reject)
    assert latest(api) == {"http": 503}


def test_close_does_not_reuse_pre_release_watermark(rig, monkeypatch):
    journal, api, clock, close, path = rig
    store = clock.timing.watermark
    original_release = publication_v2.Publication.release
    before_release = []

    def capture(self):
        before_release.append(store.read())
        original_release(self)

    monkeypatch.setattr(publication_v2.Publication, "release", capture)
    eligible_quote(journal, clock, close)
    assert state(api) == "ELIGIBLE"
    assert len(before_release) == 1
    with closing(sqlite3.connect(path)) as copy_from, closing(sqlite3.connect(path.with_suffix(".saved"))) as copy_to:
        copy_from.backup(copy_to)
    journal.close()
    assert store.read() != before_release[0]
    shutil.copyfile(path.with_suffix(".saved"), path)
    assert_not_actionable(api)


def test_diagnostic_commit_at_expiry_writes_no_release_receipt(rig, monkeypatch):
    journal, api, clock, close, _ = rig
    real_tx = journal.transaction
    clock.set(close + S)
    first = True

    @contextmanager
    def delayed_commit():
        nonlocal first
        with real_tx():
            yield
            if first:
                first = False
                clock.set(close + WINDOW)

    monkeypatch.setattr(journal, "transaction", delayed_commit)
    assert journal.append(entry_quote(BUY, close, 1))
    assert journal.connection.execute("SELECT count(*) FROM v2_release").fetchone() == (0,)
    assert_not_actionable(api)


@pytest.mark.parametrize("later", ("wall", "monotonic"))
def test_deadline_expires_at_later_clock_estimate(later):
    from xauusd.realtime.timing_v2 import TimingRejected

    origin = datetime(2026, 1, 1, tzinfo=timezone.utc)
    clock = Clock(origin)
    cutoff = origin + S
    fence = clock.timing.deadline(clock.sync(), cutoff)
    wall = cutoff if later == "wall" else cutoff - 100 * US
    monotonic = 1_000_000_000 if later == "monotonic" else 999_900_000
    with pytest.raises(TimingRejected, match="PROCESSING_DEADLINE_ELAPSED"):
        fence.check(ClockReading(wall, monotonic))
