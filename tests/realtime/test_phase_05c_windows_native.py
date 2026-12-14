"""Regresi Windows native (W-NAT) untuk Phase 05C, uji owner 9 Des 2026.

W-NAT-01: fsync harus jalan di Windows tanpa melemahkan durability.

Di Windows tes ini memakai ``os.fsync`` asli (FlushFileBuffers). Di POSIX,
fixture ``windows_fsync`` meniru aturan Windows: ``fsync`` pada descriptor
baca-saja gagal dengan EBADF. Dengan begitu CI Linux ikut menangkap regresi
yang sebelumnya hanya muncul di laptop owner.
"""

import errno
import os
import sqlite3
from contextlib import closing

import pytest

from xauusd import durable


@pytest.fixture
def windows_fsync(monkeypatch):
    """Tegakkan semantik FlushFileBuffers: descriptor wajib punya akses tulis."""
    calls = []
    if os.name == "nt":
        real = os.fsync

        def record(fd):
            calls.append(fd)
            return real(fd)
        monkeypatch.setattr(os, "fsync", record)
        return calls

    import fcntl
    real = os.fsync

    def strict(fd):
        calls.append(fd)
        mode = fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE
        import stat
        if mode == os.O_RDONLY and not stat.S_ISDIR(os.fstat(fd).st_mode):
            raise OSError(errno.EBADF, "Bad file descriptor (emulasi Windows)")
        return real(fd)
    monkeypatch.setattr(os, "fsync", strict)
    return calls


def test_emulation_reproduces_the_owner_failure(tmp_path, windows_fsync):
    """Pola lama (handle baca-saja) harus gagal di bawah aturan Windows."""
    path = tmp_path / "x.bin"
    path.write_bytes(b"abc")
    with pytest.raises(OSError) as caught:
        with path.open("rb") as handle:
            os.fsync(handle.fileno())
    assert caught.value.errno == errno.EBADF


def test_fsync_file_flushes_through_a_writable_handle(tmp_path, windows_fsync):
    path = tmp_path / "x.bin"
    path.write_bytes(b"abc")
    durable.fsync_file(path)
    assert len(windows_fsync) == 1
    assert path.read_bytes() == b"abc"


def test_fsync_file_does_not_modify_or_truncate(tmp_path):
    path = tmp_path / "x.bin"
    payload = os.urandom(4096)
    path.write_bytes(payload)
    before = os.stat(path)
    durable.fsync_file(path)
    assert path.read_bytes() == payload and os.stat(path).st_size == before.st_size


def test_fsync_file_failure_propagates(tmp_path, monkeypatch):
    """Fail-closed: kegagalan fsync tidak boleh ditelan."""
    path = tmp_path / "x.bin"
    path.write_bytes(b"abc")

    def disk_full(_):
        raise OSError(errno.ENOSPC, "disk full")
    monkeypatch.setattr(os, "fsync", disk_full)
    with pytest.raises(OSError) as caught:
        durable.fsync_file(path)
    assert caught.value.errno == errno.ENOSPC


def test_fsync_file_refuses_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        durable.fsync_file(tmp_path / "missing.bin")
    assert not (tmp_path / "missing.bin").exists()


def test_fsync_directory_posix_failure_propagates(tmp_path, monkeypatch):
    calls = []

    def fail(fd):
        calls.append(fd)
        raise OSError(errno.EIO, "injected")
    monkeypatch.setattr(os, "fsync", fail)
    if os.name == "posix":
        with pytest.raises(OSError):
            durable.fsync_directory(tmp_path)
        assert calls
    else:
        durable.fsync_directory(tmp_path)  # batasan residual yang terdokumentasi
        assert calls == []


@pytest.mark.xfail(strict=True, raises=OSError, reason=(
    "W-NAT-06: xauusd/data_pipeline/storage.py:46-47 memakai pola fsync baca-saja yang sama. "
    "Kode itu dipatok gerbang freeze low-storage (phase-02b-low-storage.yml) sehingga perbaikannya "
    "butuh keputusan audit/owner. strict=True: tes ini akan GAGAL begitu cacatnya diperbaiki, "
    "supaya penanda ini ikut dicabut."))
def test_atomic_storage_publishes_under_windows_fsync_rules(tmp_path, windows_fsync):
    storage = pytest.importorskip("xauusd.data_pipeline.storage",
                                  reason="pyarrow wajib dari requirements-data.txt")
    target = tmp_path / "out" / "data.json"
    with storage.atomic(target) as temp:
        temp.write_text("{}")
    assert target.read_text() == "{}" and windows_fsync


START = 1_800_000_000_000
BINDING = ["W-NAT fixture", "XAUUSD"]


def _tick_journal(tmp_path):
    from xauusd.realtime.market_data import tick_journal
    from xauusd.realtime.market_data.batch import Page
    journal = tick_journal.TickJournal(tmp_path / "capture.db", BINDING, START)
    observation = Page(START, START + 5000, START + 7000, 0, ())
    journal.ingest((observation,), observation.retrieved_ms, journal.checkpoint())
    return tick_journal, journal


def test_tick_replay_publishes_under_windows_fsync_rules(tmp_path, windows_fsync):
    """Reproduksi langsung tick_journal.py:842–843 (kelompok kegagalan native terbesar)."""
    tick_journal, journal = _tick_journal(tmp_path)
    journal.close()
    output = tmp_path / "published.db"
    tick_journal.replay_ticks(tmp_path / "capture.db", output)
    assert windows_fsync
    with closing(sqlite3.connect(output)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("SELECT count(*) FROM replay_complete").fetchone() == (1,)
    assert not list(tmp_path.glob(".tick-replay-*"))


def test_tick_replay_fsync_failure_publishes_nothing(tmp_path, monkeypatch):
    """Fail-closed: kalau fsync staged gagal, output tidak boleh muncul."""
    tick_journal, journal = _tick_journal(tmp_path)
    journal.close()

    def disk_full(_):
        raise OSError(errno.ENOSPC, "disk full")
    monkeypatch.setattr(durable, "fsync_file", disk_full)
    monkeypatch.setattr(tick_journal, "fsync_file", disk_full)
    output = tmp_path / "published.db"
    with pytest.raises(OSError):
        tick_journal.replay_ticks(tmp_path / "capture.db", output)
    assert not output.exists()
    assert not list(tmp_path.glob(".tick-replay-*"))


# ---------------------------------------------------------------------------
# W-NAT-02: replace=True di Windows (cacat laten di balik W-NAT-01)
# ---------------------------------------------------------------------------

def _published_pair(tmp_path):
    from xauusd.realtime.market_data.batch import Page
    tick_journal, journal = _tick_journal(tmp_path)
    source, output = tmp_path / "capture.db", tmp_path / "published.db"
    tick_journal.replay_ticks(source, output)
    observation = Page(START + 5000, START + 10_000, START + 12_000, 0, ())
    journal.ingest((observation,), observation.retrieved_ms, journal.checkpoint())
    journal.close()
    return tick_journal, source, output


def _completed(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT * FROM replay_complete").fetchall()


def test_replacement_publishes_new_snapshot(tmp_path):
    """Di main 0c36cda ini gagal di Windows dengan WinError 5."""
    tick_journal, source, output = _published_pair(tmp_path)
    before = _completed(output)
    tick_journal.replay_ticks(source, output, replace=True)
    after = _completed(output)
    assert after != before and after == [(2, 2)]
    assert not list(tmp_path.glob(".tick-replay-*"))


def test_replacement_with_open_reader_is_never_partial(tmp_path):
    """Pembaca yang masih membuka tujuan tidak pernah melihat file setengah jadi.

    Windows: penggantian ditolak (sharing violation) dan output lama utuh.
    POSIX: penggantian atomik; pembaca tetap memegang snapshot lama yang utuh.
    """
    tick_journal, source, output = _published_pair(tmp_path)
    before_bytes = output.read_bytes()
    with closing(sqlite3.connect(output)) as reader:
        assert reader.execute("SELECT * FROM replay_complete").fetchall() == [(1, 1)]
        if os.name == "nt":
            with pytest.raises(PermissionError):
                tick_journal.replay_ticks(source, output, replace=True)
            assert output.read_bytes() == before_bytes
        else:
            tick_journal.replay_ticks(source, output, replace=True)
            assert reader.execute("SELECT * FROM replay_complete").fetchall() == [(1, 1)]
        assert reader.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    # Begitu pembaca menutup koneksinya, penggantian harus berhasil di kedua OS;
    # ini memastikan penolakan di Windows memang karena pembaca, bukan karena
    # penggantian selalu gagal.
    tick_journal.replay_ticks(source, output, replace=True)
    assert _completed(output) == [(2, 2)]
    assert not list(tmp_path.glob(".tick-replay-*"))


@pytest.mark.parametrize("change", ["identity", "size", "mtime", "sidecar"])
def test_replacement_identity_guard_refuses_any_change(tmp_path, change):
    from xauusd.realtime.market_data import tick_journal
    first, second = tmp_path / "a.db", tmp_path / "b.db"
    first.write_bytes(b"x" * 64)
    second.write_bytes(b"x" * 64)
    original = first.stat()
    sidecars = (tmp_path / "a.db-wal",)
    tick_journal._verify_unchanged(original, first.stat(), sidecars)
    current = first.stat()
    if change == "identity":
        current = second.stat()
    elif change == "size":
        first.write_bytes(b"x" * 65)
        current = first.stat()
    elif change == "mtime":
        os.utime(first, ns=(original.st_atime_ns, original.st_mtime_ns + 1_000_000_000))
        current = first.stat()
    else:
        sidecars[0].write_bytes(b"")
    with pytest.raises(FileExistsError):
        tick_journal._verify_unchanged(original, current, sidecars)


# ---------------------------------------------------------------------------
# W-NAT-10: resolusi jam untuk batas BAWAH durasi di tes
# ---------------------------------------------------------------------------

def test_harness_lower_bound_clock_is_fine_grained():
    """Batas bawah durasi (>= 20 ms) di tes harus diukur dengan perf_counter.

    Python 3.12 di Windows: monotonic() ~15,6 ms (GetTickCount64), sehingga
    tunggu 25 ms bisa terbaca 16 ms (run 48373964821). perf_counter memakai
    QueryPerformanceCounter. Kalau asumsi ini pecah, tes batas bawah tidak sah.
    """
    import time
    assert time.get_clock_info("perf_counter").resolution <= 1e-3
    import threading
    path = None
    import tempfile
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "lock.db")
        held, release = threading.Event(), threading.Event()

        def holder():
            with closing(sqlite3.connect(path)) as db:
                db.execute("BEGIN IMMEDIATE")
                held.set()
                release.wait(5)
                time.sleep(.025)
                db.rollback()
        thread = threading.Thread(target=holder)
        thread.start()
        try:
            assert held.wait(5)
            with closing(sqlite3.connect(path, timeout=5)) as db:
                release.set()
                start = time.perf_counter()
                db.execute("BEGIN IMMEDIATE")
                assert time.perf_counter() - start >= .020
                db.rollback()
        finally:
            release.set()
            thread.join(5)
