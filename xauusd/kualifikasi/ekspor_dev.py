"""Pipeline ekspor development-only M1 -> M5/M15 (lanjutan HIST-EXP-01).

Mengubah M1 development yang SUDAH diakuisisi menjadi CSV M5/M15 per bulan, dengan
manifest SHA-256, provenance, zona waktu, cakupan, deduplikasi dan validasi gap.
Tidak ada akses jaringan, broker, SDK MT5, backtest atau penilaian strategi.

Dua adaptor masukan:
- `mt5-tab`  : ekspor terminal MT5 9 kolom TAB (mis. `XAUUSD_M1_2020_2022.csv`). Zona
               sumber wajib eksplisit (keputusan D-TZ per SHA, tanpa default).
- `mt5-sdk`  : direktori akuisisi tahap Dev `scripts/mt5_history_export.py` (PR #117):
               `plan.json`, `acquisition_summary.json`, `raw/*_m1.<sha>.csv`. Offset jam
               diambil dari bukti di plan, bukan ditebak.

Batas yang dikunci di kode:
- Partisi development [2020-01-01T00:00Z, 2023-01-01T00:00Z). Satu stempel di luar
  partisi (termasuk validasi/holdout) = ditolak SEBELUM direktori keluaran dibuat.
  Pemindaian awal hanya membaca stempel; kolom harga di luar jendela tidak di-parse.
- Nama berkas tersegel (`XAUUSD_M15.csv`, holdout, sealed, mixed, validation) ditolak
  sebelum berkas dibuka.
- Duplikat identik dibuang dan dihitung; duplikat bertentangan atau urutan mundur = ditolak.
- Gap tidak pernah diisi. Bucket tanpa M1 tidak diterbitkan. Status LENGKAP/PARSIAL/
  TERPOTONG dari `bar.agregasi` ikut di setiap baris.
- `qualified` selalu false. Kualifikasi butuh review independen di luar alat ini.

Resume: tiap bulan selesai ditulis atomik (.part -> rename) lalu checkpoint. `--lanjut`
hanya menerima identitas run yang sama persis dan memverifikasi ulang SHA berkas bulan
yang sudah selesai. Storage rendah: tidak ada salinan M1, hanya satu bulan di memori,
admisi ruang disk sebelum menulis.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import csv
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil

from .bar import (MT5_HEADER, Bar, FormatTidakSah, agregasi, deteksi_encoding, harga,
                  parse_stempel, periksa_m1)
from .manifest import baca_json_ketat, digest, sha256_berkas
from .pisah import PARTISI, _git_sha
from .waktu import ZonaTidakSah, server_ke_utc, tzdata_version

UTC = timezone.utc
DEV_MULAI, DEV_AKHIR = PARTISI["development"]
VERSI_FORMAT = 1
TIMEFRAME = (5, 15)
NAMA_TERSEGEL = ("holdout", "sealed", "tersegel", "mixed", "campuran", "validation", "validasi")
TEMUAN_FATAL = {"STEMPEL_BUKAN_MENIT", "DUPLIKAT", "URUTAN_MUNDUR", "DI_LUAR_JENDELA",
                "OHLC_TIDAK_KONSISTEN", "ASK_TIDAK_LENGKAP", "OHLC_ASK_TIDAK_KONSISTEN",
                "ASK_DI_BAWAH_BID"}
# Status chunk #117 yang boleh diturunkan. STABLE_COVERAGE_UNKNOWN = dua bacaan identik tanpa bukti
# cakupan independen: diterima tetapi selalu menjadi temuan, tidak pernah "tanpa temuan".
STATUS_CHUNK_DITERIMA = {"OBSERVED", "CALENDAR_CLOSED", "EMPTY_UNCLASSIFIED", "SDK_NO_HISTORY",
                         "STABLE_COVERAGE_UNKNOWN"}
KOLOM = ("timestamp_utc", "open", "high", "low", "close", "n_m1", "n_diharapkan", "status")
MAKS_DAFTAR = 200
_PLACEHOLDER = {"", "unknown", "pending", "tbd", "todo", "none", "null", "?", "n/a"}
_ALAT = ("ekspor_dev.py", "bar.py", "waktu.py", "manifest.py", "pisah.py")
_SDK_RAW = re.compile(r"([0-9]{8}T[0-9]{4}Z)_([0-9]{8}T[0-9]{4}Z)_m1\.([0-9a-f]{64})\.csv")
_SHA = re.compile(r"[0-9a-f]{64}")


class EksporDitolak(Exception):
    def __init__(self, kategori, pesan):
        super().__init__(f"{kategori}: {pesan}")
        self.kategori = kategori


# ------------------------------------------------------------------ utilitas
def _iso(t):
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc(s, nama):
    if isinstance(s, datetime):
        t = s
    elif isinstance(s, str) and s.endswith("Z"):
        try:
            t = datetime.fromisoformat(s[:-1] + "+00:00")
        except ValueError as exc:
            raise EksporDitolak("ARGUMEN", f"{nama} tidak sah: {s}") from exc
    else:
        raise EksporDitolak("ARGUMEN", f"{nama} harus ISO-8601 UTC berakhiran Z")
    if t.tzinfo is None or t.utcoffset() != timedelta(0):
        raise EksporDitolak("ARGUMEN", f"{nama} harus UTC")
    return t.astimezone(UTC)


def _awal_bulan(t):
    return t.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _bulan_berikut(t):
    return (_awal_bulan(t) + timedelta(days=32)).replace(day=1)


def daftar_bulan(mulai, akhir):
    t = _awal_bulan(mulai)
    while t < akhir:
        yield t
        t = _bulan_berikut(t)


def _cek_nama(path):
    nama = Path(path).name.lower()
    if nama == "xauusd_m15.csv" or any(k in nama for k in NAMA_TERSEGEL):
        raise EksporDitolak("HOLDOUT", f"nama berkas tersegel/campuran ditolak tanpa dibuka: {Path(path).name}")


def _teks_wajib(nilai, nama):
    if not isinstance(nilai, str) or nilai.strip().lower() in _PLACEHOLDER or "<" in nilai:
        raise EksporDitolak("PROVENANCE", f"{nama} wajib diisi referensi nyata (bukan placeholder)")
    return nilai.strip()


def _tulis_atomik(path, data):
    path = Path(path)
    tmp = path.with_name(path.name + ".part")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    _sync_dir(path.parent)


def _sync_dir(path):
    if os.name == "nt":
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _json(obj):
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"


def sha_alat():
    root = Path(__file__).resolve().parent
    return {nama: sha256_berkas(root / nama) for nama in _ALAT}


# ------------------------------------------------------------------ adaptor
@dataclass
class Pindaian:
    identitas: dict
    byte_masukan: int
    baris_jendela: int
    dibuang_dst: dict


class SumberTab:
    """Ekspor terminal MT5 (TAB 9 kolom). Dibaca streaming, read-only."""
    jenis = "mt5-tab"

    def __init__(self, path, zona, *, label="M1", sha256_harap=None):
        self.path = Path(path)
        self.zona = zona
        self.label = label
        self.sha256_harap = sha256_harap

    def _baris(self):
        with open(self.path, "rb") as raw:
            bom, codec, label = deteksi_encoding(raw.read(4))
            raw.seek(len(bom))
            teks = io.TextIOWrapper(raw, encoding=codec, errors="strict", newline="")
            header = teks.readline().rstrip("\r\n")
            if header != MT5_HEADER:
                raise FormatTidakSah("header MT5 berubah atau hilang")
            for nomor, line in enumerate(teks, start=2):
                line = line.rstrip("\r\n")
                if line:
                    yield nomor, line

    def _stempel(self, line):
        bagian = line.split("\t", 2)
        if len(bagian) < 3:
            raise FormatTidakSah("jumlah kolom != 9")
        return server_ke_utc(parse_stempel(bagian[0], bagian[1]), self.zona)

    def pindai(self, mulai, akhir):
        _cek_nama(self.path)
        if not self.path.is_file() or self.path.is_symlink():
            raise EksporDitolak("MASUKAN", f"berkas {self.label} tidak ada atau berupa tautan")
        if self.sha256_harap is not None and not _SHA.fullmatch(str(self.sha256_harap)):
            raise EksporDitolak("ARGUMEN", "SHA-256 harapan harus 64 hex huruf kecil")
        sha = sha256_berkas(self.path)
        if self.sha256_harap is not None and sha != self.sha256_harap:
            raise EksporDitolak("MASUKAN", f"SHA-256 {self.label} tidak sama dengan SHA keputusan D-TZ; isi tidak dibaca")
        dibuang, jumlah = {}, 0
        try:
            tzv = tzdata_version(self.zona)
            for nomor, line in self._baris():
                utc, alasan = self._stempel(line)
                if utc is None:
                    dibuang[alasan] = dibuang.get(alasan, 0) + 1
                    continue
                if not DEV_MULAI <= utc < DEV_AKHIR:
                    raise EksporDitolak("HOLDOUT", f"{self.label} baris {nomor}: stempel {_iso(utc)} di luar "
                                        "partisi development; berkas ditolak, harga tidak dibaca")
                jumlah += mulai <= utc < akhir
        except (FormatTidakSah, UnicodeDecodeError, ZonaTidakSah) as exc:
            raise EksporDitolak("FORMAT", f"{self.label}: {exc}") from exc
        ukuran = self.path.stat().st_size
        ident = {"adaptor": self.jenis, "nama": self.path.name, "byte": ukuran, "sha256": sha,
                 "sha256_terikat": self.sha256_harap is not None,
                 "zona_sumber": self.zona, "versi_tzdata": tzv}
        return Pindaian(ident, ukuran, jumlah, dibuang)

    def bar(self, mulai, akhir):
        for nomor, line in self._baris():
            utc, _ = self._stempel(line)
            if utc is None or not mulai <= utc < akhir:
                continue  # harga di luar jendela tidak pernah di-parse
            f = line.split("\t")
            if len(f) != 9:
                raise EksporDitolak("FORMAT", f"{self.label} baris {nomor}: jumlah kolom {len(f)} != 9")
            try:
                o, h, l, c = (harga(x) for x in f[2:6])
            except FormatTidakSah as exc:
                raise EksporDitolak("FORMAT", f"{self.label} baris {nomor}: {exc}") from exc
            yield Bar(utc, o, h, l, c)

    def verifikasi_ulang(self, identitas):
        if sha256_berkas(self.path) != identitas["sha256"]:
            raise EksporDitolak("MASUKAN_BERUBAH", f"SHA-256 {self.label} berubah selama ekspor")


def _plan_digest(plan):
    # Sama persis dengan scripts/mt5_history_export.plan_digest.
    payload = json.dumps(plan, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class SumberSdk:
    """Direktori akuisisi tahap Dev dari scripts/mt5_history_export.py."""
    jenis = "mt5-sdk"

    def __init__(self, root):
        self.root = Path(root)
        self.berkas = []

    def _muat(self):
        _cek_nama(self.root)
        for nama in ("plan.json", "acquisition_summary.json"):
            p = self.root / nama
            if not p.is_file() or p.is_symlink():
                raise EksporDitolak("MASUKAN", f"{nama} tidak ada di direktori akuisisi")
        try:
            plan = baca_json_ketat(self.root / "plan.json")
            ringkas = baca_json_ketat(self.root / "acquisition_summary.json")
        except (ValueError, OSError) as exc:
            raise EksporDitolak("MASUKAN", f"metadata akuisisi tidak sah: {exc}") from exc
        if plan.get("stage") != "Dev" or "m1" not in plan.get("kinds", []):
            raise EksporDitolak("IZIN", "hanya akuisisi tahap Dev dengan M1 yang diterima")
        prov = plan.get("provenance") or {}
        if (prov.get("partition") != "development" or prov.get("qualified") is not False
                or ringkas.get("provenance") != prov):
            raise EksporDitolak("PROVENANCE", "provenance plan/summary tidak cocok atau bukan development")
        if ringkas.get("plan_sha256") != _plan_digest(plan):
            raise EksporDitolak("PROVENANCE", "plan_sha256 di summary tidak cocok dengan plan.json")
        status = ringkas.get("statuses")
        if (not isinstance(status, dict) or not status or not set(status) <= STATUS_CHUNK_DITERIMA
                or ringkas.get("outcome") not in {"COMPLETE", "UNCLASSIFIED_MISSING_DATA", "EVIDENCE_REQUIRED"}):
            raise EksporDitolak("AKUISISI", f"status chunk akuisisi {status!r} belum bisa diturunkan "
                                "(jam tak terverifikasi, histori tidak stabil atau capture gagal)")
        a, b = (_utc(x.replace("+00:00", "Z"), "window_utc") for x in ringkas.get("window_utc", ["", ""]))
        if [plan.get("start"), plan.get("end")] != ringkas.get("window_utc") or not DEV_MULAI <= a < b <= DEV_AKHIR:
            raise EksporDitolak("HOLDOUT", "jendela akuisisi di luar partisi development")
        berkas, akhir_sebelum = [], None
        for e in sorted((x for x in ringkas.get("files", []) if x.get("kind") == "m1"),
                        key=lambda x: x.get("file", "")):
            m = _SDK_RAW.fullmatch(str(e.get("file")))
            if not m or m[3] != e.get("sha256"):
                raise EksporDitolak("MASUKAN", f"nama/sha berkas akuisisi tidak sah: {e.get('file')}")
            s, t = (datetime.strptime(x, "%Y%m%dT%H%MZ").replace(tzinfo=UTC) for x in m.group(1, 2))
            if not a <= s < t <= b or (akhir_sebelum and s < akhir_sebelum):
                raise EksporDitolak("HOLDOUT", f"chunk {e['file']} di luar jendela atau tumpang tindih")
            akhir_sebelum = t
            berkas.append((s, t, e))
        if not berkas:
            raise EksporDitolak("MASUKAN", "tidak ada berkas M1 di summary akuisisi")
        return plan, ringkas, berkas

    def _offset_ms(self, plan, s, t):
        from scripts.hdr2_evidence import clock_for  # satu sumber kebenaran pemetaan jam
        mapping = clock_for(plan.get("evidence", {}), s, t)
        if not mapping or type(mapping.get("source_offset_minutes")) is not int:
            raise EksporDitolak("ZONA", f"bukti jam untuk chunk {_iso(s)} tidak lengkap/ambigu")
        return mapping["source_offset_minutes"] * 60_000

    def _baris(self, s, t, e, offset):
        path = self.root / "raw" / e["file"]
        with open(path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or not {"time", "open", "high", "low", "close",
                                             "source_epoch_ms"} <= set(reader.fieldnames):
                raise EksporDitolak("FORMAT", f"kolom M1 SDK tidak dikenal di {e['file']}")
            atas = int((t - datetime(1970, 1, 1, tzinfo=UTC)).total_seconds() * 1000)
            bawah = int((s - datetime(1970, 1, 1, tzinfo=UTC)).total_seconds() * 1000)
            for nomor, row in enumerate(reader, start=2):
                try:
                    src = int(row["source_epoch_ms"])
                    if src != int(row["time"]) * 1000:
                        raise ValueError("source_epoch_ms != time*1000")
                except (TypeError, ValueError) as exc:
                    raise EksporDitolak("FORMAT", f"{e['file']} baris {nomor}: {exc}") from exc
                ms = src - offset
                if ms == atas:
                    continue  # baris batas atas inklusif SDK, milik chunk berikutnya
                if not bawah <= ms < atas:
                    raise EksporDitolak("HOLDOUT", f"{e['file']} baris {nomor}: stempel di luar chunk")
                yield nomor, ms, row

    def pindai(self, mulai, akhir):
        plan, ringkas, berkas = self._muat()
        self._plan = plan
        self.berkas = []
        jumlah, total = 0, 0
        for s, t, e in berkas:
            path = self.root / "raw" / e["file"]
            if (not path.is_file() or path.is_symlink() or path.stat().st_size != e.get("bytes")
                    or sha256_berkas(path) != e["sha256"]):
                raise EksporDitolak("MASUKAN", f"SHA/ukuran {e['file']} tidak cocok dengan summary")
            offset = self._offset_ms(plan, s, t)
            for _, ms, _ in self._baris(s, t, e, offset):
                utc = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=ms)
                if not DEV_MULAI <= utc < DEV_AKHIR:
                    raise EksporDitolak("HOLDOUT", "stempel M1 SDK di luar partisi development")
                jumlah += mulai <= utc < akhir
            total += e["bytes"]
            self.berkas.append((s, t, e, offset))
        prov = plan["provenance"]
        ident = {"adaptor": self.jenis, "plan_sha256": ringkas["plan_sha256"],
                 "berkas": [[e["file"], e["bytes"], e["sha256"]] for _, _, e, _ in self.berkas],
                 "sha256": digest([[e["file"], e["sha256"]] for _, _, e, _ in self.berkas]),
                 "byte": total, "zona_sumber": prov.get("source_zone"),
                 "pemetaan_jam": "EVIDENCE_MAPPED", "evidence_revision": ringkas.get("evidence_revision"),
                 "mandat_akuisisi": prov.get("mandate_id"), "retensi_akuisisi": prov.get("retention_ref"),
                 "outcome_akuisisi": ringkas.get("outcome"), "status_chunk": ringkas["statuses"],
                 "cakupan_akuisisi_terverifikasi": ringkas.get("outcome") == "COMPLETE"}
        return Pindaian(ident, total, jumlah, {})

    def bar(self, mulai, akhir):
        for s, t, e, offset in self.berkas:
            if t <= mulai or s >= akhir:
                continue
            for nomor, ms, row in self._baris(s, t, e, offset):
                utc = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=ms)
                if not mulai <= utc < akhir:
                    continue
                try:
                    o, h, l, c = (harga(row[k]) for k in ("open", "high", "low", "close"))
                except FormatTidakSah as exc:
                    raise EksporDitolak("FORMAT", f"{e['file']} baris {nomor}: {exc}") from exc
                yield Bar(utc, o, h, l, c)

    def verifikasi_ulang(self, identitas):
        for _, _, e, _ in self.berkas:
            if sha256_berkas(self.root / "raw" / e["file"]) != e["sha256"]:
                raise EksporDitolak("MASUKAN_BERUBAH", f"SHA-256 {e['file']} berubah selama ekspor")


# ------------------------------------------------------------------ inti
def _per_bulan(bars, statistik):
    """Dedup + cek urutan, lalu kelompokkan per bulan UTC. Hanya satu bulan di memori."""
    bulan, isi, sebelum = None, [], None
    for b in bars:
        if sebelum is not None:
            if b.ts == sebelum.ts:
                if (b.open, b.high, b.low, b.close) != (sebelum.open, sebelum.high, sebelum.low, sebelum.close):
                    raise EksporDitolak("DUPLIKAT", f"duplikat bertentangan pada {_iso(b.ts)}")
                statistik["duplikat_identik"] += 1
                continue
            if b.ts < sebelum.ts:
                raise EksporDitolak("URUTAN", f"urutan mundur pada {_iso(b.ts)}")
        sebelum = b
        kunci = _awal_bulan(b.ts)
        if kunci != bulan:
            if isi:
                yield bulan, isi
            bulan, isi = kunci, []
        isi.append(b)
    if isi:
        yield bulan, isi


class _Intip:
    def __init__(self, it):
        self.it, self.kepala = iter(it), None
        self._maju()

    def _maju(self):
        self.kepala = next(self.it, None)

    def ambil(self, bulan):
        if self.kepala is not None and self.kepala[0] < bulan:
            raise EksporDitolak("URUTAN", "data bulan sebelumnya muncul terlambat")
        if self.kepala is not None and self.kepala[0] == bulan:
            isi = self.kepala[1]
            self._maju()
            return isi
        return []


def _csv_bulan(rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(KOLOM)
    for r in rows:
        w.writerow((_iso(r.ts), *(format(v, "f") for v in (r.open, r.high, r.low, r.close)),
                    r.n_m1, r.n_diharapkan, r.status))
    return buf.getvalue().encode("utf-8")


def _bandingkan(m15, ref):
    idx = {}
    for b in ref:
        if b.ts.minute % 15 or b.ts.second or b.ts in idx:
            raise EksporDitolak("REFERENSI", f"stempel referensi M15 tidak sah/duplikat {_iso(b.ts)}")
        idx[b.ts] = (b.open, b.high, b.low, b.close)
    lengkap = {r.ts: (r.open, r.high, r.low, r.close) for r in m15 if r.status == "LENGKAP"}
    sama = lengkap.keys() & idx.keys()
    beda = sorted(t for t in sama if lengkap[t] != idx[t])
    return {"dibandingkan": len(sama), "selisih": len(beda),
            "selisih_contoh": [_iso(t) for t in beda[:20]],
            "tanpa_referensi": len(lengkap.keys() - idx.keys()),
            "referensi_tanpa_m1_lengkap": len(idx.keys() - lengkap.keys())}


def _proses_bulan(keluar, bulan, bars, a, b, penutupan, ref):
    cek = periksa_m1(bars, a, b, penutupan)
    fatal = sorted({t.kode for t in cek.temuan} & TEMUAN_FATAL)
    if fatal:
        contoh = next(t for t in cek.temuan if t.kode in TEMUAN_FATAL)
        raise EksporDitolak("INTEGRITAS", f"{fatal} mis. {contoh.kode} {_iso(contoh.ts) if contoh.ts else ''}")
    gap = [t for t in cek.temuan if t.kode == "GAP_TIDAK_TERKLASIFIKASI"]
    ringkas = {
        "bulan": f"{bulan:%Y-%m}", "jendela_utc": [_iso(a), _iso(b)], "bar_m1": len(bars),
        "menit_diharapkan": cek.menit_diharapkan, "menit_hilang": cek.menit_hilang,
        "rasio_hilang": round(cek.menit_hilang / cek.menit_diharapkan, 6) if cek.menit_diharapkan else None,
        "temuan": cek.kode(),
        "gap": [[_iso(t.ts), int(t.detail.split()[0])] for t in sorted(gap, key=lambda t: t.ts)][:MAKS_DAFTAR],
        "berkas": {},
    }
    frames = {}
    for tf in TIMEFRAME:
        rows = agregasi(bars, tf, a, b, penutupan)
        frames[tf] = rows
        data = _csv_bulan(rows)
        rel = f"M{tf}/{bulan:%Y-%m}.csv"
        (keluar / f"M{tf}").mkdir(exist_ok=True)
        _tulis_atomik(keluar / rel, data)
        status = {}
        for r in rows:
            status[r.status] = status.get(r.status, 0) + 1
        ringkas["berkas"][f"M{tf}"] = {"path": rel, "byte": len(data),
                                      "sha256": hashlib.sha256(data).hexdigest(),
                                      "baris": len(rows), "status": status}
    if ref is not None:
        ringkas["banding_m15"] = _bandingkan(frames[15], ref)
    return ringkas


def _verifikasi_berkas(keluar, ringkas):
    for info in ringkas["berkas"].values():
        p = keluar / info["path"]
        if (not p.is_file() or p.is_symlink() or p.stat().st_size != info["byte"]
                or sha256_berkas(p) != info["sha256"]):
            raise EksporDitolak("RESUME", f"berkas {info['path']} berubah sejak checkpoint; tinjau manual")


def _muat_penutupan(path):
    if not path:
        return [], None
    _cek_nama(path)
    doc = baca_json_ketat(path)
    hasil = []
    for e in doc.get("penutupan", []):
        a, b = _utc(e.get("mulai"), "penutupan.mulai"), _utc(e.get("akhir"), "penutupan.akhir")
        _teks_wajib(e.get("bukti"), "penutupan.bukti")
        if not DEV_MULAI <= a < b <= DEV_AKHIR:
            raise EksporDitolak("ARGUMEN", "penutupan di luar partisi development")
        hasil.append((a, b))
    return hasil, sha256_berkas(path)


def ekspor_dev(sumber, keluar, *, mulai=DEV_MULAI, akhir=DEV_AKHIR, mandat_id, hak_simpan_ref,
               bukti_zona, penutupan_path=None, referensi=None, lanjut=False,
               cadangan_byte=512 * 2**20, _ruang_bebas=None):
    """Jalankan ekspor. Kembalikan manifest. Lempar EksporDitolak bila ditolak."""
    mulai, akhir = _utc(mulai, "mulai"), _utc(akhir, "akhir")
    if not DEV_MULAI <= mulai < akhir <= DEV_AKHIR:
        raise EksporDitolak("HOLDOUT", f"jendela harus di dalam [{_iso(DEV_MULAI)}, {_iso(DEV_AKHIR)})")
    if mulai != _awal_bulan(mulai) or akhir != _awal_bulan(akhir):
        raise EksporDitolak("ARGUMEN", "mulai/akhir harus awal bulan 00:00Z")
    prov = {"mandat_id": _teks_wajib(mandat_id, "mandat_id"),
            "hak_simpan_ref": _teks_wajib(hak_simpan_ref, "hak_simpan_ref"),
            "bukti_zona": _teks_wajib(bukti_zona, "bukti_zona")}
    keluar = Path(keluar)
    _cek_nama(keluar)
    if keluar.exists() and not lanjut:
        raise EksporDitolak("KELUARAN", "direktori keluaran sudah ada; pakai --lanjut atau direktori baru")
    if lanjut and not (keluar / "identitas.json").is_file():
        raise EksporDitolak("RESUME", "tidak ada run sebelumnya untuk dilanjutkan")
    penutupan, sha_penutupan = _muat_penutupan(penutupan_path)

    # 1. Pemindaian penuh SEBELUM ada artefak: batas partisi, format, SHA.
    pindai = sumber.pindai(mulai, akhir)
    pindai_ref = referensi.pindai(mulai, akhir) if referensi is not None else None
    identitas = {
        "versi_format": VERSI_FORMAT, "partisi": "development", "sisi_harga": "BID",
        "jendela_utc": [_iso(mulai), _iso(akhir)], "masukan": pindai.identitas,
        "referensi_m15": pindai_ref.identitas if pindai_ref else None,
        "penutupan_sha256": sha_penutupan, "provenance": prov, "sha256_alat": sha_alat(),
        "timeframe": [f"M{tf}" for tf in TIMEFRAME],
    }
    id_sha = digest(identitas)

    # 2. Admisi storage (estimasi atas: keluaran < 35% M1) + cadangan.
    perlu = math.ceil(pindai.byte_masukan * 0.35) + cadangan_byte
    induk = keluar if keluar.exists() else keluar.parent
    if not induk.is_dir():
        raise EksporDitolak("KELUARAN", f"direktori induk {induk} tidak ada")
    bebas = _ruang_bebas if _ruang_bebas is not None else shutil.disk_usage(induk).free
    if bebas < perlu:
        raise EksporDitolak("STORAGE", f"ruang bebas {bebas} byte < perlu {perlu} byte")

    # 3. Identitas run + resume.
    if lanjut:
        lama = baca_json_ketat(keluar / "identitas.json")
        if lama.get("identitas_sha256") != id_sha:
            raise EksporDitolak("RESUME", "identitas run berubah (masukan/zona/mandat/alat); buat run baru")
    else:
        keluar.mkdir()
        _tulis_atomik(keluar / "identitas.json", _json({**identitas, "identitas_sha256": id_sha}))
    (keluar / "checkpoint").mkdir(exist_ok=True)
    for sisa in keluar.rglob("*.part"):
        sisa.unlink()

    statistik = {"duplikat_identik": 0}
    m1 = _Intip(_per_bulan(sumber.bar(mulai, akhir), statistik))
    ref = _Intip(_per_bulan(referensi.bar(mulai, akhir), {"duplikat_identik": 0})) if referensi else None
    bulan_ringkas, dilanjutkan = [], 0
    for bulan in daftar_bulan(mulai, akhir):
        a, b = max(mulai, bulan), min(akhir, _bulan_berikut(bulan))
        bars = m1.ambil(bulan)
        ref_bulan = ref.ambil(bulan) if ref else None
        cp = keluar / "checkpoint" / f"{bulan:%Y-%m}.json"
        if cp.is_file():
            ringkas = baca_json_ketat(cp)
            if ringkas.get("identitas_sha256") != id_sha:
                raise EksporDitolak("RESUME", f"checkpoint {cp.name} milik run lain")
            _verifikasi_berkas(keluar, ringkas)
            dilanjutkan += 1
        else:
            ringkas = {**_proses_bulan(keluar, bulan, bars, a, b, penutupan, ref_bulan),
                       "identitas_sha256": id_sha}
            _tulis_atomik(cp, _json(ringkas))
        bulan_ringkas.append(ringkas)

    # 4. Masukan harus tetap sama setelah dibaca.
    sumber.verifikasi_ulang(pindai.identitas)
    if referensi is not None:
        referensi.verifikasi_ulang(pindai_ref.identitas)

    total = {"bar_m1": 0, "menit_diharapkan": 0, "menit_hilang": 0, "gap": 0,
             "duplikat_identik_dibuang": statistik["duplikat_identik"],
             "dibuang_dst": pindai.dibuang_dst, "bar_di_luar_sesi": 0,
             "M5": {}, "M15": {}}
    for r in bulan_ringkas:
        for k in ("bar_m1", "menit_diharapkan", "menit_hilang"):
            total[k] += r[k]
        total["gap"] += r["temuan"].get("GAP_TIDAK_TERKLASIFIKASI", 0)
        total["bar_di_luar_sesi"] += r["temuan"].get("BAR_DI_LUAR_SESI", 0)
        for tf in ("M5", "M15"):
            for st, n in r["berkas"][tf]["status"].items():
                total[tf][st] = total[tf].get(st, 0) + n
    total["rasio_hilang"] = (round(total["menit_hilang"] / total["menit_diharapkan"], 6)
                             if total["menit_diharapkan"] else None)
    if total["bar_m1"] != pindai.baris_jendela - statistik["duplikat_identik"]:
        raise EksporDitolak("INTEGRITAS", "jumlah bar terproses tidak sama dengan hasil pemindaian")
    banding = None
    if referensi is not None:
        banding = {k: sum(r["banding_m15"][k] for r in bulan_ringkas)
                   for k in ("dibandingkan", "selisih", "tanpa_referensi", "referensi_tanpa_m1_lengkap")}
    bersih = (pindai.identitas.get("cakupan_akuisisi_terverifikasi", True) and not total["gap"] and not total["dibuang_dst"] and not total["bar_di_luar_sesi"]
              and set(total["M5"]) <= {"LENGKAP"} and set(total["M15"]) <= {"LENGKAP"}
              and not (banding and banding["selisih"]))
    manifest = {
        "identitas_sha256": id_sha, "identitas": identitas, "qualified": False,
        "status": "SELESAI_TANPA_TEMUAN" if bersih else "SELESAI_DENGAN_TEMUAN",
        "catatan": "Turunan diagnostik development. Bukan data qualified; tidak untuk validasi/holdout.",
        "git_sha": _git_sha(), "bulan_dilanjutkan": dilanjutkan, "cakupan": total,
        "banding_m15": banding if referensi is not None else "PENDING",
        "bulan": [{k: v for k, v in r.items() if k != "identitas_sha256"} for r in bulan_ringkas],
    }
    data = _json(manifest)
    _tulis_atomik(keluar / "MANIFEST.json", data)
    sums = [(info["sha256"], info["path"]) for r in bulan_ringkas for info in r["berkas"].values()]
    sums += [(sha256_berkas(keluar / "identitas.json"), "identitas.json"),
             (hashlib.sha256(data).hexdigest(), "MANIFEST.json")]
    _tulis_atomik(keluar / "SHA256SUMS", "".join(f"{s}  {p}\n" for s, p in sorted(sums, key=lambda x: x[1])).encode())
    return manifest


def verifikasi(keluar):
    """Verifikasi ulang SHA-256 semua artefak terhadap SHA256SUMS dan MANIFEST. Kembalikan jumlah berkas."""
    keluar = Path(keluar)
    try:
        baris = (keluar / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
        manifest = baca_json_ketat(keluar / "MANIFEST.json")
        ident = baca_json_ketat(keluar / "identitas.json")
    except (OSError, ValueError) as exc:
        raise EksporDitolak("VERIFIKASI", f"artefak inti hilang/rusak: {exc}") from exc
    tercatat = {}
    for line in baris:
        sha, _, rel = line.partition("  ")
        if not _SHA.fullmatch(sha) or not rel or ".." in Path(rel).parts or Path(rel).is_absolute():
            raise EksporDitolak("VERIFIKASI", f"baris SHA256SUMS tidak sah: {line!r}")
        tercatat[rel] = sha
    harap = {info["path"]: info["sha256"] for r in manifest["bulan"] for info in r["berkas"].values()}
    if any(tercatat.get(k) != v for k, v in harap.items()):
        raise EksporDitolak("VERIFIKASI", "SHA256SUMS tidak cocok dengan MANIFEST")
    if ident.get("identitas_sha256") != manifest.get("identitas_sha256") or manifest.get("qualified") is not False:
        raise EksporDitolak("VERIFIKASI", "identitas/qualified tidak konsisten")
    for rel, sha in tercatat.items():
        p = keluar / rel
        if not p.is_file() or p.is_symlink() or sha256_berkas(p) != sha:
            raise EksporDitolak("VERIFIKASI", f"SHA-256 {rel} tidak cocok")
    return len(tercatat)


__all__ = ["EksporDitolak", "SumberSdk", "SumberTab", "ekspor_dev", "verifikasi"]
