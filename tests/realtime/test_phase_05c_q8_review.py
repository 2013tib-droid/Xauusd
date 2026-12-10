"""Q8 (review kedua, Q8B) — review independen C4 `journal_rebuild` (log v1.32, PHASE_05C_C4_REBUILD_RETENSI.md §1–3).

Semua journal di sini sintetis dan sekali pakai. Tidak ada broker, MT5, jaringan, harga nyata, atau order.
Laporan: reports/XAUUSD_Q8B_C4_SECOND_REVIEW.md.

Isi:
- Kontrol independen atas klaim C4 (lolos sekarang): aturan potong prefix diuji terhadap state *live*
  collector tepat sebelum BATCH yang dikarantina (bukan replay-nya), cutoff = marker pertama walau ada
  marker lain, karantina di input pertama ditolak, celah id ditolak, sumber tidak berubah, publikasi
  tidak menimpa walau tujuan muncul di tengah jalan, dan inventaris tidak pernah memanggil SQLite untuk
  journal dengan `-wal` berisi atau `-journal`.
- Temuan Q8B-F1..F3, dikunci sebagai xfail ketat sampai diperbaiki (tugas terpisah, bukan oleh peninjau).
"""

from contextlib import closing, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3

import pytest

from qa.phase_05c_r5.test_independent import last_fault, virtual
from test_phase_05c_r3_iqa_delta import BINDING, START
from xauusd.realtime.market_data import journal_rebuild as jr
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks

DERIVED = ("state", "ticks", "candles", "quality", "corrections", "coverage_intervals",
           "coverage_reads", "clock_trust", "reconciliation")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ro(path, sql):
    with closing(sqlite3.connect(Path(path).as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        return db.execute(sql).fetchall()


def derived(path):
    return {table: ro(path, f"SELECT * FROM {table} ORDER BY 1, 2") for table in DERIVED}


def inputs(path, where=""):
    return ro(path, f"SELECT id, kind, at_ms, payload FROM inputs {where} ORDER BY id")


def small_quarantine(path, *, legacy=False):
    """Journal kecil yang dibangun langsung: deadline lewat sesudah COMMIT input ke-3, lalu FAULT."""
    with closing(TickJournal(path, BINDING, START)) as journal:
        journal.append("RECONNECT", START + 1000, None)
        journal.append("FAULT", START + 2000, {"reason": "Q8_SEBELUM"})
        ticks = iter([0, 0, 0, 10**12])
        with pytest.raises(Exception, match="CAPTURE_COMMIT_OVERRUN"):
            journal.append("RECONNECT", START + 3000, None, deadline_ns=10**9, timer_ns=lambda: next(ticks))
        journal.append("FAULT", START + 4000, {"reason": "CAPTURE_COMMIT_OVERRUN"})
    if legacy:  # bentuk karantina R5.1/R5.2: settings tanpa kunci gerbang R51-IQA-02
        with closing(sqlite3.connect(path)) as db, db:
            stored = json.loads(db.execute("SELECT value FROM settings").fetchone()[0])
            stored.pop("publication_unconfirmed")
            db.execute("UPDATE settings SET value=?", (json.dumps(stored),))
    assert ro(path, "SELECT input_id FROM capture_publication_pending") == [(3,)]
    return path


# ---------------------------------------------------------------------------
# Kontrol independen (harus lolos)
# ---------------------------------------------------------------------------

def test_q8_prefix_sama_dengan_state_live_sebelum_batch_ketiga_dikarantina(tmp_path, monkeypatch):
    """Oracle berbeda dari tes C4: state turunan yang dibangun collector sendiri (bukan replay)."""
    path, live = tmp_path / "capture.db", tmp_path / "live.db"
    sim, _, run = virtual(path, seed=41, polls=4)
    append, count = TickJournal.append, [0]

    def traced(journal, kind, *args, **kwargs):
        if kind == "BATCH":
            count[0] += 1
            if count[0] == 3:
                with closing(sqlite3.connect(live)) as copy:
                    journal.db.backup(copy)

                def trace(sql):
                    if sql == "COMMIT":
                        journal.db.set_trace_callback(None)
                        sim.elapse(1.5)
                journal.db.set_trace_callback(trace)
        return append(journal, kind, *args, **kwargs)

    monkeypatch.setattr(TickJournal, "append", traced)
    assert run() is False
    monkeypatch.setattr(TickJournal, "append", append)
    assert last_fault(path) == [("CAPTURE_COMMIT_OVERRUN",)]
    cutoff = ro(path, "SELECT input_id FROM capture_publication_pending")[0][0]
    assert ro(live, "SELECT count(*), max(id) FROM inputs") == [(cutoff - 1, cutoff - 1)]

    manifest = jr.rebuild_quarantined(path, tmp_path / "rebuild.db")

    assert inputs(tmp_path / "rebuild.db") == inputs(live)
    assert derived(tmp_path / "rebuild.db") == derived(live)
    assert manifest["batas_input_id"] == cutoff
    assert manifest["dipertahankan"]["jumlah"] == cutoff - 1
    assert [row["id"] for row in manifest["dikecualikan"]] == [
        row[0] for row in inputs(path, f"WHERE id >= {cutoff}")]
    assert all(row["kind"] == "FAULT" for row in manifest["dikecualikan"][1:])


@pytest.mark.parametrize("legacy", [False, True], ids=["bergerbang", "legacy_r51"])
def test_q8_cutoff_marker_pertama_dan_sumber_tidak_berubah(tmp_path, legacy):
    path = small_quarantine(tmp_path / "capture.db", legacy=legacy)
    with closing(sqlite3.connect(path)) as db, db:  # marker kedua yang lebih belakang (paksa)
        db.execute("INSERT INTO capture_publication_pending VALUES (4)")
    files = {p.name: sha(p) for p in tmp_path.iterdir()}

    manifest = jr.rebuild_quarantined(path, tmp_path / "rebuild.db")

    assert {p.name: sha(p) for p in tmp_path.iterdir() if p.name != "rebuild.db"} == files
    assert manifest["batas_input_id"] == 3
    assert manifest["sumber"]["settings_bergerbang_r51_iqa_02"] is (not legacy)
    assert inputs(tmp_path / "rebuild.db") == inputs(path, "WHERE id < 3")
    assert [(r["id"], r["dikarantina"]) for r in manifest["dikecualikan"]] == [(3, True), (4, True)]
    assert ro(tmp_path / "rebuild.db", "SELECT count(*) FROM capture_publication_pending") == [(0,)]
    with pytest.raises(ValueError, match="CAPTURE_PUBLICATION_UNCONFIRMED"):
        replay_ticks(path, tmp_path / "masih-ditolak.db")


def test_q8_karantina_di_input_pertama_dan_celah_id_ditolak(tmp_path):
    first = tmp_path / "first.db"
    with closing(TickJournal(first, BINDING, START)) as journal:
        ticks = iter([0, 0, 0, 10**12])
        with pytest.raises(Exception, match="CAPTURE_COMMIT_OVERRUN"):
            journal.append("RECONNECT", START + 1000, None, deadline_ns=10**9, timer_ns=lambda: next(ticks))
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(first, tmp_path / "out1.db")
    assert caught.value.reason == "TIDAK_ADA_INPUT_SAH"

    gap = small_quarantine(tmp_path / "gap.db")
    with closing(sqlite3.connect(gap)) as db, db:
        db.execute("DELETE FROM inputs WHERE id=1")
    with pytest.raises(jr.RebuildError) as caught:
        jr.rebuild_quarantined(gap, tmp_path / "out2.db")
    assert caught.value.reason == "ID_INPUT_TIDAK_BERURUTAN"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["first.db", "gap.db"]


def test_q8_tujuan_yang_muncul_di_tengah_jalan_tidak_ditimpa(tmp_path, monkeypatch):
    path = small_quarantine(tmp_path / "capture.db")
    output = tmp_path / "rebuild.db"
    real = jr._publish_replay

    def racing(staged, target, replace):
        target.write_bytes(b"milik owner")  # muncul sesudah cek OUTPUT_SUDAH_ADA
        return real(staged, target, replace)

    monkeypatch.setattr(jr, "_publish_replay", racing)
    with pytest.raises(FileExistsError):
        jr.rebuild_quarantined(path, output)
    assert output.read_bytes() == b"milik owner"
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".tick-replay-")]


def test_q8_inventaris_tidak_memanggil_sqlite_untuk_wal_berisi_atau_journal(tmp_path, monkeypatch):
    for name in ("busy.db", "hot.db", "closed.db"):
        small_quarantine(tmp_path / name)
    (tmp_path / "busy.db-wal").write_bytes(b"frame WAL")
    (tmp_path / "hot.db-journal").write_bytes(b"")  # kosong pun dianggap mungkin aktif
    opened, connect = [], sqlite3.connect

    def spy(target, *args, **kwargs):
        opened.append(str(target))
        return connect(target, *args, **kwargs)

    monkeypatch.setattr(jr.sqlite3, "connect", spy)
    status = {r["nama"]: r["status"] for r in jr.inventory(tmp_path)["berkas"]}
    assert status == {"busy.db": "MUNGKIN_AKTIF", "hot.db": "MUNGKIN_AKTIF", "closed.db": "DIKARANTINA"}
    assert not [p for p in opened if "busy.db" in p or "hot.db" in p]
    assert all("immutable=1" in p for p in opened)


# ---------------------------------------------------------------------------
# Q8B-F1 (MEDIUM): publikasi hanya memeriksa nama berkas utama, bukan sidecar SQLite-nya
# ---------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="Q8B-F1: -wal basi dari database lain di nama output tidak ditolak; "
                   "artefak terbit lalu isinya diganti WAL asing saat pertama dibuka")
def test_q8b_f1_sidecar_basi_di_nama_output_ditolak(tmp_path):
    path = small_quarantine(tmp_path / "capture.db")
    output = tmp_path / "rebuild.db"
    other = tmp_path / "lain.db"
    with closing(sqlite3.connect(other)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA wal_autocheckpoint=0")
        db.execute("CREATE TABLE asing (x)")
        db.executemany("INSERT INTO asing VALUES (?)", [(i,) for i in range(500)])
        db.commit()
        Path(f"{other}-wal").replace(Path(f"{output}-wal"))
    other.unlink()
    Path(f"{other}-shm").unlink(missing_ok=True)

    try:
        jr.rebuild_quarantined(path, output)
    except jr.RebuildError:
        return
    # Kalau tetap terbit, isinya harus tetap artefak rebuild sesudah dibuka biasa.
    with closing(sqlite3.connect(output)) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"inputs", "replay_complete", "rebuild_provenance"} <= tables


@pytest.mark.xfail(strict=True, reason="Q8B-F1: output bernama sidecar sumber (-journal/-wal) diterima; "
                   "sumber lalu terbaca MUNGKIN_AKTIF, rebuild berikutnya gagal, dan artefak hilang "
                   "saat sumber dibuka baca-tulis")
@pytest.mark.parametrize("suffix", ["-journal", "-wal"])
def test_q8b_f1_output_bernama_sidecar_sumber_ditolak(tmp_path, suffix):
    path = small_quarantine(tmp_path / "capture.db")
    output = Path(f"{path}{suffix}")
    with pytest.raises(jr.RebuildError):
        jr.rebuild_quarantined(path, output)
    assert not output.exists()


# ---------------------------------------------------------------------------
# Q8B-F2 (LOW): "mungkin aktif" hanya dilihat dari isi -wal/-journal di samping nama berkas
# ---------------------------------------------------------------------------

def _closed_with_replay(folder):
    closed = folder / "capture.db"
    _, _, run = virtual(closed, seed=37, polls=2)
    assert run() is None
    replay_ticks(closed, folder / "capture-replay.db")
    for suffix in ("-wal", "-shm"):
        Path(f"{closed}{suffix}").unlink(missing_ok=True)
    return closed


@pytest.mark.xfail(strict=True, reason="Q8B-F2: writer yang sedang membuka journal (WAL 0 B + -shm, sebelum "
                   "tulisan pertama) dibuka immutable dan dilabeli JOURNAL_TERTUTUP/TERCADANG")
def test_q8b_f2_writer_terbuka_tanpa_tulisan_tetap_mungkin_aktif(tmp_path):
    closed = _closed_with_replay(tmp_path)
    config = json.loads(ro(closed, "SELECT value FROM settings")[0][0])
    with closing(TickJournal(closed, **config)):  # collector melanjutkan journal yang sama
        assert Path(f"{closed}-wal").stat().st_size == 0
        record = {r["nama"]: r for r in jr.inventory(tmp_path)["berkas"]}["capture.db"]
    assert record["status"] == "MUNGKIN_AKTIF"
    assert "retensi" not in record


@pytest.mark.skipif(os.name == "nt", reason="symlink butuh hak khusus di Windows")
@pytest.mark.xfail(strict=True, reason="Q8B-F2: symlink di folder inventaris diperiksa sidecar-nya di jalur "
                   "link, bukan di berkas target; journal aktif di target tetap dibuka")
def test_q8b_f2_symlink_ke_journal_aktif_tidak_dibuka(tmp_path):
    target_dir, folder = tmp_path / "lain", tmp_path / "pilot"
    target_dir.mkdir()
    folder.mkdir()
    live = target_dir / "live.db"
    with closing(TickJournal(live, BINDING, START)) as journal:
        journal.append("RECONNECT", START + 1000, None)
        assert Path(f"{live}-wal").stat().st_size > 0
        (folder / "live.db").symlink_to(live)
        record = jr.inventory(folder)["berkas"][0]
    assert record["status"] == "MUNGKIN_AKTIF"


# ---------------------------------------------------------------------------
# Q8B-F3 (LOW): kontrak CLI (exit 0/1/2 + JSON) bocor menjadi traceback
# ---------------------------------------------------------------------------

@pytest.mark.xfail(strict=True, reason="Q8B-F3: satu rebuild_provenance rusak membuat seluruh inventaris "
                   "berhenti dengan TypeError, bukan JSON DITOLAK/status per berkas")
def test_q8b_f3_inventaris_tahan_provenance_rusak(tmp_path):
    path = small_quarantine(tmp_path / "capture.db")
    jr.rebuild_quarantined(path, tmp_path / "rebuild.db")
    with closing(sqlite3.connect(tmp_path / "rebuild.db")) as db, db:
        db.execute("DELETE FROM rebuild_provenance")
    with redirect_stdout(io.StringIO()):
        code = jr.main(["inventaris", "--folder", str(tmp_path)])
    assert code in (jr.EXIT_OK, jr.EXIT_REFUSED)


@pytest.mark.xfail(strict=True, reason="Q8B-F3: FileExistsError dari os.link (tujuan muncul sesudah cek) "
                   "tidak ditangkap CLI; keluar lewat traceback tanpa JSON DITOLAK")
def test_q8b_f3_cli_balapan_tujuan_exit_ditolak(tmp_path, monkeypatch):
    path = small_quarantine(tmp_path / "capture.db")
    output = tmp_path / "rebuild.db"
    real = jr._publish_replay

    def racing(staged, target, replace):
        target.write_bytes(b"milik owner")
        return real(staged, target, replace)

    monkeypatch.setattr(jr, "_publish_replay", racing)
    out = io.StringIO()
    with redirect_stdout(out):
        code = jr.main(["rebuild", "--source", str(path), "--output", str(output)])
    assert code == jr.EXIT_REFUSED
    assert json.loads(out.getvalue())["status"] == "DITOLAK"
    assert output.read_bytes() == b"milik owner"
