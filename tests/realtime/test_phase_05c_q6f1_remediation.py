"""Q6-F1 remediasi: kontrak hasil publikasi replay saat flush direktori gagal.

Melengkapi probe independen Codex (``test_phase_05c_q6_independent.py``). Probe
Codex menyuntik EIO di SETIAP flush direktori, yang kini tertangkap flush
pra-publikasi. Tes di sini menyuntik kegagalan SESUDAH tujuan diganti/dibuat,
supaya jalur pemulihan (rollback) benar-benar dieksekusi, dan memeriksa bahwa
setiap kegagalan melaporkan keadaan akhir tujuan secara eksplisit.

Hanya journal SQLite sintetis di tmp_path; tidak ada data pasar.
"""

from contextlib import closing
import errno
import json
import os
import shutil
import sqlite3

import pytest

from xauusd.realtime.market_data import journal_rebuild as jr
from xauusd.realtime.market_data import tick_journal
from xauusd.realtime.market_data.batch import Page
from xauusd.realtime.market_data.tick_journal import ReplayPublicationError

posix_only = pytest.mark.skipif(os.name != "posix", reason="flush direktori hanya nyata di POSIX")


def complete(path):
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        return db.execute("SELECT * FROM replay_complete").fetchall()


def staging(parent):
    return list(parent.glob(".tick-replay-*"))


@pytest.fixture
def journals(tmp_path):
    """Source dengan dua input; ``output`` = replay lengkap setelah input pertama (1, 1)."""
    source = tmp_path / "capture.sqlite3"
    output = tmp_path / "complete.sqlite3"
    origin = 1_800_000_000_000
    journal = tick_journal.TickJournal(source, ["Q6F1 synthetic", "TEST"], origin)
    try:
        for i in range(2):
            start = origin + i * 5_000
            page = Page(start, start + 5_000, start + 7_000, 0, ())
            journal.ingest((page,), page.retrieved_ms, journal.checkpoint())
            if i == 0:
                tick_journal.replay_ticks(source, output)
    finally:
        journal.close()
    assert complete(output) == [(1, 1)]
    return source, output


def directory_flush_failing_at(monkeypatch, parent, failing_calls):
    """Suntik EIO pada fsync direktori ``parent`` ke-n (1-based), di level ``os.fsync``."""
    fsync = os.fsync
    directory = parent.stat()
    seen = []

    def fake(fd):
        if os.path.samestat(os.fstat(fd), directory):
            seen.append(fd)
            if len(seen) in failing_calls:
                raise OSError(errno.EIO, f"injected directory flush failure #{len(seen)}")
        fsync(fd)

    monkeypatch.setattr(os, "fsync", fake)
    return seen


@posix_only
def test_post_publication_flush_failure_rolls_back_replacement(journals, monkeypatch):
    source, output = journals
    previous = output.read_bytes()
    seen = directory_flush_failing_at(monkeypatch, output.parent, {2})
    with pytest.raises(ReplayPublicationError) as caught:
        tick_journal.replay_ticks(source, output, replace=True)
    error = caught.value
    assert error.outcome == ReplayPublicationError.ROLLED_BACK
    assert error.published is False and error.preserved is None
    assert error.errno == errno.EIO and "#2" in str(error)
    assert isinstance(error.__cause__, OSError) and error.__cause__.errno == errno.EIO
    assert len(seen) == 3  # pra-publikasi, sesudah publikasi (gagal), sesudah rollback
    assert output.read_bytes() == previous
    assert complete(output) == [(1, 1)]
    assert not staging(output.parent)


@posix_only
def test_rollback_flush_failure_is_reported_as_unsynced(journals, monkeypatch):
    source, output = journals
    previous = output.read_bytes()
    directory_flush_failing_at(monkeypatch, output.parent, {2, 3})
    with pytest.raises(ReplayPublicationError) as caught:
        tick_journal.replay_ticks(source, output, replace=True)
    error = caught.value
    assert error.outcome == ReplayPublicationError.ROLLED_BACK_UNSYNCED
    assert error.published is False
    assert "#2" in str(error) and "#3" in str(error)  # kedua kegagalan dilaporkan
    assert output.read_bytes() == previous
    assert not staging(output.parent)


@posix_only
def test_failed_rollback_keeps_previous_replay_and_says_so(journals, monkeypatch):
    source, output = journals
    previous = output.read_bytes()
    directory_flush_failing_at(monkeypatch, output.parent, {2})
    replace = os.replace
    calls = []

    def deny_second_replace(src, dst):
        calls.append(src)
        if len(calls) == 2:  # replace pertama = publikasi, kedua = rollback
            raise PermissionError(errno.EACCES, "injected rollback denial")
        replace(src, dst)

    monkeypatch.setattr(os, "replace", deny_second_replace)
    with pytest.raises(ReplayPublicationError) as caught:
        tick_journal.replay_ticks(source, output, replace=True)
    error = caught.value
    assert error.outcome == ReplayPublicationError.ROLLBACK_FAILED
    assert error.published is True
    assert complete(output) == [(2, 2)]
    assert error.preserved.read_bytes() == previous  # replay lama tidak dihapus
    assert staging(output.parent) == [error.preserved.parent]
    shutil.rmtree(error.preserved.parent)


@posix_only
def test_rollback_never_touches_a_destination_it_did_not_publish(journals, monkeypatch):
    source, output = journals
    stranger = b"bukan milik replay"
    sync = tick_journal._sync_directory
    count = []

    def swap_then_fail(path):
        count.append(path)
        if len(count) == 2:
            output.unlink()
            output.write_bytes(stranger)
            raise OSError(errno.EIO, "injected flush failure after third-party swap")
        sync(path)

    monkeypatch.setattr(tick_journal, "_sync_directory", swap_then_fail)
    with pytest.raises(ReplayPublicationError) as caught:
        tick_journal.replay_ticks(source, output, replace=True)
    assert caught.value.outcome == ReplayPublicationError.ROLLBACK_FAILED
    assert "changed before rollback" in str(caught.value)
    assert output.read_bytes() == stranger
    assert complete(caught.value.preserved) == [(1, 1)]
    shutil.rmtree(caught.value.preserved.parent)


@posix_only
def test_new_output_is_withdrawn_when_post_publication_flush_fails(journals, monkeypatch):
    source, output = journals
    fresh = output.with_name("fresh.sqlite3")
    directory_flush_failing_at(monkeypatch, output.parent, {2})
    with pytest.raises(ReplayPublicationError) as caught:
        tick_journal.replay_ticks(source, fresh)
    assert caught.value.outcome == ReplayPublicationError.ROLLED_BACK
    assert caught.value.preserved is None
    assert not fresh.exists()
    assert not staging(output.parent)


def test_pre_publication_flush_failure_is_a_plain_error_and_touches_nothing(journals, monkeypatch):
    source, output = journals
    previous = output.read_bytes()

    def fail(_):
        raise OSError(errno.EIO, "injected preflight failure")

    monkeypatch.setattr(tick_journal, "_sync_directory", fail)
    with pytest.raises(OSError, match="injected preflight failure") as caught:
        tick_journal.replay_ticks(source, output, replace=True)
    assert not isinstance(caught.value, ReplayPublicationError)
    assert output.read_bytes() == previous
    assert not staging(output.parent)


def test_staging_cleanup_failure_after_durable_publication_is_not_a_silent_success(journals, monkeypatch):
    source, output = journals
    rmtree = shutil.rmtree

    def deny(path, *args, **kwargs):
        raise PermissionError(errno.EACCES, "injected cleanup denial")

    monkeypatch.setattr(shutil, "rmtree", deny)
    with pytest.raises(ReplayPublicationError) as caught:
        tick_journal.replay_ticks(source, output, replace=True)
    monkeypatch.setattr(shutil, "rmtree", rmtree)
    assert caught.value.outcome == ReplayPublicationError.PUBLISHED_STAGING_LEFT
    assert caught.value.published is True
    assert complete(output) == [(2, 2)]
    assert staging(output.parent) == [caught.value.preserved]
    rmtree(caught.value.preserved)


@posix_only
def test_rebuild_uses_the_same_publication_contract(tmp_path, monkeypatch, capsys):
    from test_phase_05c_c4_rebuild import quarantine

    path, _ = quarantine(tmp_path, monkeypatch, "ack")
    output = tmp_path / "rebuild.db"
    directory_flush_failing_at(monkeypatch, tmp_path, {2})
    assert jr.main(["rebuild", "--source", str(path), "--output", str(output)]) == jr.EXIT_REFUSED
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "GAGAL_PUBLIKASI"
    assert report["outcome"] == ReplayPublicationError.ROLLED_BACK
    assert report["output_berisi_rebuild_baru"] is False
    assert not output.exists()
    assert not staging(tmp_path)
