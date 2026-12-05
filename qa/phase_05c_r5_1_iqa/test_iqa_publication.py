"""IQA-P: R5.1 deadline, atomic publication and quarantine at journal level.

Every probe seeds a journal with one timely BATCH, then drives a second BATCH
whose scripted timer reaches the deadline at an exact check point.
"""

from contextlib import closing
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import textwrap

import pytest

from iqa_harness import (
    BINDING, START, VIEWS, Script, batch, bounds, faults, pending, rows, snapshot, views,
)
from xauusd.realtime.market_data.tick_journal import (
    CaptureDeadlineExpired, TickJournal, replay_ticks,
)

DEADLINE = 10**12
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def seeded(path):
    journal = TickJournal(path, BINDING, START, busy_timeout=.1)
    pages, at = batch(START, START + 30_000)
    journal.ingest(pages, at, journal.checkpoint(), deadline_ns=DEADLINE, timer_ns=Script(0))
    return journal


def second(journal, script):
    pages, at = batch(START + 15_000, START + 75_000)  # seals the first minute
    journal.ingest(pages, at, journal.checkpoint(), deadline_ns=DEADLINE, timer_ns=script)


# --- Boundary matrix ---------------------------------------------------------

@pytest.mark.parametrize("call", [0, 1, 2], ids=["pre_begin", "lock_held", "pre_commit"])
@pytest.mark.parametrize("offset", [-1, 0, 1], ids=["minus_1ns", "equal", "plus_1ns"])
def test_uncommitted_check_points_roll_back_atomically(tmp_path, call, offset):
    path = tmp_path / "j.db"
    with closing(seeded(path)) as journal:
        before = snapshot(path)
        script = Script(0, {call: DEADLINE + offset})
        if offset < 0:
            second(journal, script)
            assert bounds(path) == (START + 75_000, START + 60_000)
            assert pending(path) == []
            return
        with pytest.raises(CaptureDeadlineExpired) as caught:
            second(journal, script)
        assert caught.value.committed is False and str(caught.value) == "CAPTURE_STALE"
        assert not journal.db.in_transaction
        # Every table, including the marker table, is byte-for-byte unchanged.
        assert snapshot(path) == before
        assert script.calls == call + 1, "no further check point may run after expiry"


@pytest.mark.parametrize("offset", [-1, 0, 1], ids=["minus_1ns", "equal", "plus_1ns"])
def test_post_commit_check_point_quarantines(tmp_path, offset):
    path = tmp_path / "j.db"
    with closing(seeded(path)) as journal:
        visible_before = views(path)
        assert all(visible_before[v] for v in VIEWS)
        if offset < 0:
            second(journal, Script(0, {3: DEADLINE + offset}))
            assert pending(path) == [] and all(views(path).values())
            return
        with pytest.raises(CaptureDeadlineExpired) as caught:
            second(journal, Script(0, {3: DEADLINE + offset}))
        assert caught.value.committed is True and str(caught.value) == "CAPTURE_COMMIT_OVERRUN"
    # Physical state advanced (documented contract case C) ...
    assert bounds(path) == (START + 75_000, START + 60_000)
    last = rows(path, "SELECT max(id) FROM inputs WHERE kind='BATCH'")[0][0]
    assert pending(path) == [(last,)]
    # ... but every diagnostic view, including previously eligible rows, is empty.
    assert all(rows_ == [] for rows_ in views(path).values())
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(path, tmp_path / "out.db")
    assert not (tmp_path / "out.db").exists()


# --- Snapshot isolation of readers during the acknowledgement window ---------

def test_reader_in_ack_window_sees_marker_not_views(tmp_path):
    path = tmp_path / "j.db"
    seen = {}

    def read_between_commit_and_ack():
        with closing(sqlite3.connect(path)) as reader:
            reader.execute("BEGIN")
            seen["views"] = {v: reader.execute(f"SELECT count(*) FROM {v}").fetchone()[0] for v in VIEWS}
            seen["raw_ticks"] = reader.execute("SELECT count(*) FROM ticks").fetchone()[0]
            seen["cursor"] = reader.execute("SELECT cursor_ms FROM state").fetchone()[0]

    with closing(seeded(path)) as journal:
        second(journal, Script(0, hooks={3: read_between_commit_and_ack}))
    assert seen["views"] == dict.fromkeys(VIEWS, 0)
    # Raw tables are outside the publication contract and do expose the payload.
    assert seen["cursor"] == START + 75_000 and seen["raw_ticks"] > 0
    assert pending(path) == [] and all(views(path).values())


def test_marker_is_atomic_with_payload_commit(tmp_path):
    """Observe the database at the first statement after the payload COMMIT.

    If the marker were written in a separate transaction, a reader here would
    see the advanced cursor with populated views.
    """
    path = tmp_path / "j.db"
    seen = []
    with closing(seeded(path)) as journal:
        state = {"committed": False}

        def trace(statement):
            if statement.strip().upper() == "COMMIT" and not state["committed"]:
                state["committed"] = True
            elif state["committed"] and not seen:
                with closing(sqlite3.connect(path)) as reader:
                    seen.append((reader.execute("SELECT cursor_ms FROM state").fetchone()[0],
                                 reader.execute("SELECT count(*) FROM capture_publication_pending").fetchone()[0],
                                 reader.execute("SELECT count(*) FROM batch_health").fetchone()[0]))

        journal.db.set_trace_callback(trace)
        second(journal, Script(0))
        journal.db.set_trace_callback(None)
    assert seen == [(START + 75_000, 1, 0)]


def test_long_running_reader_snapshot_is_consistent(tmp_path):
    """A reader that opened before the late commit keeps its pre-commit snapshot."""
    path = tmp_path / "j.db"
    with closing(seeded(path)) as journal, closing(sqlite3.connect(path)) as reader:
        reader.execute("BEGIN")
        before = reader.execute("SELECT * FROM batch_health").fetchall()
        with pytest.raises(CaptureDeadlineExpired):
            second(journal, Script(0, {3: DEADLINE}))
        assert reader.execute("SELECT * FROM batch_health").fetchall() == before
        reader.rollback()
        assert reader.execute("SELECT * FROM batch_health").fetchall() == []


# --- Acknowledgement failure (finding IQA-01) ---------------------------------

def test_ack_write_lock_contention_leaves_timely_batch_quarantined(tmp_path):
    """A timely payload COMMIT whose acknowledgement cannot get the write lock.

    The payload committed before the deadline, so the contract says it should
    become eligible. A competing writer takes the lock between the two
    transactions; the acknowledgement fails with a plain OperationalError, not
    CaptureDeadlineExpired, and the marker stays. Fail-closed, but the batch is
    permanently quarantined with no clearance path.
    """
    path = tmp_path / "j.db"
    holder = sqlite3.connect(path, timeout=0, isolation_level=None)

    def competing_writer():
        holder.execute("BEGIN IMMEDIATE")

    try:
        with closing(seeded(path)) as journal:
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                second(journal, Script(0, hooks={3: competing_writer}))
            assert not journal.db.in_transaction
    finally:
        holder.rollback()
        holder.close()
    assert bounds(path) == (START + 75_000, START + 60_000)
    assert len(pending(path)) == 1
    assert all(r == [] for r in views(path).values())
    assert faults(path) == []  # nothing durable explains the quarantine
    # Reopen: still quarantined, and ordinary inputs are refused.
    with closing(TickJournal(path, BINDING, START)) as journal:
        with pytest.raises(sqlite3.IntegrityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
            journal.append("RECONNECT", START + 90_000, None, expected=journal.checkpoint())
    assert len(pending(path)) == 1


# --- Restart behaviour after case C ------------------------------------------

def test_quarantine_survives_reopen_and_admits_only_faults(tmp_path):
    path = tmp_path / "j.db"
    with closing(seeded(path)) as journal:
        with pytest.raises(CaptureDeadlineExpired):
            second(journal, Script(0, {3: DEADLINE}))
    for _ in range(2):
        with closing(TickJournal(path, BINDING, START)) as journal:
            checkpoint = journal.checkpoint()
            pages, at = batch(START + 60_000, START + 80_000)
            for attempt in (
                lambda: journal.append("RECONNECT", at, None, expected=checkpoint),
                lambda: journal.ingest(pages, at, checkpoint),
                lambda: journal.append("CLOCK_ATTESTED", at, {"source": "x"}, expected=checkpoint),
            ):
                with pytest.raises(sqlite3.IntegrityError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
                    attempt()
            journal.append("FAULT", at, {"reason": "IQA_OPERATOR_NOTE", "window": None},
                           expected=checkpoint)
    assert bounds(path) == (START + 75_000, START + 60_000)
    assert all(r == [] for r in views(path).values())
    assert faults(path).count("IQA_OPERATOR_NOTE") == 2


def test_binding_change_is_refused_on_reopen(tmp_path):
    path = tmp_path / "j.db"
    seeded(path).close()
    other = [BINDING[0], 7002, BINDING[2], BINDING[3]]
    with pytest.raises(RuntimeError, match="binding or configuration changed"):
        TickJournal(path, other, START)


# --- Abrupt termination ------------------------------------------------------

CHILD = textwrap.dedent("""
    import os, signal, sys
    sys.path[:0] = [{here!r}, {repo!r}]
    from iqa_harness import BINDING, START, Script, batch
    from xauusd.realtime.market_data.tick_journal import TickJournal
    path, point = sys.argv[1], int(sys.argv[2])
    journal = TickJournal(path, BINDING, START, busy_timeout=.1)
    pages, at = batch(START + 15_000, START + 75_000)
    kill = lambda: os.kill(os.getpid(), signal.SIGKILL)
    journal.ingest(pages, at, journal.checkpoint(), deadline_ns=10**12, timer_ns=Script(0, hooks={{point: kill}}))
    print("survived")
""")


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX SIGKILL")
@pytest.mark.parametrize("point,quarantined", [(1, False), (2, False), (3, True)],
                         ids=["kill_lock_held", "kill_staged", "kill_before_ack"])
def test_sigkill_recovery(tmp_path, point, quarantined):
    path = tmp_path / "j.db"
    seeded(path).close()
    before = snapshot(path)
    script = tmp_path / "child.py"
    script.write_text(CHILD.format(here=str(HERE), repo=str(REPO)))
    result = subprocess.run([sys.executable, str(script), str(path), str(point)],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == -signal.SIGKILL, result.stderr
    assert rows(path, "PRAGMA integrity_check") == [("ok",)]
    if not quarantined:
        assert snapshot(path) == before
        with closing(TickJournal(path, BINDING, START, busy_timeout=.1)) as journal:
            second(journal, Script(0))
        assert bounds(path) == (START + 75_000, START + 60_000) and pending(path) == []
        replay_ticks(path, tmp_path / "replay.db")
        assert bounds(tmp_path / "replay.db") == bounds(path)
    else:
        assert bounds(path) == (START + 75_000, START + 60_000)
        assert len(pending(path)) == 1
        assert all(r == [] for r in views(path).values())
        with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
            replay_ticks(path, tmp_path / "replay.db")


# --- Replay equivalence of eligible journals ---------------------------------

def test_replay_reproduces_eligible_state(tmp_path):
    path = tmp_path / "j.db"
    with closing(seeded(path)) as journal:
        second(journal, Script(0))
        pages, at = batch(START + 60_000, START + 140_000)
        journal.ingest(pages, at, journal.checkpoint(), deadline_ns=DEADLINE, timer_ns=Script(0))
    replay_ticks(path, tmp_path / "replay.db")
    for table in ("state", "ticks", "candles", "quality", "corrections"):
        assert rows(path, f"SELECT * FROM {table} ORDER BY 1") == \
               rows(tmp_path / "replay.db", f"SELECT * FROM {table} ORDER BY 1"), table


# --- Pre-R5.1 client against an R5.1 quarantine (independent confirmation) ---

def _r5_tree(tmp_path):
    tree = tmp_path / "r5"
    tree.mkdir()
    archive = subprocess.run(["git", "-C", str(REPO), "archive", "4bd69794a792ead5ed370f341908aa7bd6c6b0c4",
                              "xauusd"], capture_output=True)
    if archive.returncode:
        pytest.skip("R5 commit not available in this clone")
    subprocess.run(["tar", "-x", "-C", str(tree)], input=archive.stdout, check=True)
    return tree


@pytest.mark.skipif(sys.platform == "win32", reason="uses tar")
def test_pre_r51_replay_exports_quarantined_journal(tmp_path):
    path = tmp_path / "j.db"
    with closing(seeded(path)) as journal:
        with pytest.raises(CaptureDeadlineExpired):
            second(journal, Script(0, {3: DEADLINE}))
    tree = _r5_tree(tmp_path)
    code = ("import sys; from xauusd.realtime.market_data.tick_journal import replay_ticks; "
            "replay_ticks(sys.argv[1], sys.argv[2])")
    env = dict(os.environ, PYTHONPATH=str(tree))
    out = tmp_path / "r5-replay.db"
    # The tree is the audit's own `git archive` of the pinned R5 commit.
    result = subprocess.run([sys.executable, "-c", code, str(path), str(out)],
                            capture_output=True, text=True, cwd=tree, env=env, timeout=60)
    assert "/r5/xauusd" in subprocess.run(
        [sys.executable, "-c", "import xauusd.realtime.market_data.tick_journal as m; print(m.__file__)"],
        capture_output=True, text=True, cwd=tree, env=env).stdout
    # Characterization: the R5 replay has no marker check and exports the late batch.
    assert result.returncode == 0, result.stderr
    assert bounds(out) == (START + 75_000, START + 60_000)
