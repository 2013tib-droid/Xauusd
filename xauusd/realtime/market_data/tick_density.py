"""Ukur kepadatan tick dari journal collector tick yang sudah berhenti (offline, baca-saja).

Alat ini hanya membaca berkas SQLite hasil ``tick_capture mt5-batch``. Ia tidak
menghubungi broker, terminal MT5 atau jaringan, tidak menulis ke journal, dan
tidak menghasilkan sinyal atau order apa pun. Keluarannya adalah agregat
(hitungan per detik/menit, celah, ukuran byte), tanpa harga dan tanpa identitas
akun, sehingga aman dikirim balik sebagai bukti pilot.

Contoh:
    python -m xauusd.realtime.market_data.tick_density --db journal.sqlite3 --json densitas.json
    python -m xauusd.realtime.market_data.tick_density --db journal.sqlite3 \\
        --journal-budget-mib 230 --min-free-mib 460

Label:
    DIUKUR DARI JOURNAL  journal berbentuk pilot: kebijakan attestation aktif,
                         lingkungan DEMO LIVE, dan ada CLOCK_ATTESTED berkuorum >= 2.
    SINTETIS             selain itu, atau bila ``--sintetis`` diberikan. Journal tanpa
                         kebijakan pilot hanya bisa dibuat oleh jalur fixture/tes.
    Label tidak membuktikan journal berasal dari terminal MT5 sungguhan; asal-usul
    dibuktikan oleh SHA-256 journal dan log collector milik owner.

Kode keluar: 0 berhasil; 1 journal tidak valid, rusak, atau dikarantina (fail-closed);
2 argumen salah; 3 journal kosong (tidak ada BATCH, jendela, atau tick).
"""

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from .batch import MINUTE, SECOND
from .storage_limits import (
    MIB, WAL_ALLOWANCE, WRITE_RESERVE, StorageLimits, journal_sizes, measured_bytes_per_poll,
    open_readonly, recommend_limits,
)
from .tick_journal import _publication_pending, decode_payload, encode, minute

TOOL = "tick_density/1"
LABEL_JOURNAL = "DIUKUR DARI JOURNAL"
LABEL_SYNTHETIC = "SINTETIS"
EXIT_OK, EXIT_INVALID, EXIT_EMPTY = 0, 1, 3
HOUR_S = 3600
KNOWN_KINDS = ("BATCH", "RECOVERY", "FAULT", "RECONNECT", "CLOCK_ATTESTED", "NATIVE")
REQUIRED_TABLES = ("settings", "inputs", "state", "ticks")
SESSION_HOURS = 2


class DensityError(Exception):
    """Journal tidak bisa diukur; pengukuran berhenti tanpa angka parsial."""

    def __init__(self, reason, *, exit_code=EXIT_INVALID, detail=None):
        self.reason, self.exit_code, self.detail = reason, exit_code, detail
        super().__init__(reason if detail is None else f"{reason}: {detail}")


def percentile(values, percent):
    """Persentil nearest-rank: elemen ke-ceil(p/100 x n) dari data terurut (1-based)."""
    ordered = sorted(values)
    return ordered[max(1, -(-percent * len(ordered) // 100)) - 1]


def summary(values):
    if not values:
        return None
    return {"n": len(values), "total": sum(values), "rata_rata": round(sum(values) / len(values), 3),
            "median": percentile(values, 50), "p95": percentile(values, 95),
            "p99": percentile(values, 99), "max": max(values)}


def utc_text(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z")


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _decoded_ticks(db):
    """Fold tick dari semua halaman BATCH/RECOVERY memakai dekoder journal yang ada."""
    ticks, kinds, stored, canonical = {}, Counter(), Counter(), Counter()
    faults, quorum, attestations = Counter(), 0, 0
    for input_id, kind, text in db.execute("SELECT id, kind, payload FROM inputs ORDER BY id"):
        if kind not in KNOWN_KINDS or not isinstance(text, str):
            raise DensityError("JOURNAL_INPUT_TIDAK_DIKENAL", detail=f"input {input_id}")
        try:
            value = decode_payload(kind, text)
            stored[kind] += len(text.encode("utf-8"))
            canonical[kind] += len(encode(value).encode("utf-8"))
            kinds[kind] += 1
            if kind in ("BATCH", "RECOVERY"):
                pages = value if kind == "BATCH" else value["pages"]
                for page in pages:
                    for row, count in page["ticks"]:
                        if not isinstance(row["event_ms"], int) or not isinstance(count, int) or count < 1:
                            raise ValueError
                        key = (row["event_ms"], encode(row))
                        ticks[key] = max(ticks.get(key, 0), count)
            elif kind == "FAULT" and isinstance(value, dict):
                faults[str(value.get("reason"))] += 1
            elif kind == "CLOCK_ATTESTED":
                attestations += 1
                if isinstance(value, dict) and isinstance(value.get("quorum"), int):
                    quorum = max(quorum, value["quorum"])
        except DensityError:
            raise
        except (ValueError, KeyError, TypeError, AttributeError):
            raise DensityError("JOURNAL_PAYLOAD_RUSAK", detail=f"input {input_id} ({kind})") from None
    return ticks, kinds, stored, canonical, faults, quorum, attestations


def _snapshot(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise DensityError("JOURNAL_INTEGRITAS_GAGAL")
    tables = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not set(REQUIRED_TABLES) <= tables:
        raise DensityError("JOURNAL_BUKAN_TICK_JOURNAL")
    if _publication_pending(db):
        # Sama dengan replay: journal yang dikarantina tidak dibaca sama sekali.
        raise DensityError("CAPTURE_PUBLICATION_UNCONFIRMED")
    settings = db.execute("SELECT value FROM settings").fetchall()
    state = db.execute("SELECT cursor_ms FROM state").fetchall()
    try:
        if len(settings) != 1 or len(state) != 1:
            raise ValueError
        config = json.loads(settings[0][0])
        origin, binding, cursor = config["origin_ms"], config["binding"], state[0][0]
        if (not isinstance(origin, int) or origin <= 0 or not isinstance(cursor, int)
                or not isinstance(binding, list) or len(binding) != 4):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise DensityError("JOURNAL_SETTINGS_RUSAK") from None
    pilot = "pilot_clock_policy" in tables and db.execute(
        "SELECT 1 FROM pilot_clock_policy").fetchone() is not None
    decoded, kinds, stored, canonical, faults, quorum, attestations = _decoded_ticks(db)
    rows = {(stamp, key): count for stamp, key, count in db.execute(
        "SELECT event_ms, fingerprint, multiplicity FROM ticks")}
    if rows != decoded:
        # Tabel turunan harus sama persis dengan fold halaman input; kalau tidak, salah satunya rusak.
        raise DensityError("JOURNAL_TICKS_TIDAK_KONSISTEN",
                           detail=f"ticks={len(rows)} halaman={len(decoded)}")
    health = {
        "clock_trust": (db.execute("SELECT status FROM clock_trust").fetchone() or (None,))[0]
        if "clock_trust" in tables else None,
        "interval_pemulihan_per_status": dict(db.execute(
            "SELECT recovery_status, count(*) FROM coverage_intervals GROUP BY 1 ORDER BY 1"))
        if "coverage_intervals" in tables else {},
        "menit_kualitas_per_alasan": dict(db.execute(
            "SELECT reason, count(*) FROM quality GROUP BY 1 ORDER BY 1")) if "quality" in tables else {},
        "candle_tersegel": db.execute("SELECT count(*) FROM candles").fetchone()[0]
        if "candles" in tables else 0,
    }
    return dict(origin=origin, binding=binding, cursor=cursor, pilot=pilot, ticks=rows, kinds=kinds,
                stored=stored, canonical=canonical, faults=faults, quorum=quorum,
                attestations=attestations, health=health)


def _label(snap, synthetic):
    environment = snap["binding"][0]
    evidence = {"kebijakan_attestation_pilot": snap["pilot"], "lingkungan": environment,
                "clock_attested": snap["attestations"], "kuorum_maks": snap["quorum"]}
    pilot_shaped = snap["pilot"] and environment == "DEMO LIVE" and snap["quorum"] >= 2
    if synthetic:
        return LABEL_SYNTHETIC, "ditandai --sintetis oleh operator", evidence
    if not pilot_shaped:
        return LABEL_SYNTHETIC, "journal tidak berbentuk pilot (hanya jalur fixture/tes)", evidence
    return LABEL_JOURNAL, "journal berbentuk pilot DEMO LIVE dengan attestation berkuorum", evidence


def _density(ticks, start, end):
    per_second = Counter()
    for (stamp, _), count in ticks.items():
        per_second[stamp // SECOND] += count
    hours = {}
    seconds_all, minutes_all = [], []
    for second in range(start // SECOND, end // SECOND):
        count = per_second.get(second, 0)
        seconds_all.append(count)
        hours.setdefault(second // HOUR_S, ([], []))[0].append(count)
    for first in range(start // SECOND, end // MINUTE * MINUTE // SECOND, 60):
        count = sum(per_second.get(second, 0) for second in range(first, first + 60))
        minutes_all.append(count)
        hours[first // HOUR_S][1].append(count)
    per_hour = [{
        "jam_utc": utc_text(hour * HOUR_S * SECOND)[:13] + ":00Z",
        "detik_teramati": len(seconds), "menit_penuh": len(minutes), "tick": sum(seconds),
        "tick_per_detik": summary(seconds), "tick_per_menit": summary(minutes),
    } for hour, (seconds, minutes) in sorted(hours.items())]
    return summary(seconds_all), summary(minutes_all), per_hour


def _gaps(ticks, start, end, top):
    stamps = sorted({stamp for stamp, _ in ticks})
    gaps = sorted(((b - a, a, b) for a, b in zip(stamps, stamps[1:])), key=lambda g: (-g[0], g[1]))
    return {
        "terpanjang": [{"ms": size, "dari": utc_text(a), "sampai": utc_text(b)} for size, a, b in gaps[:top]],
        "celah_awal_jendela_ms": stamps[0] - start,
        "celah_akhir_jendela_ms": end - stamps[-1],
    }


def _budget(total, rate, bytes_per_poll, poll_seconds, margin, budget_mib, min_free_mib):
    plans = {f"sesi_{hours}j": recommend_limits(bytes_per_poll, poll_seconds=poll_seconds, hours=hours,
                                                margin=margin) for hours in (SESSION_HOURS, 24)}
    result = {"write_reserve_mib": WRITE_RESERVE // MIB, "wal_allowance_mib": WAL_ALLOWANCE // MIB,
              "rekomendasi": plans, "dibandingkan": None}
    if budget_mib is not None:
        limits = StorageLimits(min_free_mib * MIB, budget_mib * MIB)
        headroom = limits.journal_budget_bytes - WRITE_RESERVE - total
        session = plans[f"sesi_{SESSION_HOURS}j"]
        result["dibandingkan"] = {
            "journal_budget_mib": budget_mib, "min_free_mib": min_free_mib,
            "terpakai_persen": round(100 * (total + WRITE_RESERVE) / limits.journal_budget_bytes, 2),
            "sudah_melewati_budget": headroom < 0,
            "sisa_jam_pada_laju_terukur": round(max(0, headroom) / rate / 3600, 2),
            f"budget_cukup_sesi_{SESSION_HOURS}j": session["journal_budget_mib"] <= budget_mib,
            f"min_free_cukup_sesi_{SESSION_HOURS}j": session["min_free_mib"] <= min_free_mib,
        }
    return result


def measure(path, *, synthetic=False, poll_seconds=1.0, margin=2.0, journal_budget_mib=None,
            min_free_mib=None, top_gaps=5):
    """Ukur densitas tick satu journal. Melempar ``DensityError`` bila tidak bisa diukur."""
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise DensityError("JOURNAL_TIDAK_ADA")
    if (journal_budget_mib is None) != (min_free_mib is None):
        raise ValueError("--journal-budget-mib dan --min-free-mib harus diberikan bersama")
    # Ukuran diambil sebelum koneksi dibuka, sama seperti measured_bytes_per_poll.
    try:
        sizes = journal_sizes(path)
        sidecars = any(Path(f"{path}{suffix}").exists() for suffix in ("-wal", "-shm", "-journal"))
        digest = _sha256(path)
    except OSError as error:
        raise DensityError("JOURNAL_TIDAK_TERBACA", detail=type(error).__name__) from None
    try:
        with closing(open_readonly(path)) as db:
            db.execute("BEGIN")  # satu snapshot untuk semua kueri
            snap = _snapshot(db)
            if snap["kinds"]["BATCH"]:
                bytes_per_poll, batches = measured_bytes_per_poll(path)
    except sqlite3.Error as error:
        raise DensityError("JOURNAL_SQLITE_GAGAL", detail=type(error).__name__) from None
    start, end = minute(snap["origin"]), snap["cursor"]
    if not snap["kinds"]["BATCH"] or end <= start:
        raise DensityError("JOURNAL_KOSONG", exit_code=EXIT_EMPTY, detail="tidak ada BATCH atau jendela")
    ticks = snap["ticks"]
    if not ticks:
        raise DensityError("JOURNAL_KOSONG", exit_code=EXIT_EMPTY, detail="tidak ada tick")
    if any(not start <= stamp < end for stamp, _ in ticks):
        raise DensityError("JOURNAL_TICK_DI_LUAR_JENDELA")
    label, reason, evidence = _label(snap, synthetic)
    total = sum(sizes)
    count = sum(ticks.values())
    window_s = (end - start) // SECOND
    rate = total / window_s
    per_second, per_minute, per_hour = _density(ticks, start, end)
    payload_bytes = snap["stored"]["BATCH"] + snap["stored"]["RECOVERY"]
    canonical_bytes = snap["canonical"]["BATCH"] + snap["canonical"]["RECOVERY"]
    instrument = snap["binding"][3]
    return {
        "alat": TOOL, "status": "OK", "label": label, "alasan_label": reason, "bukti_label": evidence,
        "journal": {
            "nama_berkas": path.name, "sha256_db": digest, "sidecar_ada": sidecars,
            "simbol": instrument.get("symbol") if isinstance(instrument, dict) else None,
        },
        "jendela": {"mulai_utc": utc_text(start), "akhir_utc": utc_text(end), "detik": window_s,
                    "menit_penuh": end // MINUTE - start // MINUTE},
        "input": {"per_jenis": dict(sorted(snap["kinds"].items())),
                  "fault_per_alasan": dict(sorted(snap["faults"].items()))},
        "kesehatan": snap["health"],
        "tick": {"total": count, "baris_unik": len(ticks), "duplikat_ms_sama": count - len(ticks),
                 "per_detik_jendela": round(count / window_s, 4)},
        "tick_per_detik": per_second, "tick_per_menit": per_minute, "per_jam_utc": per_hour,
        "celah_antar_tick": _gaps(ticks, start, end, top_gaps),
        "storage": {
            "db_bytes": sizes[0], "wal_bytes": sizes[1], "shm_bytes": sizes[2], "total_bytes": total,
            "byte_per_tick_journal": round(total / count, 1),
            "byte_payload_per_tick": round(payload_bytes / count, 1),
            "byte_payload_kanonik_per_tick": round(canonical_bytes / count, 1),
            "rasio_kodek": round(canonical_bytes / payload_bytes, 3) if payload_bytes else None,
            "batch": batches, "byte_per_poll": bytes_per_poll,
            "byte_per_detik_jendela": round(rate, 1),
            f"proyeksi_mib_{SESSION_HOURS}j": round(rate * SESSION_HOURS * HOUR_S / MIB, 1),
            "proyeksi_mib_24j": round(rate * 24 * HOUR_S / MIB, 1),
        },
        "anggaran": _budget(total, rate, bytes_per_poll, poll_seconds, margin, journal_budget_mib, min_free_mib),
        "catatan": ("Persentil nearest-rank. Detik tanpa tick dihitung 0 di dalam jendela "
                    "[menit(origin), cursor). Proyeksi linier dari ukuran berkas saat ini, termasuk "
                    "overhead skema. Diagnostik saja: tidak ada sinyal, tidak ada order."),
    }


def _fmt(stats):
    if stats is None:
        return "-"
    return f"median {stats['median']}  p95 {stats['p95']}  p99 {stats['p99']}  max {stats['max']}"


def text_summary(report):
    storage, gaps = report["storage"], report["celah_antar_tick"]
    lines = [
        f"[{report['label']}] Kepadatan tick journal {report['journal']['nama_berkas']} "
        f"(sha256 {report['journal']['sha256_db'][:16]}...)",
        f"Alasan label: {report['alasan_label']}",
        f"Jendela {report['jendela']['mulai_utc']} - {report['jendela']['akhir_utc']} "
        f"({report['jendela']['detik']} s, {report['jendela']['menit_penuh']} menit penuh)",
        f"Tick: {report['tick']['total']} ({report['tick']['per_detik_jendela']}/s rata-rata)",
        f"Tick per detik : {_fmt(report['tick_per_detik'])}",
        f"Tick per menit : {_fmt(report['tick_per_menit'])}",
    ]
    for hour in report["per_jam_utc"]:
        lines.append(f"  {hour['jam_utc']}  {hour['tick']} tick  per detik {_fmt(hour['tick_per_detik'])}"
                     f"  |  per menit {_fmt(hour['tick_per_menit'])}")
    longest = gaps["terpanjang"][0] if gaps["terpanjang"] else None
    lines += [
        "Celah antar tick terpanjang: " + (
            f"{longest['ms']} ms ({longest['dari']} -> {longest['sampai']})" if longest else "-"),
        f"Byte per tick (journal): {storage['byte_per_tick_journal']}  |  byte per poll: "
        f"{storage['byte_per_poll']}",
        f"Proyeksi: {storage[f'proyeksi_mib_{SESSION_HOURS}j']} MiB per {SESSION_HOURS} jam, "
        f"{storage['proyeksi_mib_24j']} MiB per 24 jam",
    ]
    plan = report["anggaran"]["rekomendasi"][f"sesi_{SESSION_HOURS}j"]
    lines.append(f"Rekomendasi sesi {SESSION_HOURS} jam: --journal-budget-mib {plan['journal_budget_mib']} "
                 f"--min-free-mib {plan['min_free_mib']} (ruang kosong awal >= "
                 f"{plan['required_free_at_start_mib']} MiB)")
    compared = report["anggaran"]["dibandingkan"]
    if compared:
        lines.append(f"Budget dipakai: {compared['terpakai_persen']}% dari {compared['journal_budget_mib']} MiB; "
                     f"cukup untuk sesi {SESSION_HOURS} jam: "
                     f"{'ya' if compared[f'budget_cukup_sesi_{SESSION_HOURS}j'] else 'TIDAK'}")
    health = report["kesehatan"]
    lines.append(f"Clock trust: {health['clock_trust']}  |  FAULT: {report['input']['fault_per_alasan'] or '-'}"
                 f"  |  interval pemulihan: {health['interval_pemulihan_per_status'] or '-'}")
    lines.append("Diagnostik saja: tidak ada sinyal, tidak ada order.")
    return "\n".join(lines)


def main(argv=None):
    parser = ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--db", required=True, type=Path, help="Journal tick yang sudah berhenti")
    parser.add_argument("--json", type=Path, help="Tulis laporan JSON ke berkas baru ini")
    parser.add_argument("--sintetis", action="store_true", help="Paksa label SINTETIS")
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    parser.add_argument("--margin", type=float, default=2.0)
    parser.add_argument("--journal-budget-mib", type=int, help="Budget yang dipakai/direncanakan")
    parser.add_argument("--min-free-mib", type=int, help="Ruang kosong minimum yang dipakai/direncanakan")
    parser.add_argument("--top-gaps", type=int, default=5)
    args = parser.parse_args(argv)
    if (args.journal_budget_mib is None) != (args.min_free_mib is None):
        parser.error("--journal-budget-mib dan --min-free-mib harus diberikan bersama")
    if args.json is not None and args.json.exists():
        parser.error("--json harus berkas baru (bukti tidak ditimpa)")
    try:
        report = measure(args.db, synthetic=args.sintetis, poll_seconds=args.poll_seconds,
                         margin=args.margin, journal_budget_mib=args.journal_budget_mib,
                         min_free_mib=args.min_free_mib, top_gaps=max(1, args.top_gaps))
        code = EXIT_OK
    except DensityError as error:
        report = {"alat": TOOL, "status": "GAGAL", "label": None, "alasan": error.reason,
                  "detail": error.detail}
        code = error.exit_code
        print(f"GAGAL (fail-closed): {error}", file=sys.stderr)
    except ValueError as error:
        parser.error(str(error))
    if args.json is not None:
        with open(args.json, "x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write("\n")
    if code == EXIT_OK:
        print(text_summary(report))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
