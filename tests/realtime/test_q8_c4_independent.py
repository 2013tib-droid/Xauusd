"""Q8: review independen C4 ``journal_rebuild`` (offline, sintetis, Linux).

Probe awal ditulis oleh peninjau C4 independen. C9 mengaktifkan regresi
F1–F5 setelah remediasi (lihat ``reports/XAUUSD_Q8_C4_INDEPENDENT_REVIEW.md``).

Fixture di sini sengaja tidak memakai helper ``quarantine`` milik penulis: journal dibangun
langsung lewat ``TickJournal.ingest`` dengan tick sungguhan (3 tick/detik, candle M1 tersegel),
dan oracle-nya bukan ``replay_ticks``, melainkan (a) snapshot journal *live* tepat sebelum
BATCH yang dikarantina dan (b) OHLC yang dihitung ulang dari daftar tick masukan.
"""

from contextlib import closing
import errno
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from test_phase_05c_r3_iqa_delta import BINDING, START
from test_phase_05c_r5_2_storage import page, ticks_for
from xauusd.realtime.market_data import journal_rebuild as jr
from xauusd.realtime.market_data import tick_journal as tj
from xauusd.realtime.market_data.tick_journal import (
    CaptureAckFailed, CaptureDeadlineExpired, TickJournal, replay_ticks,
)

ROOT = Path(__file__).resolve().parents[2]
SECONDS = 185  # tiga menit penuh tersegel + sisa
DERIVED = ("state", "ticks", "candles", "quality", "corrections", "coverage_intervals",
           "coverage_reads", "clock_trust", "reconciliation")


# ---------------------------------------------------------------------------
# Fixture independen
# ---------------------------------------------------------------------------

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def folder_state(folder):
    """Nama, SHA-256 dan mtime semua berkas (rekursif), untuk bukti 'tidak disentuh'."""
    return {str(p.relative_to(folder)): (sha(p), p.stat().st_mtime_ns)
            for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def ro(path):
    return closing(sqlite3.connect(Path(path).as_uri() + "?mode=ro&immutable=1", uri=True))


def raw_inputs(path, where=""):
    """Baris input pada tingkat byte: tipe penyimpanan SQLite dan hex payload."""
    with ro(path) as db:
        return db.execute(
            "SELECT id, typeof(kind), kind, typeof(at_ms), at_ms, typeof(payload), hex(payload) "
            f"FROM inputs {where} ORDER BY id").fetchall()


def own_digest(rows):
    """Digest reviewer sendiri (bukan ``jr.inputs_digest``) atas baris byte-level."""
    return hashlib.sha256(repr(rows).encode()).hexdigest()


def derived(path):
    with ro(path) as db:
        return {t: db.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall() for t in DERIVED}


def markers(path):
    with ro(path) as db:
        return [r[0] for r in db.execute("SELECT input_id FROM capture_publication_pending ORDER BY 1")]


def build(path, seconds=SECONDS, *, binding=BINDING, busy_timeout=0.05):
    """Journal live dengan ``seconds`` BATCH bertick; dikembalikan dalam keadaan terbuka."""
    journal = TickJournal(path, binding, START, busy_timeout=busy_timeout)
    for i in range(seconds):
        low = START + i * 1000
        journal.ingest((page(low, low + 1000, low + 3000),), low + 3000, journal.checkpoint())
    return journal


def backup(journal, target):
    with closing(sqlite3.connect(target)) as copy:
        journal.db.backup(copy)


def quarantine(journal, path, how, second=SECONDS):
    """Karantina BATCH berikutnya lewat jalur nyata ``ingest(deadline_ns=...)``.

    ``overrun``: COMMIT selesai, lalu deadline terlihat lewat (CAPTURE_COMMIT_OVERRUN).
    ``ack``: COMMIT tepat waktu, transaksi ACK gagal karena lock pesaing (CAPTURE_ACK_FAILED).
    """
    low = START + second * 1000
    calls = [0]
    holders = []

    def timer():
        calls[0] += 1
        if how == "ack" and calls[0] == 4:  # sesudah COMMIT payload, sebelum ACK
            holder = sqlite3.connect(path, timeout=0, isolation_level=None)
            holder.execute("BEGIN IMMEDIATE")
            holders.append(holder)
        if how == "overrun" and calls[0] >= 4:
            return 10
        return 0

    expected = CaptureDeadlineExpired if how == "overrun" else CaptureAckFailed
    try:
        with pytest.raises(expected):
            journal.ingest((page(low, low + 1000, low + 3000),), low + 3000, journal.checkpoint(),
                           deadline_ns=5, timer_ns=timer)
    finally:
        for holder in holders:
            holder.close()
    reason = "CAPTURE_COMMIT_OVERRUN" if how == "overrun" else "CAPTURE_ACK_FAILED"
    journal.append("FAULT", low + 4000, {"reason": reason})
    return low


def expected_candles(seconds):
    """OHLC bid/ask M1 dihitung ulang dari daftar tick masukan, tanpa kode journal."""
    by_minute = {}
    for i in range(seconds):
        second = START + i * 1000
        for tick in ticks_for(second):
            by_minute.setdefault(tick.event_ms // 60_000 * 60_000, []).append(tick)
    result = {}
    for start, ticks in by_minute.items():
        ticks.sort(key=lambda t: t.event_ms)
        bids, asks = [t.bid for t in ticks], [t.ask for t in ticks]
        result[start] = ([bids[0], max(bids), min(bids), bids[-1]], [asks[0], max(asks), min(asks), asks[-1]])
    return result


@pytest.fixture
def quarantined(tmp_path):
    def make(how, name="capture.db"):
        path = tmp_path / name
        journal = build(path)
        live = tmp_path / f"live-before-{name}"
        backup(journal, live)
        low = quarantine(journal, path, how)
        journal.close()
        return path, live, low
    return make


# ---------------------------------------------------------------------------
# 1. Aturan potong prefix
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("how", ["overrun", "ack"])
def test_cutoff_drops_the_quarantined_batch_and_matches_the_live_journal(tmp_path, quarantined, how):
    path, live, low = quarantined(how)
    cutoff = SECONDS + 1
    assert markers(path) == [cutoff]
    # BATCH yang dikarantina memang ter-COMMIT di sumber (pada kasus ACK: tepat waktu).
    assert raw_inputs(path, f"WHERE id = {cutoff}")[0][2] == "BATCH"
    output = tmp_path / "rebuild.db"

    manifest = jr.rebuild_quarantined(path, output)

    # Byte demi byte: prefix id < marker, tidak lebih, tidak kurang (batas off-by-one).
    assert raw_inputs(output) == raw_inputs(path, f"WHERE id < {cutoff}")
    assert [r[0] for r in raw_inputs(output)] == list(range(1, cutoff))
    assert manifest["batas_input_id"] == cutoff
    assert [e["id"] for e in manifest["dikecualikan"]] == [cutoff, cutoff + 1]
    # Oracle 1 (independen dari mesin replay): state turunan = journal live sebelum BATCH itu.
    assert derived(output) == derived(live)
    # Oracle 2 (independen dari kode journal): tick dan candle dihitung ulang dari masukan.
    with ro(output) as db:
        events = {r[0] for r in db.execute("SELECT event_ms FROM ticks")}
        candles = {r[0]: (json.loads(r[1]), json.loads(r[2]))
                   for r in db.execute("SELECT start_ms, bid, ask FROM candles")}
    assert events == {t.event_ms for i in range(SECONDS) for t in ticks_for(START + i * 1000)}
    assert not events & {t.event_ms for t in ticks_for(low)}, "tick BATCH karantina bocor"
    full = expected_candles(SECONDS)
    assert candles and set(candles) <= set(full)
    for start, value in candles.items():
        assert value == full[start]


@pytest.fixture(scope="module")
def r52_workload(tmp_path_factory):
    """Workload R5.2 (payload legacy lalu kompak, RECOVERY bertick, gagal baca) + snapshot live
    tepat sebelum beberapa input. Marker dipasang sesudahnya pada journal yang sudah tertutup."""
    import test_phase_05c_r5_2_storage as r52
    root = tmp_path_factory.mktemp("q8_r52")
    path = root / "mixed.db"
    targets = (122, 184, 239)  # kompak pertama, RECOVERY beruntun, FAULT
    snapshots = {}
    real_store, real_append = tj.store_payload, TickJournal.append
    calls = [0]

    def switching(kind, payload):
        calls[0] += 1
        return (r52.legacy_store if calls[0] <= 120 else real_store)(kind, payload)

    def hooked(journal, *args, **kwargs):
        if not kwargs.get("_replay"):
            nxt = journal.db.execute("SELECT coalesce(max(id), 0) + 1 FROM inputs").fetchone()[0]
            if nxt in targets and nxt not in snapshots:
                snapshots[nxt] = root / f"live-before-{nxt}.db"
                backup(journal, snapshots[nxt])
        return real_append(journal, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tj, "store_payload", switching)
        patch.setattr(TickJournal, "append", hooked)
        r52.capture(path)
    assert set(snapshots) == set(targets)
    return path, snapshots


@pytest.mark.parametrize("cutoff", [122, 184, 239])
def test_rebuild_of_mixed_format_workload_matches_the_live_journal(tmp_path, r52_workload, cutoff):
    source, snapshots = r52_workload
    copy = tmp_path / "mixed.db"
    copy.write_bytes(source.read_bytes())
    flag_marker(copy, cutoff)
    with ro(copy) as db:
        assert db.execute("SELECT count(*) FROM ticks").fetchone()[0] > 0
        formats = {("pages_z" in p) for (p,) in db.execute(
            "SELECT payload FROM inputs WHERE kind IN ('BATCH','RECOVERY') AND id < ?", (cutoff,))}
    output = tmp_path / "rebuild.db"
    jr.rebuild_quarantined(copy, output)
    assert raw_inputs(output) == raw_inputs(copy, f"WHERE id < {cutoff}")  # teks legacy/kompak apa adanya
    assert derived(output) == derived(snapshots[cutoff])
    if cutoff > 122:
        assert formats == {True, False}


@pytest.fixture
def closed_with_ticks(tmp_path):
    path = tmp_path / "closed.db"
    build(path, 40).close()
    return path


def flag_marker(path, *ids):
    with closing(sqlite3.connect(path)) as db, db:
        for input_id in ids:
            db.execute("INSERT INTO capture_publication_pending VALUES (?)", (input_id,))


@pytest.mark.parametrize("cutoff", [2, 3, 20, 39, 40])
def test_cutoff_boundary_is_strictly_below_the_first_marker(tmp_path, closed_with_ticks, cutoff):
    flag_marker(closed_with_ticks, cutoff)
    output = tmp_path / "rebuild.db"
    manifest = jr.rebuild_quarantined(closed_with_ticks, output)
    kept = raw_inputs(closed_with_ticks, f"WHERE id < {cutoff}")
    assert raw_inputs(output) == kept
    assert len(kept) == cutoff - 1
    assert own_digest(raw_inputs(output)) == own_digest(kept)
    assert [e["id"] for e in manifest["dikecualikan"]] == list(range(cutoff, 41))
    assert manifest["dikecualikan"][0]["dikarantina"] is True


def test_many_markers_use_the_lowest_regardless_of_insertion_order(tmp_path, closed_with_ticks):
    flag_marker(closed_with_ticks, 33, 12, 25)  # urutan sisip sengaja acak
    manifest = jr.rebuild_quarantined(closed_with_ticks, tmp_path / "rebuild.db")
    assert manifest["batas_input_id"] == 12
    assert raw_inputs(tmp_path / "rebuild.db") == raw_inputs(closed_with_ticks, "WHERE id < 12")
    flagged = [e["id"] for e in manifest["dikecualikan"] if e["dikarantina"]]
    assert flagged == [12, 25, 33]


def test_second_real_marker_after_quarantine_keeps_the_first_cutoff(tmp_path, quarantined):
    path, _, low = quarantined("overrun")
    # FAULT boleh masuk sesudah karantina; ingest FAULT dengan deadline lewat = marker kedua.
    with closing(TickJournal(path, BINDING, START, busy_timeout=0.05)) as journal:
        with pytest.raises(CaptureDeadlineExpired):
            journal.append("FAULT", low + 5000, {"reason": "PROBE"}, deadline_ns=5,
                           timer_ns=iter([0, 0, 0, 10, 10]).__next__)
    assert markers(path) == [SECONDS + 1, SECONDS + 3]
    manifest = jr.rebuild_quarantined(path, tmp_path / "rebuild.db")
    assert manifest["batas_input_id"] == SECONDS + 1


def test_marker_on_the_first_input_publishes_nothing(tmp_path, closed_with_ticks):
    flag_marker(closed_with_ticks, 1)
    before = folder_state(tmp_path)
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(closed_with_ticks, tmp_path / "rebuild.db")
    assert caught.value.reason == "TIDAK_ADA_INPUT_SAH"
    assert folder_state(tmp_path) == before  # tanpa output, tanpa staging


def test_marker_beyond_the_last_input_is_refused(tmp_path, closed_with_ticks):
    flag_marker(closed_with_ticks, 41)
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(closed_with_ticks, tmp_path / "rebuild.db")
    assert caught.value.reason == "MARKER_TANPA_INPUT"
    assert not (tmp_path / "rebuild.db").exists()


def test_journal_without_marker_is_refused_even_with_gated_settings(tmp_path, closed_with_ticks):
    with closing(sqlite3.connect(closed_with_ticks)) as db, db:
        stored = json.loads(db.execute("SELECT value FROM settings").fetchone()[0])
        db.execute("UPDATE settings SET value=?", (json.dumps(dict(stored, publication_unconfirmed=True)),))
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(closed_with_ticks, tmp_path / "rebuild.db")
    assert caught.value.reason == "TIDAK_DIKARANTINA"


# ---------------------------------------------------------------------------
# 2. Sumber read-only
# ---------------------------------------------------------------------------

def test_clean_source_folder_is_byte_identical_and_gets_no_sidecars(tmp_path, quarantined):
    path, _, _ = quarantined("ack")
    source_dir = path.parent / "src"
    source_dir.mkdir()
    moved = source_dir / path.name
    path.rename(moved)
    before = folder_state(source_dir)
    jr.rebuild_quarantined(moved, tmp_path / "rebuild.db")
    assert folder_state(source_dir) == before
    assert markers(moved) == [SECONDS + 1]


def test_source_with_a_live_writer_keeps_db_and_wal_bytes(tmp_path):
    path = tmp_path / "capture.db"
    journal = build(path, 30)
    quarantine(journal, path, "overrun", second=30)
    journal.append("FAULT", START + 99_000, {"reason": "MASIH_HIDUP"})  # WAL berisi, writer terbuka
    try:
        assert Path(f"{path}-wal").stat().st_size > 0
        db_hash, wal_hash = sha(path), sha(f"{path}-wal")
        manifest = jr.rebuild_quarantined(path, tmp_path / "rebuild.db")
        assert (sha(path), sha(f"{path}-wal")) == (db_hash, wal_hash)
        # immutable=1 tidak melihat WAL; marker diperiksa lewat koneksi writer sendiri.
        assert journal.db.execute("SELECT input_id FROM capture_publication_pending").fetchall() == [(31,)]
        # Observasi Q8-F7: rebuild tidak menolak sumber yang masih dipegang writer; snapshot
        # konsisten tetap memotong di marker pertama, dan FAULT dari WAL ikut tercatat.
        assert manifest["batas_input_id"] == 31
        assert manifest["dikecualikan"][-1]["alasan_fault"] == "MASIH_HIDUP"
    finally:
        journal.close()


def test_crash_copy_source_keeps_db_and_wal_bytes(tmp_path):
    """Sumber sisa crash: db + WAL berisi, tanpa writer. Koneksi baca-saja tidak boleh
    men-checkpoint WAL ke db. Observasi Q8-F6: SQLite membuat ``-shm`` baru di folder sumber."""
    live_dir, crash = tmp_path / "live", tmp_path / "crash"
    live_dir.mkdir(), crash.mkdir()
    path = live_dir / "capture.db"
    journal = build(path, 30)
    quarantine(journal, path, "overrun", second=30)
    journal.append("FAULT", START + 99_000, {"reason": "HANYA_DI_WAL"})
    for suffix in ("", "-wal"):
        (crash / f"capture.db{suffix}").write_bytes(Path(f"{path}{suffix}").read_bytes())
    journal.close()
    source = crash / "capture.db"
    before = folder_state(crash)
    manifest = jr.rebuild_quarantined(source, tmp_path / "rebuild.db")
    after = folder_state(crash)
    assert {k: after[k] for k in before} == before
    assert set(after) - set(before) == {"capture.db-shm"}
    assert manifest["dikecualikan"][-1]["alasan_fault"] == "HANYA_DI_WAL"


def test_source_with_hot_rollback_journal_fails_closed_via_cli(tmp_path, quarantined, capsys):
    path, _, _ = quarantined("overrun")
    hot = Path(f"{path}-journal")
    hot.write_bytes(bytes.fromhex("d9d505f920a163d7") + b"\0" * 504)
    before = folder_state(tmp_path)
    code = jr.main(["rebuild", "--source", str(path), "--output", str(tmp_path / "rebuild.db")])
    assert code == jr.EXIT_REFUSED
    assert '"DITOLAK"' in capsys.readouterr().out
    assert folder_state(tmp_path) == before


# ---------------------------------------------------------------------------
# 3. Publikasi no-clobber dan kegagalan di tengah jalan
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("kind", ["file", "symlink", "directory"])
def test_existing_output_in_any_form_is_never_clobbered(tmp_path, quarantined, kind):
    path, _, _ = quarantined("overrun")
    output = tmp_path / "rebuild.db"
    target = tmp_path / "milik-owner.bin"
    if kind == "file":
        output.write_bytes(b"milik owner")
    elif kind == "symlink":
        target.write_bytes(b"milik owner")
        try:
            output.symlink_to(target)
        except OSError:  # Windows tanpa hak symlink: nama kedua untuk data owner lewat hard link
            os.link(target, output)
    else:
        output.mkdir()
    before = folder_state(tmp_path)
    with pytest.raises((jr.RebuildError, FileExistsError)):
        jr.rebuild_quarantined(path, output)
    assert folder_state(tmp_path) == before
    assert not target.exists() or target.read_bytes() == b"milik owner"
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tick-replay-")]


def _disk_full_on_tenth_replay(monkeypatch):
    append = TickJournal.append
    calls = [0]

    def full(journal, *args, **kwargs):
        if kwargs.get("_replay"):
            calls[0] += 1
            if calls[0] == 10:
                raise sqlite3.OperationalError("database or disk is full")
        return append(journal, *args, **kwargs)
    monkeypatch.setattr(TickJournal, "append", full)


def _raise(exc):
    def fail(*args, **kwargs):
        raise exc
    return fail


FAILURES = {
    "disk_full_mid_replay": _disk_full_on_tenth_replay,
    "integrity_check": lambda mp: mp.setattr(jr, "_integrity", _raise(sqlite3.DatabaseError("integrity"))),
    "fsync_staged": lambda mp: mp.setattr(jr, "fsync_file", _raise(OSError(errno.ENOSPC, "ENOSPC"))),
    "link_publish": lambda mp: mp.setattr(tj.os, "link", _raise(OSError(errno.ENOSPC, "ENOSPC"))),
}


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_failure_before_publication_leaves_no_output_and_no_staging(tmp_path, quarantined, monkeypatch,
                                                                     failure):
    path, _, _ = quarantined("overrun")
    source_hash = sha(path)
    FAILURES[failure](monkeypatch)
    output = tmp_path / "rebuild.db"
    with pytest.raises((sqlite3.DatabaseError, OSError, jr.RebuildError)):
        jr.rebuild_quarantined(path, output)
    assert not output.exists()
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tick-replay-")]
    assert sha(path) == source_hash


def test_publication_links_a_complete_artefact_and_rolls_back_on_posix_flush_failure(
    tmp_path, quarantined, monkeypatch,
):
    path, _, _ = quarantined("overrun")
    output = tmp_path / "rebuild.db"
    sync = tj._sync_directory
    published = []

    def check_link_then_sync(directory):
        if output.exists():
            with ro(output) as db:
                assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                assert db.execute("SELECT * FROM replay_complete").fetchall() == [(SECONDS, SECONDS)]
                assert db.execute("SELECT count(*) FROM rebuild_provenance").fetchone() == (1,)
            assert raw_inputs(output) == raw_inputs(path, f"WHERE id <= {SECONDS}")
            published.append(output)
            if os.name == "posix":
                raise OSError(errno.EIO, "post-link directory flush failed")
        sync(directory)

    monkeypatch.setattr(tj, "_sync_directory", check_link_then_sync)
    if os.name == "posix":
        with pytest.raises(tj.ReplayPublicationError) as caught:
            jr.rebuild_quarantined(path, output)
        assert caught.value.outcome == tj.ReplayPublicationError.ROLLED_BACK
        assert not caught.value.published
        assert not output.exists()
    else:
        jr.rebuild_quarantined(path, output)
        assert output.exists()
    assert published == [output]
    assert not list(tmp_path.glob(".tick-replay-*"))


def test_replay_that_silently_drops_the_last_kept_batch_is_not_published(tmp_path, quarantined, monkeypatch):
    path, _, _ = quarantined("ack")
    append = TickJournal.append

    def lossy(journal, kind, at_ms, *args, **kwargs):
        if kwargs.get("_replay") and kind == "BATCH" and at_ms == START + (SECONDS - 1) * 1000 + 3000:
            return None  # input terakhir sebelum marker hilang diam-diam
        return append(journal, kind, at_ms, *args, **kwargs)

    monkeypatch.setattr(TickJournal, "append", lossy)
    output = tmp_path / "rebuild.db"
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(path, output)
    assert caught.value.reason == "REPLAY_TIDAK_IDENTIK"
    assert not output.exists()
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tick-replay-")]


def test_replay_that_leaves_a_marker_is_not_published(tmp_path, quarantined, monkeypatch):
    path, _, _ = quarantined("overrun")
    append = TickJournal.append

    def marking(journal, *args, **kwargs):
        result = append(journal, *args, **kwargs)
        if kwargs.get("_replay") and journal.db.execute("SELECT max(id) FROM inputs").fetchone()[0] == SECONDS:
            with journal.db:
                journal.db.execute("INSERT INTO capture_publication_pending VALUES (?)", (SECONDS,))
        return result

    monkeypatch.setattr(TickJournal, "append", marking)
    output = tmp_path / "rebuild.db"
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(path, output)
    assert caught.value.reason == "REPLAY_MENINGGALKAN_MARKER"
    assert not output.exists()


def test_killed_process_leaves_no_output_only_a_private_staging_folder(tmp_path, quarantined):
    path, _, _ = quarantined("overrun")
    output = tmp_path / "out" / "rebuild.db"
    output.parent.mkdir()
    code = f"""
import os, sys
sys.path[:0] = [{str(ROOT)!r}]
from xauusd.realtime.market_data import journal_rebuild as jr
from xauusd.realtime.market_data.tick_journal import TickJournal
append, calls = TickJournal.append, [0]
def dying(journal, *args, **kwargs):
    calls[0] += 1
    if calls[0] == 50:
        os._exit(9)  # setara SIGKILL: tidak ada cleanup Python
    return append(journal, *args, **kwargs)
TickJournal.append = dying
jr.rebuild_quarantined({str(path)!r}, {str(output)!r})
"""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert result.returncode == 9
    assert not output.exists()
    leftovers = [p for p in output.parent.iterdir()]
    assert leftovers and all(p.is_dir() and p.name.startswith(".tick-replay-") for p in leftovers)
    # Sisa staging tidak terlihat sebagai artefak oleh inventaris (dan juga tidak dilaporkan).
    listed = jr.inventory(output.parent)
    assert listed["berkas"] == []
    # private_path menolak memakai sisa staging sebagai sumber.
    staged = next(leftovers[0].iterdir())
    with pytest.raises(ValueError, match="private"):
        jr.rebuild_quarantined(staged, tmp_path / "x.db")


def test_cli_reports_os_errors_as_refusal(tmp_path, quarantined, monkeypatch, capsys):
    path, _, _ = quarantined("overrun")
    monkeypatch.setattr(tj.os, "link", _raise(OSError(errno.ENOSPC, "No space left on device")))
    code = jr.main(["rebuild", "--source", str(path), "--output", str(tmp_path / "rebuild.db")])
    assert code == jr.EXIT_REFUSED
    assert '"DITOLAK"' in capsys.readouterr().out


def _stale_hot_journal(target):
    """Buat ``<target>-journal`` panas milik database lain (sisa crash), lalu hapus db-nya."""
    other = target.with_name("lain.db")
    with closing(sqlite3.connect(other)) as db:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("CREATE TABLE t (a)")
        db.executemany("INSERT INTO t VALUES (?)", [(i,) for i in range(5000)])
        db.commit()
    code = f"""
import os, shutil, sqlite3
db = sqlite3.connect({str(other)!r}, isolation_level=None)
db.execute('BEGIN'); db.execute('DELETE FROM t')
db.execute("INSERT INTO t SELECT randomblob(900) FROM (WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL "
           "SELECT i+1 FROM n WHERE i<2000) SELECT i FROM n)")
shutil.copy({str(other) + '-journal'!r}, {str(target) + '-journal'!r})
os._exit(0)
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=60)
    assert Path(f"{target}-journal").stat().st_size > 0


def test_stale_hot_journal_at_output_name_is_refused_or_harmless(tmp_path, quarantined):
    path, _, _ = quarantined("overrun")
    output = tmp_path / "out" / "rebuild.db"
    output.parent.mkdir()
    _stale_hot_journal(output)
    try:
        jr.rebuild_quarantined(path, output)
    except (jr.RebuildError, FileExistsError, sqlite3.OperationalError):
        return  # perilaku yang diharapkan: menolak menerbitkan di samping sidecar asing
    # Kalau terbit, membuka artefak secara normal tidak boleh merusaknya.
    with closing(sqlite3.connect(output)) as db:
        db.execute("SELECT count(*) FROM sqlite_master").fetchone()
    with ro(output) as db:
        assert db.execute("SELECT count(*) FROM inputs").fetchone() == (SECONDS,)


def test_output_sidecar_appearing_during_staging_refuses_publication(tmp_path, quarantined, monkeypatch):
    path, _, _ = quarantined("overrun")
    output = tmp_path / "rebuild.db"
    sidecar = Path(f"{output}-wal")
    flush = jr.fsync_file

    def flush_then_sidecar(staged):
        flush(staged)
        sidecar.touch(exist_ok=False)

    monkeypatch.setattr(jr, "fsync_file", flush_then_sidecar)
    with pytest.raises(sqlite3.OperationalError, match="Replay destination has SQLite sidecars"):
        jr.rebuild_quarantined(path, output)
    assert not output.exists()
    assert sidecar.is_file()
    assert not list(tmp_path.glob(".tick-replay-*"))


def test_output_sidecar_appearing_at_link_rolls_back_publication(tmp_path, monkeypatch):
    path = tmp_path / "source.db"
    build(path, 20).close()
    output = tmp_path / "replay.db"
    sidecar = Path(f"{output}-journal")
    link = os.link

    def link_with_foreign_sidecar(staged, target):
        assert target == output
        sidecar.write_bytes(b"foreign journal")
        return link(staged, target)

    monkeypatch.setattr(tj.os, "link", link_with_foreign_sidecar)
    with pytest.raises(tj.ReplayPublicationError) as caught:
        replay_ticks(path, output)
    assert caught.value.outcome == tj.ReplayPublicationError.ROLLED_BACK
    assert sidecar.read_bytes() == b"foreign journal"
    assert not output.exists()


# ---------------------------------------------------------------------------
# 4. Inventaris
# ---------------------------------------------------------------------------

def test_inventory_mixed_folder_is_byte_identical_and_deletes_nothing(tmp_path, quarantined):
    path, live, _ = quarantined("overrun")
    live.unlink()  # snapshot bantu milik tes ini, bukan bagian folder yang diinventaris
    jr.rebuild_quarantined(path, tmp_path / "rebuild.db")
    closed = tmp_path / "closed.db"
    build(closed, 20).close()
    replay_ticks(closed, tmp_path / "closed-replay.db")
    writer_path = tmp_path / "hidup.db"
    writer = build(writer_path, 5)  # writer terbuka, WAL berisi
    hot = tmp_path / "panas.db"
    build(hot, 3).close()
    Path(f"{hot}-journal").write_bytes(b"\0" * 512)
    before = folder_state(tmp_path)
    try:
        result = jr.inventory(tmp_path)
        assert folder_state(tmp_path) == before
    finally:
        writer.close()
    status = {r["nama"]: r for r in result["berkas"]}
    assert status["hidup.db"]["status"] == "MUNGKIN_AKTIF"
    assert status["panas.db"]["status"] == "MUNGKIN_AKTIF"
    assert set(status["hidup.db"]) == {"nama", "byte_db_wal_shm", "status", "saran"}  # tidak dibaca
    assert status["capture.db"]["status"] == "DIKARANTINA"
    assert status["capture.db"]["rebuild_tersedia"] is True
    # Artefak rebuild (prefix) tidak pernah membuat sesuatu 'TERCADANG'.
    assert status["closed.db"]["retensi"] == "TERCADANG"
    assert all(r.get("retensi") != "TERCADANG" for n, r in status.items() if n != "closed.db")
    assert result["penghapusan"] == jr.NO_DELETION


def test_rebuild_available_flag_follows_a_still_growing_quarantined_journal(tmp_path, quarantined):
    path, _, low = quarantined("overrun")
    jr.rebuild_quarantined(path, tmp_path / "rebuild.db")
    with closing(TickJournal(path, BINDING, START)) as journal:
        journal.append("FAULT", low + 9000, {"reason": "SESUDAH_REBUILD"})
    status = {r["nama"]: r for r in jr.inventory(tmp_path)["berkas"]}
    # Digest sumber di manifest adalah snapshot: input baru membuat tanda ini turun (konservatif).
    assert status["capture.db"]["rebuild_tersedia"] is False


@pytest.mark.parametrize("replayed", [False, True])
def test_inventory_never_opens_a_journal_held_by_a_writer(tmp_path, replayed):
    path = tmp_path / "pilot.db"
    build(path, 20).close()
    if replayed:
        replay_ticks(path, tmp_path / "pilot-replay.db")
    writer = TickJournal(path, BINDING, START)  # collector yang baru (re)start, belum append
    try:
        assert Path(f"{path}-wal").exists() and Path(f"{path}-wal").stat().st_size == 0
        status = {r["nama"]: r for r in jr.inventory(tmp_path)["berkas"]}
        # Writer itu kini bisa menulis input baru; artefak replay lama tidak lagi mencadangkannya.
        writer.append("FAULT", START + 60 * 60_000, {"reason": "INPUT_BARU"})
    finally:
        writer.close()
    assert status["pilot.db"]["status"] == "MUNGKIN_AKTIF"
    assert "input" not in status["pilot.db"]


@pytest.mark.parametrize("operation", ["inventory", "replay"])
def test_writer_start_during_immutable_read_is_detected(tmp_path, monkeypatch, operation):
    source = tmp_path / "source.db"
    build(source, 20).close()
    replay_ticks(source, tmp_path / "previous.db")
    output = tmp_path / "raced.db"
    immutable_uri = source.as_uri() + "?mode=ro&immutable=1"
    connect = sqlite3.connect
    writers = []

    def start_writer_before_immutable_open(database, *args, **kwargs):
        if database == immutable_uri and not writers:
            writer = TickJournal(source, BINDING, START)
            writers.append(writer)
            writer.append("FAULT", START + 60 * 60_000, {"reason": "WRITER_RESTARTED"})
        return connect(database, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", start_writer_before_immutable_open)
    try:
        if operation == "inventory":
            status = {r["nama"]: r for r in jr.inventory(tmp_path)["berkas"]}
            assert status["source.db"]["status"] == "MUNGKIN_AKTIF"
            assert "retensi" not in status["source.db"]
        else:
            with pytest.raises(sqlite3.OperationalError, match="Replay source changed"):
                replay_ticks(source, output)
            assert not output.exists()
        assert len(writers) == 1
    finally:
        for writer in writers:
            writer.close()


def _corrupt_table_root(path, table):
    os.chmod(path, 0o600)
    with ro(path) as db:
        size = db.execute("PRAGMA page_size").fetchone()[0]
        root = db.execute("SELECT rootpage FROM sqlite_master WHERE name=?", (table,)).fetchone()[0]
    data = bytearray(Path(path).read_bytes())
    data[(root - 1) * size:root * size] = b"\xff" * size
    Path(path).write_bytes(bytes(data))


def test_corrupt_replay_artefact_does_not_count_as_backup(tmp_path):
    closed = tmp_path / "closed.db"
    build(closed, 20).close()
    artefact = tmp_path / "closed-replay.db"
    replay_ticks(closed, artefact)
    assert next(r for r in jr.inventory(tmp_path)["berkas"] if r["nama"] == closed.name)["retensi"] == "TERCADANG"
    _corrupt_table_root(artefact, "coverage_intervals")
    with ro(artefact) as db, pytest.raises(sqlite3.DatabaseError):
        db.execute("PRAGMA integrity_check").fetchall()
    status = {r["nama"]: r for r in jr.inventory(tmp_path)["berkas"]}
    assert status["closed.db"]["retensi"] == "BELUM_TERCADANG"
    assert status["closed-replay.db"]["status"] == "BUKAN_JOURNAL"


def test_backup_label_requires_identical_settings(tmp_path):
    other = list(BINDING)
    other[1] = 4242  # akun lain, input identik
    build(tmp_path / "a.db", 20).close()
    build(tmp_path / "b.db", 20, binding=other).close()
    assert raw_inputs(tmp_path / "a.db") == raw_inputs(tmp_path / "b.db")
    replay_ticks(tmp_path / "a.db", tmp_path / "a-replay.db")
    status = {r["nama"]: r for r in jr.inventory(tmp_path)["berkas"]}
    assert status["a.db"]["retensi"] == "TERCADANG"
    assert status["b.db"]["retensi"] == "BELUM_TERCADANG"
    assert all("_settings" not in record for record in status.values())


def test_inventory_report_cannot_overwrite_a_journal(tmp_path, capsys):
    source = tmp_path / "closed.db"
    build(source, 20).close()
    before = sha(source)
    code = jr.main(["inventaris", "--folder", str(tmp_path), "--json", str(source)])
    assert code == jr.EXIT_REFUSED
    assert json.loads(capsys.readouterr().out)["status"] == "GAGAL_MENULIS_LAPORAN"
    assert sha(source) == before
