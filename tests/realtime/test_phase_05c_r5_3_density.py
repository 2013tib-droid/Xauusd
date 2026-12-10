"""R5.3: alat ukur kepadatan tick offline (``tick_density``) terhadap journal collector.

Semua journal di sini SINTETIS: dibangkitkan oleh kode collector/journal yang ada
(``TickJournal.ingest``, ``collect_synthetic``, jalur pilot dengan provider UTC palsu),
tanpa broker, tanpa MT5, tanpa jaringan. Angka harapan dihitung tangan.
"""

import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pytest

from test_phase_05c_r5_2_clock import Reference, drifting, observation
from test_phase_05c_r5_2_integration import run as run_pilot
from test_phase_05c_r5_2_storage import capture
from xauusd.realtime.market_data import tick_density
from xauusd.realtime.market_data.batch import Page, Tick
from xauusd.realtime.market_data.storage_limits import (
    journal_sizes, measured_bytes_per_poll, open_readonly, recommend_limits,
)
from xauusd.realtime.market_data.tick_density import (
    EXIT_EMPTY, EXIT_INVALID, EXIT_OK, LABEL_JOURNAL, LABEL_SYNTHETIC, DensityError, measure, percentile,
)
from xauusd.realtime.market_data.tick_journal import CaptureAckFailed, TickJournal, encode

ROOT = Path(__file__).resolve().parents[2]
BINDING = ["DEMO LIVE", 7001, "uji-densitas-server", {"symbol": "XAUUSD", "tick_size": 0.01}]
# 17:59:00Z; jendela 120 detik melintasi batas jam 18:00:00Z.
T0 = 1_900_000_740_000

# (offset ms dari T0, multiplicity)
HAND_TICKS = [
    (0, 1), (100, 1), (200, 1), (300, 1),  # detik 0: 4 tick
    (10_500, 1),                           # detik 10: 1 tick
    (59_000, 1), (59_999, 1),              # detik 59: 2 tick
    (60_000, 2),                           # detik 60: 1 baris, multiplicity 2
    (90_000, 1), (90_001, 1), (90_002, 1),  # detik 90: 3 tick
]


def hand_journal(path, ticks=HAND_TICKS):
    rows = tuple((Tick(T0 + offset, 2650.10, 2650.35, 0.0, 0, 6, 0.0), count) for offset, count in ticks)
    with closing(TickJournal(path, BINDING, T0)) as journal:
        journal.ingest((Page(T0, T0 + 120_000, T0 + 121_000, 0, rows),), T0 + 121_000, journal.checkpoint())
    return path


def listing(path):
    return sorted(p.name for p in path.parent.iterdir())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def collector_journal(tmp_path_factory):
    # Collector operasional sintetis R5.2: 3 tick tiap detik di offset 13, 411, 802 ms.
    return capture(tmp_path_factory.mktemp("r5_3") / "collector.db")


@pytest.fixture
def copy(collector_journal, tmp_path):
    target = tmp_path / "salinan.db"
    shutil.copyfile(collector_journal, target)
    return target


# ---------------------------------------------------------------- persentil


def test_percentile_is_nearest_rank():
    values = list(range(1, 101))
    assert [percentile(values, p) for p in (50, 95, 99, 100)] == [50, 95, 99, 100]
    assert [percentile([7, 5], p) for p in (50, 95, 99)] == [5, 7, 7]
    assert percentile([0] * 115 + [1, 2, 2, 3, 4], 99) == 3
    assert percentile([9], 50) == 9


# ---------------------------------------------------------------- hitungan tangan


def test_hand_counted_density_across_an_hour_boundary(tmp_path):
    report = measure(hand_journal(tmp_path / "tangan.db"))
    assert report["status"] == "OK" and report["label"] == LABEL_SYNTHETIC
    assert report["jendela"] == {"mulai_utc": "2030-03-17T17:59:00.000Z", "akhir_utc": "2030-03-17T18:01:00.000Z",
                                 "detik": 120, "menit_penuh": 2}
    # 4 + 1 + 2 + 2 + 3 = 12 tick; 11 baris unik karena satu baris bermultiplicity 2.
    assert report["tick"] == {"total": 12, "baris_unik": 11, "duplikat_ms_sama": 1, "per_detik_jendela": 0.1}
    # Per detik: 115 detik nol lalu 1, 2, 2, 3, 4. Rank p50 = 60, p95 = 114, p99 = 119.
    assert report["tick_per_detik"] == {"n": 120, "total": 12, "rata_rata": 0.1,
                                        "median": 0, "p95": 0, "p99": 3, "max": 4}
    # Per menit: [7, 5].
    assert report["tick_per_menit"] == {"n": 2, "total": 12, "rata_rata": 6.0,
                                        "median": 5, "p95": 7, "p99": 7, "max": 7}
    first, second = report["per_jam_utc"]
    assert first["jam_utc"] == "2030-03-17T17:00Z" and second["jam_utc"] == "2030-03-17T18:00Z"
    # Jam 17: 57 nol + [1, 2, 4]; p99 rank 60 = 4. Jam 18: 58 nol + [2, 3]; p99 rank 60 = 3.
    assert (first["detik_teramati"], first["menit_penuh"], first["tick"]) == (60, 1, 7)
    assert first["tick_per_detik"] == {"n": 60, "total": 7, "rata_rata": 0.117,
                                       "median": 0, "p95": 0, "p99": 4, "max": 4}
    assert first["tick_per_menit"]["max"] == first["tick_per_menit"]["median"] == 7
    assert (second["detik_teramati"], second["menit_penuh"], second["tick"]) == (60, 1, 5)
    assert second["tick_per_detik"] == {"n": 60, "total": 5, "rata_rata": 0.083,
                                        "median": 0, "p95": 0, "p99": 3, "max": 3}
    assert second["tick_per_menit"]["median"] == 5
    gaps = report["celah_antar_tick"]
    assert [g["ms"] for g in gaps["terpanjang"]] == [48_500, 30_000, 10_200, 999, 100]
    assert gaps["terpanjang"][0] == {"ms": 48_500, "dari": "2030-03-17T17:59:10.500Z",
                                     "sampai": "2030-03-17T17:59:59.000Z"}
    assert gaps["terpanjang"][4]["dari"] == "2030-03-17T17:59:00.000Z"  # seri 100 ms: yang paling awal
    assert (gaps["celah_awal_jendela_ms"], gaps["celah_akhir_jendela_ms"]) == (0, 29_998)


def test_hand_counted_storage_and_projection(tmp_path):
    path = hand_journal(tmp_path / "tangan.db")
    total = sum(journal_sizes(path))
    report = measure(path)
    storage = report["storage"]
    assert storage["total_bytes"] == total == path.stat().st_size
    assert storage["byte_per_tick_journal"] == round(total / 12, 1)
    assert storage["byte_per_detik_jendela"] == round(total / 120, 1)
    assert storage["proyeksi_mib_2j"] == round(total / 120 * 7200 / 2**20, 1)
    assert storage["proyeksi_mib_24j"] == round(total / 120 * 86400 / 2**20, 1)
    # Satu BATCH: byte per poll = seluruh journal, sama dengan alat sizing yang ada.
    assert (storage["byte_per_poll"], storage["batch"]) == measured_bytes_per_poll(path) == (total, 1)
    assert report["anggaran"]["rekomendasi"]["sesi_2j"] == recommend_limits(total, poll_seconds=1.0, hours=2)
    assert report["input"] == {"per_jenis": {"BATCH": 1}, "fault_per_alasan": {}}
    # Diterima di +121 s (> 15 s): DELAYED_RECEIPT di kedua menit. Menit 17:59 tersegel dengan celah
    # 48,5 s > 20 s (UNEXPLAINED_GAP); menit 18:00 punya multiplicity 2. Tidak ada candle yang lolos.
    assert report["kesehatan"] == {
        "clock_trust": None, "interval_pemulihan_per_status": {"PENDING": 1}, "candle_tersegel": 0,
        "menit_kualitas_per_alasan": {"AMBIGUOUS_MULTIPLICITY": 1, "DELAYED_RECEIPT": 2, "UNEXPLAINED_GAP": 1}}


# ---------------------------------------------------------------- journal collector sintetis


def test_collector_journal_density_matches_generator(collector_journal):
    before, files = digest(collector_journal), listing(collector_journal)
    report = measure(collector_journal)
    seconds = report["jendela"]["detik"]
    assert report["label"] == LABEL_SYNTHETIC and report["bukti_label"]["kebijakan_attestation_pilot"] is False
    # Generator: tepat 3 tick di setiap detik, jadi distribusinya konstan.
    assert report["tick"]["total"] == report["tick"]["baris_unik"] == 3 * seconds
    assert report["tick_per_detik"] == {"n": seconds, "total": 3 * seconds, "rata_rata": 3.0,
                                        "median": 3, "p95": 3, "p99": 3, "max": 3}
    minutes = report["jendela"]["menit_penuh"]
    assert report["tick_per_menit"] == {"n": minutes, "total": 180 * minutes, "rata_rata": 180.0,
                                        "median": 180, "p95": 180, "p99": 180, "max": 180}
    # Celah: 411 - 13 = 398, 802 - 411 = 391, 1013 - 802 = 211 ms.
    assert {g["ms"] for g in report["celah_antar_tick"]["terpanjang"]} == {398}
    assert report["celah_antar_tick"]["celah_awal_jendela_ms"] == 13
    assert report["celah_antar_tick"]["celah_akhir_jendela_ms"] == 198
    assert report["input"]["per_jenis"]["RECOVERY"] > 0
    assert report["input"]["fault_per_alasan"] == {"CAPTURE_STALE": 1, "SYNTHETIC_READ_FAILED": 1}
    assert report["kesehatan"]["clock_trust"] == "TRUSTED" and report["kesehatan"]["candle_tersegel"] > 0
    assert (report["storage"]["byte_per_poll"], report["storage"]["batch"]) == measured_bytes_per_poll(
        collector_journal)
    assert report["storage"]["rasio_kodek"] > 1
    # Baca-saja: berkas tidak berubah dan tidak ada sidecar baru.
    assert digest(collector_journal) == before == report["journal"]["sha256_db"]
    assert listing(collector_journal) == files and report["journal"]["sidecar_ada"] is False


def test_read_only_file_is_measurable(copy):
    os.chmod(copy, 0o444)
    try:
        assert measure(copy)["status"] == "OK"
    finally:
        os.chmod(copy, 0o644)


def test_report_carries_no_prices_or_account_identity(tmp_path):
    text = json.dumps(measure(hand_journal(tmp_path / "tangan.db")))
    for secret in ("7001", "uji-densitas-server", "2650.1", "2650.35"):
        assert secret not in text


def test_budget_comparison(collector_journal):
    report = measure(collector_journal, journal_budget_mib=150, min_free_mib=300)
    compared = report["anggaran"]["dibandingkan"]
    plan = report["anggaran"]["rekomendasi"]["sesi_2j"]
    assert plan["journal_budget_mib"] > 150
    assert compared["budget_cukup_sesi_2j"] is False and compared["sudah_melewati_budget"] is False
    total = report["storage"]["total_bytes"]
    assert compared["terpakai_persen"] == round(100 * (total + 128 * 2**20) / (150 * 2**20), 2)
    roomy = measure(collector_journal, journal_budget_mib=plan["journal_budget_mib"],
                    min_free_mib=plan["min_free_mib"])["anggaran"]["dibandingkan"]
    assert roomy["budget_cukup_sesi_2j"] is True and roomy["min_free_cukup_sesi_2j"] is True
    with pytest.raises(ValueError):
        measure(collector_journal, journal_budget_mib=200)


# ---------------------------------------------------------------- label


def test_pilot_shaped_journal_is_labelled_measured_unless_marked_synthetic(tmp_path):
    path = tmp_path / "pilot.db"
    sim = drifting(12, 40)
    run_pilot(path, sim, Reference(sim), 12, reattest_s=4)
    report = measure(path)
    assert report["label"] == LABEL_JOURNAL
    assert report["bukti_label"] == {"kebijakan_attestation_pilot": True, "lingkungan": "DEMO LIVE",
                                     "clock_attested": report["bukti_label"]["clock_attested"], "kuorum_maks": 2}
    # Provider UTC di tes ini palsu: operator wajib menandainya.
    assert measure(path, synthetic=True)["label"] == LABEL_SYNTHETIC


def test_pilot_policy_without_quorum_attestation_stays_synthetic(tmp_path):
    path = tmp_path / "tanpa-kuorum.db"
    rows = ((Tick(T0 + 500, 2650.10, 2650.35, 0.0, 0, 6, 0.0), 1),)
    with closing(TickJournal(path, BINDING, T0, require_attestation=True)) as journal:
        # Observasi tunggal (tanpa kuorum) seperti jalur fixture lama.
        journal.attest(observation(T0, 100), T0, 100)
        journal.ingest((Page(T0, T0 + 60_000, T0 + 61_000, 0, rows),), T0 + 61_000, journal.checkpoint())
    report = measure(path)
    assert report["bukti_label"]["kebijakan_attestation_pilot"] is True
    assert report["bukti_label"]["kuorum_maks"] == 0 and report["label"] == LABEL_SYNTHETIC


# ---------------------------------------------------------------- kosong dan rusak (fail-closed)


def failure(path, **kwargs):
    with pytest.raises(DensityError) as raised:
        measure(path, **kwargs)
    return raised.value


def test_empty_journals_fail_closed(tmp_path):
    empty = tmp_path / "kosong.db"
    TickJournal(empty, BINDING, T0).close()
    error = failure(empty)
    assert (error.reason, error.exit_code) == ("JOURNAL_KOSONG", EXIT_EMPTY)
    no_ticks = hand_journal(tmp_path / "tanpa-tick.db", ticks=[])
    error = failure(no_ticks)
    assert (error.reason, error.exit_code, error.detail) == ("JOURNAL_KOSONG", EXIT_EMPTY, "tidak ada tick")
    # Cursor maju tanpa BATCH (state diubah tangan): tetap kosong, bukan angka dari nol BATCH.
    tamper(empty, "UPDATE state SET cursor_ms=?", T0 + 60_000)
    error = failure(empty)
    assert (error.reason, error.exit_code, error.detail) == ("JOURNAL_KOSONG", EXIT_EMPTY,
                                                             "tidak ada BATCH atau jendela")


def tamper(path, sql, *args):
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(sql, args)


def flip_compact_batch(path):
    with closing(sqlite3.connect(path)) as db, db:
        input_id, text = db.execute(
            "SELECT id, payload FROM inputs WHERE kind='BATCH' AND payload LIKE '%pages_z%' LIMIT 1").fetchone()
        value = json.loads(text)
        raw = bytearray(base64.b64decode(value["pages_z"]))
        raw[len(raw) // 2] ^= 0xFF
        value["pages_z"] = base64.b64encode(bytes(raw)).decode("ascii")
        db.execute("UPDATE inputs SET payload=? WHERE id=?", (encode(value), input_id))


CORRUPTIONS = {
    "payload_bitflip": (flip_compact_batch, {"JOURNAL_PAYLOAD_RUSAK"}),
    "kodek_tak_dikenal": (lambda p: tamper(p, """UPDATE inputs SET payload=replace(payload, 'zlib-b64-json/1',
        'zlib-b64-json/9') WHERE id=(SELECT min(id) FROM inputs WHERE payload LIKE '%pages_codec%')"""),
                          {"JOURNAL_PAYLOAD_RUSAK"}),
    "json_rusak": (lambda p: tamper(p, "UPDATE inputs SET payload='{' WHERE id=(SELECT min(id) FROM inputs "
                                       "WHERE kind='BATCH')"), {"JOURNAL_PAYLOAD_RUSAK"}),
    "jenis_input_asing": (lambda p: tamper(p, "UPDATE inputs SET kind='ORDER' WHERE id=(SELECT max(id) FROM inputs)"),
                          {"JOURNAL_INPUT_TIDAK_DIKENAL"}),
    "tick_hilang": (lambda p: tamper(p, "DELETE FROM ticks WHERE rowid=(SELECT min(rowid) FROM ticks)"),
                    {"JOURNAL_TICKS_TIDAK_KONSISTEN"}),
    "multiplicity_diubah": (lambda p: tamper(p, "UPDATE ticks SET multiplicity=5 WHERE rowid=(SELECT max(rowid) "
                                                "FROM ticks)"), {"JOURNAL_TICKS_TIDAK_KONSISTEN"}),
    "settings_rusak": (lambda p: tamper(p, "UPDATE settings SET value='[]'"), {"JOURNAL_SETTINGS_RUSAK"}),
    "karantina_publikasi": (lambda p: tamper(p, "INSERT INTO capture_publication_pending VALUES (1)"),
                            {"CAPTURE_PUBLICATION_UNCONFIRMED"}),
    "terpotong": (lambda p: p.write_bytes(p.read_bytes()[: p.stat().st_size // 2]),
                  {"JOURNAL_SQLITE_GAGAL", "JOURNAL_INTEGRITAS_GAGAL"}),
    "bukan_sqlite": (lambda p: p.write_bytes(os.urandom(8192)), {"JOURNAL_SQLITE_GAGAL"}),
    "nol_byte": (lambda p: p.write_bytes(b""), {"JOURNAL_BUKAN_TICK_JOURNAL"}),
    "tidak_ada": (lambda p: p.unlink(), {"JOURNAL_TIDAK_ADA"}),
}


@pytest.mark.parametrize("name", sorted(CORRUPTIONS))
def test_corrupt_journals_fail_closed_without_numbers(copy, tmp_path, name, capsys):
    corrupt, reasons = CORRUPTIONS[name]
    corrupt(copy)
    error = failure(copy)
    assert error.reason in reasons and error.exit_code == EXIT_INVALID
    out = tmp_path / "hasil.json"
    assert tick_density.main(["--db", str(copy), "--json", str(out)]) == EXIT_INVALID
    report = json.loads(out.read_text())
    assert report["status"] == "GAGAL" and report["label"] is None and report["alasan"] in reasons
    assert "tick_per_detik" not in report and "storage" not in report
    assert capsys.readouterr().out == ""


# ---------------------------------------------------------------- CLI


def cli(*args):
    return subprocess.run([sys.executable, "-m", "xauusd.realtime.market_data.tick_density", *map(str, args)],
                          capture_output=True, text=True, cwd=ROOT)


def test_cli_exit_codes_and_outputs(collector_journal, tmp_path):
    out = tmp_path / "densitas.json"
    ok = cli("--db", collector_journal, "--json", out, "--journal-budget-mib", 230, "--min-free-mib", 460)
    assert ok.returncode == EXIT_OK, ok.stderr
    assert ok.stdout.startswith(f"[{LABEL_SYNTHETIC}] Kepadatan tick journal collector.db")
    assert "tidak ada sinyal, tidak ada order" in ok.stdout
    assert json.loads(out.read_text()) == measure(collector_journal, journal_budget_mib=230, min_free_mib=460)
    # Bukti tidak ditimpa.
    again = cli("--db", collector_journal, "--json", out)
    assert again.returncode == 2 and "berkas baru" in again.stderr
    assert cli("--db", collector_journal, "--journal-budget-mib", 230).returncode == 2
    empty = tmp_path / "kosong.db"
    TickJournal(empty, BINDING, T0).close()
    result = cli("--db", empty)
    assert result.returncode == EXIT_EMPTY and "JOURNAL_KOSONG" in result.stderr and result.stdout == ""
    garbage = tmp_path / "rusak.db"
    garbage.write_bytes(b"bukan journal" * 1000)
    result = cli("--db", garbage)
    assert result.returncode == EXIT_INVALID and "fail-closed" in result.stderr


# ---------------------------------------------------------------- open_readonly (perbaikan R5.3)


def test_sizing_measurement_leaves_no_sidecars_and_is_repeatable(copy):
    files = listing(copy)
    first = measured_bytes_per_poll(copy)
    # Sebelum R5.3, mode=ro meninggalkan -wal (0 B) dan -shm (32 KiB) sehingga ukuran kedua bertambah.
    assert measured_bytes_per_poll(copy) == first
    assert listing(copy) == files


def test_open_readonly_reads_committed_wal_of_a_running_writer(tmp_path):
    path = tmp_path / "hidup.db"
    with closing(sqlite3.connect(path)) as writer:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute("CREATE TABLE t (x)")
        writer.execute("INSERT INTO t VALUES (1)")
        writer.commit()
        assert Path(f"{path}-wal").exists()
        with closing(open_readonly(path)) as reader:
            assert reader.execute("SELECT x FROM t").fetchall() == [(1,)]
            with pytest.raises(sqlite3.OperationalError):
                reader.execute("INSERT INTO t VALUES (2)")
    with pytest.raises(FileNotFoundError):
        open_readonly(tmp_path / "tidak-ada.db")


# ---------------------------------------------------------------- residual R5.1 (R51-IQA-01)
# Dulu xfail strict karena perbaikannya hanya ada di codex/coordinated-collector.
# Perbaikan `9023a40`/`82f5177` kini diintegrasikan di atas R5.2, jadi tes ini wajib lulus.


def test_r51_iqa_01_ack_failure_after_timely_commit_is_classified(tmp_path):
    path = tmp_path / "ack.db"
    rows = ((Tick(T0 + 500, 2650.10, 2650.35, 0.0, 0, 6, 0.0), 1),)
    competitor = []

    def timer():
        competitor.append(None)
        if len(competitor) == 4:  # sesudah COMMIT payload, sebelum transaksi ACK
            other = sqlite3.connect(path, timeout=0)
            other.execute("BEGIN IMMEDIATE")
            competitor.append(other)
        return 0

    with closing(TickJournal(path, BINDING, T0, busy_timeout=.1)) as journal:
        try:
            with pytest.raises(Exception) as raised:
                journal.ingest((Page(T0, T0 + 60_000, T0 + 61_000, 0, rows),), T0 + 61_000,
                               journal.checkpoint(), deadline_ns=10**18, timer_ns=timer)
        finally:
            for other in competitor:
                if other is not None:
                    other.rollback()
                    other.close()
    with closing(sqlite3.connect(path)) as db:
        # Payload ter-commit tepat waktu, tetapi journal tertahan karantina tanpa FAULT penjelas.
        assert db.execute("SELECT count(*) FROM capture_publication_pending").fetchone()[0] == 1
    assert isinstance(raised.value, CaptureAckFailed), repr(raised.value)
    assert str(raised.value) == "CAPTURE_ACK_FAILED"
    assert isinstance(raised.value.__cause__, sqlite3.OperationalError)
