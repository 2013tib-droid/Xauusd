"""Q6 acceptance probes using temporary SQLite journals and empty synthetic pages."""

from contextlib import closing, contextmanager
import errno
import os
import sqlite3
from types import SimpleNamespace

import pytest

from xauusd.realtime.market_data import tick_journal
from xauusd.realtime.market_data.batch import Page


def _complete_count(path):
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        return db.execute("SELECT * FROM replay_complete").fetchall()


@pytest.fixture
def completed_output(tmp_path):
    source = tmp_path / "capture.sqlite3"
    output = tmp_path / "complete.sqlite3"
    origin = 1_800_000_000_000
    journal = tick_journal.TickJournal(source, ["Q6 synthetic", "TEST"], origin)
    try:
        for i in range(2):
            start = origin + i * 5_000
            page = Page(start, start + 5_000, start + 7_000, 0, ())
            journal.ingest((page,), page.retrieved_ms, journal.checkpoint())
            if i == 0:
                tick_journal.replay_ticks(source, output)
    finally:
        journal.close()
    assert _complete_count(output) == [(1, 1)]
    return source, output


def test_staged_file_flush_error_preserves_completed_output(completed_output, monkeypatch):
    source, output = completed_output
    previous = output.read_bytes()
    fsync = os.fsync
    calls = []

    def fail_on_staged_file(fd):
        staged, = output.parent.glob(".tick-replay-*/building.sqlite3")
        if os.path.samestat(os.fstat(fd), staged.stat()):
            calls.append(fd)
            raise OSError(errno.EIO, "injected staged-file flush failure")
        fsync(fd)

    monkeypatch.setattr(os, "fsync", fail_on_staged_file)
    with pytest.raises(OSError, match="injected staged-file flush failure"):
        tick_journal.replay_ticks(source, output, replace=True)
    assert len(calls) == 1
    assert output.read_bytes() == previous
    assert _complete_count(output) == [(1, 1)]
    assert not list(output.parent.glob(".tick-replay-*"))


def test_windows_guard_rechecks_destination_after_sqlite_closes(completed_output, monkeypatch):
    source, output = completed_output
    previous_path = output.with_name("previous.sqlite3")
    previous = output.read_bytes()
    replacement = b"independent destination"
    hold = tick_journal._held_for_replacement

    if os.name != "nt":
        # Exercise the Windows control flow on Linux with an ordinary descriptor.
        monkeypatch.setattr(tick_journal, "os", SimpleNamespace(
            name="nt", fstat=os.fstat, path=os.path,
        ))

        @contextmanager
        def hold(path):
            with path.open("rb") as handle:
                yield handle.fileno()

    @contextmanager
    def changed_destination(path):
        path.rename(previous_path)
        path.write_bytes(replacement)
        with hold(path) as fd:
            yield fd

    monkeypatch.setattr(tick_journal, "_held_for_replacement", changed_destination)
    with pytest.raises(FileExistsError, match="destination changed"):
        tick_journal.replay_ticks(source, output, replace=True)
    assert output.read_bytes() == replacement
    assert previous_path.read_bytes() == previous
    assert not list(output.parent.glob(".tick-replay-*"))


class CompletedOutputChanged(AssertionError):
    """A pre-existing completed output changed despite a reported I/O failure."""


@pytest.mark.skipif(os.name != "posix", reason="Windows has no directory fsync in this path")
# Q6-F1 remediasi (log v1.39): penanda xfail ketat dilepas karena probe kini lulus.
# Badan probe Codex tidak diubah. Status lulus ini BUKAN PASS independen: menunggu re-review Q6-F1.
def test_directory_flush_error_preserves_completed_output(completed_output, monkeypatch):
    source, output = completed_output
    previous = output.read_bytes()
    fsync = os.fsync
    directory = output.parent.stat()

    def fail_on_parent_directory(fd):
        if os.path.samestat(os.fstat(fd), directory):
            raise OSError(errno.EIO, "injected parent-directory flush failure")
        fsync(fd)

    monkeypatch.setattr(os, "fsync", fail_on_parent_directory)
    with pytest.raises(OSError, match="injected parent-directory flush failure"):
        tick_journal.replay_ticks(source, output, replace=True)
    assert not list(output.parent.glob(".tick-replay-*"))
    if output.read_bytes() != previous:
        assert _complete_count(output) == [(2, 2)]
        raise CompletedOutputChanged("completed destination was replaced before fsync failed")
    assert _complete_count(output) == [(1, 1)]
