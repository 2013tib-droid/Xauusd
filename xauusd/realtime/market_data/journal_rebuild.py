"""Rebuild journal yang dikarantina dan inventaris retensi journal tick (C4, offline).

Dua perintah, keduanya tidak menghubungi broker, MT5 atau jaringan, dan tidak
pernah mengubah atau menghapus journal sumber:

``rebuild``
    Journal yang dikarantina (ada marker ``capture_publication_pending``, R51-IQA-01/03)
    ditolak oleh ``replay_ticks`` dan semua view diagnostik. Rekomendasi QA R5.1: jangan
    pernah membersihkan marker di tempat; bangun journal baru dari input yang sah.
    Perintah ini me-replay **prefix** input, yaitu semua input dengan id lebih kecil
    dari marker pertama, ke artefak replay baru (read-only, ``replay_complete``). Input
    yang dikarantina dan semua input sesudahnya tidak ikut dan dicatat di manifest.
    Sumber dibuka baca-saja dan tetap dikarantina. Hasilnya **bukan** clearance: ia
    hanya menyelamatkan data yang publikasinya sudah dikonfirmasi sebelum karantina.

``inventaris``
    Menggolongkan berkas journal di satu folder (aktif, tertutup, dikarantina, artefak
    replay/rebuild) dan menandai journal tertutup yang isinya sudah tercadang utuh oleh
    artefak replay di folder yang sama (digest input identik). Ini dasar keputusan
    retensi owner. Alat ini **tidak menghapus apa pun**; penghapusan butuh otorisasi
    tertulis owner dan dilakukan manual.

Rotasi segmen pada journal aktif sengaja tidak dibuat (lihat
``reports/PHASE_05C_R5_2_STORAGE.md`` §5): satu file journal per sesi pilot.

Contoh:
    python -m xauusd.realtime.market_data.journal_rebuild rebuild \\
        --source karantina.sqlite3 --output rebuild.sqlite3 --json manifest.json
    python -m xauusd.realtime.market_data.journal_rebuild inventaris --folder D:\\pilot

Kode keluar: 0 berhasil; 1 ditolak atau journal tidak valid (fail-closed); 2 argumen salah.
"""

from argparse import ArgumentParser
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import inspect
import json
from pathlib import Path
import sqlite3
import sys

from ...durable import fsync_file
from .storage_limits import has_journal_sidecars, journal_sizes, journal_stayed_offline, read_replay_snapshot
from .tick_journal import (
    ReplayPublicationError, TickJournal, _commit_replay, _ids, _integrity, _publication_pending, _staging_directory,
    decode_payload, encode, private_path,
)

TOOL = "journal_rebuild/1"
LABEL_REBUILD = "REBUILD DARI KARANTINA — bukan clearance; sumber tetap dikarantina"
EXIT_OK, EXIT_REFUSED, EXIT_ARGS = 0, 1, 2
CONFIG_KEYS = frozenset(inspect.signature(TickJournal).parameters) & {"binding", "origin_ms", "closures"}
JOURNAL_SUFFIXES = (".sqlite3", ".sqlite", ".db")
NO_DELETION = "TIDAK DILAKUKAN — alat ini tidak menghapus; penghapusan butuh otorisasi tertulis owner"


class RebuildError(Exception):
    """Rebuild atau inventaris berhenti tanpa menerbitkan apa pun."""

    def __init__(self, reason, detail=None):
        self.reason, self.detail = reason, detail
        super().__init__(reason if detail is None else f"{reason}: {detail}")


def utc_text(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z")


def _has_table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE name=?", (name,)).fetchone() is not None


def inputs_digest(rows):
    """SHA-256 atas baris input apa adanya (id, kind, at_ms, teks payload tersimpan)."""
    digest = hashlib.sha256()
    count, last = 0, 0
    for input_id, kind, at_ms, payload in rows:
        digest.update(json.dumps([input_id, kind, at_ms, payload], separators=(",", ":")).encode())
        digest.update(b"\n")
        count, last = count + 1, input_id
    return {"jumlah": count, "id_terakhir": last, "sha256": digest.hexdigest()}


def _rows(db, where="", params=()):
    return db.execute(f"SELECT id, kind, at_ms, payload FROM inputs {where} ORDER BY id", params).fetchall()


def _fault_reason(kind, payload):
    if kind != "FAULT":
        return None
    try:
        value = decode_payload(kind, payload)
    except Exception:  # payload rusak tetap dicatat, tanpa isi
        return "PAYLOAD_TIDAK_TERBACA"
    return str(value.get("reason")) if isinstance(value, dict) else None


def _source_config(db):
    rows = db.execute("SELECT value FROM settings LIMIT 2").fetchall()
    if len(rows) != 1 or not isinstance(rows[0][0], str):
        raise RebuildError("SETTINGS_TIDAK_VALID")
    stored = json.loads(rows[0][0])
    if not isinstance(stored, dict):
        raise RebuildError("SETTINGS_TIDAK_VALID")
    flag = stored.pop("publication_unconfirmed", None)
    if (flag is not None and flag is not True) or set(stored) != CONFIG_KEYS:
        raise RebuildError("SETTINGS_TIDAK_DIKENAL", ",".join(sorted(stored)))
    return stored, flag is True


def _read_quarantined(source):
    with read_replay_snapshot(source) as db:
        if not all(_has_table(db, name) for name in ("settings", "inputs", "state")):
            raise RebuildError("BUKAN_JOURNAL_TICK")
        if _has_table(db, "replay_complete"):
            raise RebuildError("SUMBER_ADALAH_ARTEFAK_REPLAY")
        if not _publication_pending(db):
            raise RebuildError("TIDAK_DIKARANTINA", "pakai replay_ticks untuk journal yang tidak dikarantina")
        pending = [row[0] for row in db.execute(
            "SELECT input_id FROM capture_publication_pending ORDER BY input_id")]
        cutoff = pending[0]
        config, flagged = _source_config(db)
        everything = _rows(db)
        kept = _rows(db, "WHERE id < ?", (cutoff,))
        excluded = _rows(db, "WHERE id >= ?", (cutoff,))
    ids = [row[0] for row in everything]
    if ids != list(range(1, len(ids) + 1)):
        raise RebuildError("ID_INPUT_TIDAK_BERURUTAN")
    if not excluded or excluded[0][0] != cutoff:
        raise RebuildError("MARKER_TANPA_INPUT", str(cutoff))
    if not kept:
        raise RebuildError("TIDAK_ADA_INPUT_SAH", "input pertama sudah dikarantina")
    return {
        "config": config, "settings_bergerbang": flagged, "pending": pending, "cutoff": cutoff,
        "semua": inputs_digest(everything), "kept": kept, "excluded": excluded,
    }


def _check_rebuild_output(output):
    if output.exists():
        raise RebuildError("OUTPUT_SUDAH_ADA", output.name)
    if has_journal_sidecars(output):
        raise RebuildError("OUTPUT_PUNYA_SIDECAR", output.name)


def rebuild_quarantined(source, output):
    """Replay prefix input sah dari journal karantina ke artefak baru. Mengembalikan manifest."""
    source, output = private_path(source), private_path(output)
    if source == output:
        raise RebuildError("OUTPUT_SAMA_DENGAN_SUMBER")
    _check_rebuild_output(output)
    snapshot = _read_quarantined(source)
    kept, excluded = snapshot["kept"], snapshot["excluded"]
    kept_digest = inputs_digest(kept)
    manifest = {
        "alat": TOOL,
        "label": LABEL_REBUILD,
        "sumber": {
            "nama": source.name,
            "byte_db_wal_shm": list(journal_sizes(source)),
            "input": snapshot["semua"],
            "marker_karantina": snapshot["pending"],
            "settings_bergerbang_r51_iqa_02": snapshot["settings_bergerbang"],
        },
        "batas_input_id": snapshot["cutoff"],
        "dipertahankan": kept_digest,
        "dikecualikan": [
            {"id": row[0], "kind": row[1], "at_utc": utc_text(row[2]),
             "alasan_fault": _fault_reason(row[1], row[3]),
             "dikarantina": row[0] in snapshot["pending"]}
            for row in excluded
        ],
        "catatan": [
            "Sumber dibuka baca-saja; marker karantina tidak dibersihkan.",
            "Input yang dikarantina dan semua input sesudahnya tidak ikut di-replay.",
            "Artefak read-only; journal baru untuk capture tetap file baru per sesi.",
        ],
    }
    with _staging_directory(output) as directory:
        staged = directory / "building.sqlite3"
        staged.touch(mode=0o600, exist_ok=False)
        journal = TickJournal(staged, **snapshot["config"])
        try:
            for _, kind, at_ms, payload in kept:
                journal.append(kind, at_ms, decode_payload(kind, payload), _replay=True, _stored=payload)
            db = journal.db
            if inputs_digest(_rows(db)) != kept_digest:
                raise RebuildError("REPLAY_TIDAK_IDENTIK")
            if _publication_pending(db):
                raise RebuildError("REPLAY_MENINGGALKAN_MARKER")
            _integrity(db)
            state = db.execute(
                "SELECT cursor_ms, sealed_ms, recovery_until_ms, accepted_ms FROM state").fetchone()
            manifest["hasil"] = {
                "nama": output.name,
                "state": dict(zip(("cursor_ms", "sealed_ms", "recovery_until_ms", "accepted_ms"), state)),
                "candle": db.execute("SELECT count(*) FROM candles").fetchone()[0],
                "tick": db.execute("SELECT count(*) FROM ticks").fetchone()[0],
            }
            with db:
                db.execute("CREATE TABLE rebuild_provenance (manifest TEXT NOT NULL)")
                db.execute("INSERT INTO rebuild_provenance VALUES (?)", (encode(manifest),))
                db.execute("CREATE TABLE replay_complete (input_count INTEGER, last_input_id INTEGER)")
                db.execute("INSERT INTO replay_complete VALUES (?, ?)", _ids(db))
            busy, _, _ = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if busy or db.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                raise sqlite3.OperationalError("Rebuild WAL could not be finalized")
        finally:
            journal.close()
        fsync_file(staged)
        _commit_replay(staged, output, False, directory)  # no-clobber, hasil pasti (Q6-F1)
    return manifest


def _classify(path):
    record = {"nama": path.name, "byte_db_wal_shm": list(journal_sizes(path))}
    try:
        before = path.stat()
    except FileNotFoundError:
        return dict(record, status="BUKAN_JOURNAL", detail="FileNotFoundError")
    # WAL kosong juga dapat dimiliki writer aktif; jangan buka database.
    if not has_journal_sidecars(path):
        classified = _inspect_closed(path, dict(record))
        if journal_stayed_offline(path, before):
            return classified
    return dict(record, status="MUNGKIN_AKTIF")


def _inspect_closed(path, record):
    try:
        # immutable=1: tidak membuat berkas pendamping apa pun di folder pilot.
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("BEGIN")
            if not all(_has_table(db, name) for name in ("settings", "inputs", "state")):
                return dict(record, status="BUKAN_JOURNAL")
            rows = _rows(db)
            record["input"] = inputs_digest(rows)
            if rows:
                record["input_pertama_utc"] = utc_text(rows[0][2])
                record["input_terakhir_utc"] = utc_text(rows[-1][2])
            settings, gated = _source_config(db)
            settings_key = encode(settings)
            pending = _publication_pending(db)
            if _has_table(db, "replay_complete"):
                _integrity(db)
                if gated or pending or db.execute("SELECT * FROM replay_complete").fetchall() != [_ids(db)]:
                    raise RebuildError("ARTEFAK_TIDAK_LENGKAP")
                if _has_table(db, "rebuild_provenance"):
                    manifests = db.execute("SELECT manifest FROM rebuild_provenance LIMIT 2").fetchall()
                    if len(manifests) != 1:
                        raise RebuildError("MANIFEST_REBUILD_TIDAK_VALID")
                    source_input = json.loads(manifests[0][0])["sumber"]["input"]
                    if not isinstance(source_input["sha256"], str):
                        raise RebuildError("MANIFEST_REBUILD_TIDAK_VALID")
                    record["sumber_rebuild"] = source_input
                    return dict(record, status="ARTEFAK_REBUILD")
                return dict(record, status="ARTEFAK_REPLAY", _settings=settings_key)
            if gated or pending:
                return dict(record, status="DIKARANTINA")
    except (sqlite3.DatabaseError, RebuildError, ValueError, KeyError, TypeError) as error:
        return dict(record, status="BUKAN_JOURNAL", detail=getattr(error, "reason", type(error).__name__))
    return dict(record, status="JOURNAL_TERTUTUP", _settings=settings_key)


ADVICE = {
    "MUNGKIN_AKTIF": "Jangan disentuh. Ada berkas pendamping SQLite: collector mungkin masih jalan "
                     "atau berhenti tidak bersih.",
    "DIKARANTINA": "Simpan apa adanya. Bila datanya perlu, jalankan perintah rebuild ke file baru.",
    "BELUM_TERCADANG": "Jalankan replay_ticks ke file baru sebelum keputusan retensi apa pun.",
    "TERCADANG": "Input dan settings identik dengan artefak replay yang lolos integrity_check. Kandidat arsip/backup; "
                 "penghapusan tetap keputusan tertulis owner.",
}


def inventory(folder):
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise RebuildError("FOLDER_TIDAK_ADA", str(folder))
    files = sorted(p for p in folder.iterdir()
                   if p.is_file() and p.suffix.lower() in JOURNAL_SUFFIXES)
    records = [_classify(path) for path in files]
    replayed = {(r["input"]["sha256"], r["_settings"]) for r in records if r["status"] == "ARTEFAK_REPLAY"}
    rebuilt = {r["sumber_rebuild"]["sha256"] for r in records if r["status"] == "ARTEFAK_REBUILD"}
    for record in records:
        settings = record.pop("_settings", None)
        if record["status"] == "JOURNAL_TERTUTUP":
            covered = (record["input"]["sha256"], settings) in replayed
            record["retensi"] = "TERCADANG" if covered else "BELUM_TERCADANG"
            record["saran"] = ADVICE[record["retensi"]]
        elif record["status"] == "DIKARANTINA":
            record["rebuild_tersedia"] = record["input"]["sha256"] in rebuilt
            record["saran"] = ADVICE["DIKARANTINA"]
        elif record["status"] == "MUNGKIN_AKTIF":
            record["saran"] = ADVICE["MUNGKIN_AKTIF"]
    total = sum(sum(r["byte_db_wal_shm"]) for r in records)
    return {"alat": TOOL, "folder": folder.name, "berkas": records, "total_byte": total,
            "penghapusan": NO_DELETION}


def _write(result, path):
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if path:
        with Path(path).open("x", encoding="utf-8") as report:
            report.write(text + "\n")
    print(text)


def main(argv=None):
    parser = ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="perintah", required=True)
    rebuild = commands.add_parser("rebuild", help="replay prefix sah dari journal karantina ke file baru")
    rebuild.add_argument("--source", required=True)
    rebuild.add_argument("--output", required=True)
    rebuild.add_argument("--json", help="simpan manifest ke berkas ini")
    listing = commands.add_parser("inventaris", help="golongkan journal di satu folder (tanpa menghapus)")
    listing.add_argument("--folder", required=True)
    listing.add_argument("--json", help="simpan hasil ke berkas ini")
    try:
        args = parser.parse_args(argv)
    except SystemExit as error:
        return EXIT_ARGS if error.code else EXIT_OK
    try:
        if args.perintah == "rebuild":
            result = rebuild_quarantined(args.source, args.output)
        else:
            result = inventory(args.folder)
    except ReplayPublicationError as error:
        # Q6-F1: tujuan sempat disentuh; outcome menyatakan keadaan akhirnya.
        print(json.dumps({"alat": TOOL, "status": "GAGAL_PUBLIKASI", "outcome": error.outcome,
                          "output_berisi_rebuild_baru": error.published,
                          "disimpan_di": str(error.preserved) if error.preserved else None,
                          "detail": str(error)}, ensure_ascii=False))
        return EXIT_REFUSED
    except (RebuildError, ValueError, OSError, sqlite3.DatabaseError) as error:
        print(json.dumps({"alat": TOOL, "status": "DITOLAK",
                          "alasan": getattr(error, "reason", type(error).__name__),
                          "detail": getattr(error, "detail", str(error))}, ensure_ascii=False))
        return EXIT_REFUSED
    try:
        _write(result, args.json)
    except OSError as error:
        print(json.dumps({"alat": TOOL, "status": "GAGAL_MENULIS_LAPORAN",
                          "detail": str(error), "hasil": result}, ensure_ascii=False))
        return EXIT_REFUSED
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
