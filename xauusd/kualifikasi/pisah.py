"""Pemisahan fisik partisi non-holdout dari ekspor MT5 (D-01), fail-closed.

Catatan bukti (laporan native R2 12 Des): berkas campuran `XAUUSD_M15.csv`
(df7bcb69…, 2023-01-03 → 2026-12-08 server) berisi VALIDASI 2023–2024 dan HOLDOUT.
Berkas development 2020–2022 (335d2db9…, a5d935ee…) sudah terpisah. Jadi alat ini
mendukung dua tujuan: `development` [2020, 2023) dan `validation` [2023, 2025).
Tujuan `holdout` selalu ditolak.

Aturan:
- Butuh mandat JSON. Mandat data asli (`sintetis: false`) juga butuh flag
  `mandat_asli=True` dari pemanggil, `tanda_tangan_ref` dan reviewer yang berbeda
  dari pemberi mandat. Tanpa itu: ditolak sebelum berkas dibuka.
- Plafon keras akhir jendela = 2023-01-01 00:00 UTC (batas development 03C/v2).
- Sumber hanya dibuka read-only. SHA sebelum dan sesudah harus sama dengan mandat.
- Pembacaan baris BERHENTI pada bar pertama yang selesai sesudah batas akhir; kolom
  harga di luar jendela tidak pernah di-parse dan tidak pernah ditulis.
- Tidak ada overwrite: direktori keluaran harus belum ada. Gagal = keluaran
  yang dibuat proses ini dihapus, sumber tidak disentuh.
- Teks baris (string desimal, CRLF, encoding + BOM) dipertahankan apa adanya.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import io
import os
import re
from pathlib import Path
import shutil
import subprocess

from .bar import MT5_HEADER, FormatTidakSah, deteksi_encoding, harga, parse_stempel
from .manifest import baca_json_ketat, digest, kanonik, sha256_berkas
from .waktu import ZonaTidakSah, server_ke_utc, tzdata_version

UTC = timezone.utc
PARTISI = {
    "development": (datetime(2020, 1, 1, tzinfo=UTC), datetime(2023, 1, 1, tzinfo=UTC)),
    "validation": (datetime(2023, 1, 1, tzinfo=UTC), datetime(2025, 1, 1, tzinfo=UTC)),
}
PLAFON_DEVELOPMENT = PARTISI["development"][1]
AWAL_HOLDOUT = datetime(2025, 1, 1, tzinfo=UTC)
FIELD_MANDAT = ("mandat_id", "tujuan", "sumber_sha256", "zona", "encoding",
                "timeframe_menit", "jendela_utc", "kedaluwarsa_utc", "tindakan",
                "sintetis", "diberikan_oleh", "reviewer")
REPO = Path(__file__).resolve().parents[2]


class PemisahanDitolak(Exception):
    def __init__(self, kategori, pesan):
        super().__init__(f"{kategori}: {pesan}")
        self.kategori = kategori


def _utc(s, nama):
    if not isinstance(s, str) or not s.endswith("Z"):
        raise PemisahanDitolak("METADATA", f"{nama} harus ISO-8601 UTC berakhiran Z")
    try:
        return datetime.fromisoformat(s[:-1] + "+00:00")
    except ValueError as exc:
        raise PemisahanDitolak("METADATA", f"{nama} tidak sah: {s}") from exc


def validasi_mandat(m, *, zona, mandat_asli, sekarang):
    hilang = [k for k in FIELD_MANDAT if k not in m or m[k] in (None, "", [])]
    if hilang:
        raise PemisahanDitolak("METADATA", f"field mandat hilang: {', '.join(hilang)}")
    ident = m["mandat_id"]
    if (not isinstance(ident, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", ident)
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", ident, re.I)):
        raise PemisahanDitolak("METADATA", "mandat_id bukan nama berkas aman")
    if m["tujuan"] not in PARTISI:
        raise PemisahanDitolak("IZIN", f"tujuan {m['tujuan']!r} ditolak; hanya development/validation")
    wajib = {"hash_sumber", "pisah_" + m["tujuan"]}
    if not isinstance(m["tindakan"], list) or not wajib <= set(m["tindakan"]):
        raise PemisahanDitolak("IZIN", f"tindakan wajib {sorted(wajib)} tidak diizinkan")
    if m["tujuan"] == "validation" and not m.get("persetujuan_validasi_ref"):
        raise PemisahanDitolak("IZIN", "partisi validasi butuh persetujuan_validasi_ref terpisah")
    if not isinstance(m["sintetis"], bool):
        raise PemisahanDitolak("METADATA", "sintetis harus boolean")
    if not m["sintetis"]:
        if not mandat_asli:
            raise PemisahanDitolak("IZIN", "data asli butuh flag --mandat-asli dari kustodian")
        if not m.get("tanda_tangan_ref"):
            raise PemisahanDitolak("IZIN", "data asli butuh tanda_tangan_ref owner")
        if m["reviewer"] == m["diberikan_oleh"]:
            raise PemisahanDitolak("IZIN", "reviewer harus berbeda dari pemberi mandat")
    if m["zona"] != zona:
        raise PemisahanDitolak("METADATA", f"zona argumen {zona!r} != zona mandat {m['zona']!r}")
    if type(m["timeframe_menit"]) is not int or m["timeframe_menit"] not in (1, 5, 15):
        raise PemisahanDitolak("METADATA", "timeframe_menit harus 1, 5 atau 15")
    j = m["jendela_utc"]
    if not isinstance(j, dict) or set(j) != {"mulai", "akhir"}:
        raise PemisahanDitolak("METADATA", "jendela_utc harus {mulai, akhir}")
    mulai, akhir = _utc(j["mulai"], "jendela.mulai"), _utc(j["akhir"], "jendela.akhir")
    lo, hi = PARTISI[m["tujuan"]]
    if not (lo <= mulai < akhir <= hi):
        raise PemisahanDitolak("PARTISI", f"jendela {m['tujuan']} harus di dalam "
                                          f"[{lo.date()}, {hi.date()}) UTC")
    if any(t.second or t.microsecond or t.minute % m["timeframe_menit"] for t in (mulai, akhir)):
        raise PemisahanDitolak("WAKTU", "jendela tidak sejajar timeframe")
    assert akhir <= AWAL_HOLDOUT
    if _utc(m["kedaluwarsa_utc"], "kedaluwarsa_utc") <= sekarang:
        raise PemisahanDitolak("IZIN", "mandat kedaluwarsa")
    return mulai, akhir


def _git_sha():
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True,
                              text=True, timeout=5, check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return None


def pisah(sumber, mandat_path, keluar, *, zona, mandat_asli=False, sekarang=None):
    sekarang = sekarang or datetime.now(UTC)
    sumber, keluar = Path(sumber), Path(keluar)
    try:
        mandat = baca_json_ketat(mandat_path)
    except (ValueError, OSError) as exc:
        raise PemisahanDitolak("METADATA", f"mandat tidak terbaca: {exc}") from exc
    mulai, akhir = validasi_mandat(mandat, zona=zona, mandat_asli=mandat_asli, sekarang=sekarang)
    if mandat["sintetis"] and "SINTETIS" not in sumber.name.upper():
        raise PemisahanDitolak("IZIN", "mandat sintetis hanya untuk berkas bernama *SINTETIS*")
    if sumber.is_symlink() or not sumber.is_file():
        raise PemisahanDitolak("METADATA", "sumber harus berkas biasa, bukan link")
    if keluar.exists():
        raise PemisahanDitolak("OVERWRITE", f"{keluar} sudah ada — tidak menimpa")
    if not keluar.parent.is_dir():
        raise PemisahanDitolak("METADATA", "induk direktori keluaran tidak ada")
    keluar_abs = keluar.resolve()
    if keluar_abs == REPO or REPO in keluar_abs.parents:
        raise PemisahanDitolak("PARTISI", "keluaran di dalam checkout Git ditolak (data tidak di-commit)")
    if sumber.resolve().parent == keluar_abs.parent and sumber.resolve() == keluar_abs:
        raise PemisahanDitolak("OVERWRITE", "keluaran sama dengan sumber")
    try:
        server_ke_utc(datetime(2021, 1, 4), zona)
        versi_zona = tzdata_version(zona)
    except ZonaTidakSah as exc:
        raise PemisahanDitolak("METADATA", str(exc)) from exc
    st0 = sumber.stat()
    sha0 = sha256_berkas(sumber)
    if sha0 != mandat["sumber_sha256"]:
        raise PemisahanDitolak("DIGEST", "SHA sumber tidak cocok dengan mandat")

    lebar = timedelta(minutes=mandat["timeframe_menit"])
    keluar.mkdir(mode=0o700)
    tmp = keluar / ".sedang-ditulis"
    try:
        hasil = _salin_jendela(sumber, tmp, mandat, zona, mulai, akhir, lebar)
        sha1 = sha256_berkas(sumber)
        st1 = sumber.stat()
        if sha1 != sha0 or (st1.st_size, st1.st_mtime_ns) != (st0.st_size, st0.st_mtime_ns):
            raise PemisahanDitolak("DIGEST", "sumber berubah selama pemisahan")
        nama = f"{mandat['mandat_id']}.{mandat['tujuan']}.csv"
        final = keluar / nama
        # Publikasi eksklusif, tanpa mengganti tujuan yang sudah ada.
        os.link(tmp, final)
        tmp.unlink()
        sha_keluar = sha256_berkas(final)
        if sha_keluar != hasil["sha256"]:
            raise PemisahanDitolak("DIGEST", "byte keluaran berbeda dari bar yang disalin")
        os.chmod(final, 0o444)
        manifest = {
            "jenis": "xauusd-kualifikasi/pemisahan/v1",
            "tujuan": mandat["tujuan"],
            "mandat_id": mandat["mandat_id"],
            "mandat_digest": digest(mandat),
            "sintetis": mandat["sintetis"],
            "sumber": {"sha256": sha0, "ukuran": st0.st_size},
            "keluaran": {"berkas": nama, **hasil},
            "identik_dengan_sumber": sha_keluar == sha0,
            "zona": zona,
            "versi_tzdata": versi_zona,
            "jendela_utc": mandat["jendela_utc"],
            "timeframe_menit": mandat["timeframe_menit"],
            "versi_alat": _git_sha(),
            "catatan_paparan": ("seluruh byte sumber dibaca untuk hash; parser berhenti di bar "
                                "pertama sesudah batas, buffer baca (<=64 KiB) sesudah batas "
                                "di-decode di memori tetapi tidak di-parse/ditulis"),
        }
        manifest["manifest_digest"] = digest(manifest)
        with open(keluar / "manifest.json", "xb") as f:
            f.write(kanonik(manifest) + b"\n")
        return manifest
    except BaseException:
        shutil.rmtree(keluar, ignore_errors=True)
        raise


def _salin_jendela(sumber, tmp, mandat, zona, mulai, akhir, lebar):
    with open(sumber, "rb") as fb:
        awal = fb.read(4)
        bom, codec, label = deteksi_encoding(awal)
        if label != mandat["encoding"]:
            raise PemisahanDitolak("SKEMA", f"encoding {label} != mandat {mandat['encoding']}")
        fb.seek(len(bom))
        teks = io.TextIOWrapper(fb, encoding=codec, errors="strict", newline="")
        n_sebelum = n_tulis = 0
        sebelum = pertama = terakhir = None
        berurutan = False
        berhenti = "EOF"
        with open(tmp, "xb") as out:
            disalin = hashlib.sha256()

            def tulis(data):
                disalin.update(data)
                out.write(data)

            tulis(bom)
            header = teks.readline()
            if header.rstrip("\r\n") != MT5_HEADER:
                raise PemisahanDitolak("SKEMA", "header MT5 berubah")
            tulis(header.encode(codec))
            for nomor, line in enumerate(teks, start=2):
                isi = line.rstrip("\r\n")
                if not isi:
                    raise PemisahanDitolak("SKEMA", f"baris kosong di {nomor}")
                f = isi.split("\t")
                try:
                    server = parse_stempel(f[0], f[1] if len(f) > 1 else "")
                except FormatTidakSah as exc:
                    raise PemisahanDitolak("WAKTU", f"baris {nomor}: {exc}") from exc
                utc, alasan = server_ke_utc(server, zona)
                if utc is None:
                    raise PemisahanDitolak("WAKTU", f"baris {nomor}: {alasan} tanpa bukti offset")
                if sebelum is not None and utc <= sebelum:
                    raise PemisahanDitolak("WAKTU", f"baris {nomor}: urutan mundur/duplikat")
                sebelum = utc
                if utc + lebar > akhir:
                    berhenti = "BATAS_AKHIR"
                    break
                if utc < mulai:
                    n_sebelum += 1
                    continue
                if utc.second or utc.microsecond or utc.minute % mandat["timeframe_menit"]:
                    raise PemisahanDitolak("WAKTU", f"baris {nomor}: tidak sejajar timeframe")
                if terakhir is not None and utc - terakhir == lebar:
                    berurutan = True
                if len(f) != 9:
                    raise PemisahanDitolak("SKEMA", f"baris {nomor}: {len(f)} kolom")
                try:
                    o, h, l, c = (harga(x) for x in f[2:6])
                    for x in f[6:9]:
                        if not x.isdigit():
                            raise FormatTidakSah(f"kolom integer rusak {x!r}")
                except FormatTidakSah as exc:
                    raise PemisahanDitolak("SKEMA", f"baris {nomor}: {exc}") from exc
                if not (l <= min(o, c) and h >= max(o, c)):
                    raise PemisahanDitolak("SKEMA", f"baris {nomor}: OHLC tidak konsisten")
                tulis(line.encode(codec))
                n_tulis += 1
                pertama = pertama or utc
                terakhir = utc
            out.flush()
            os.fsync(out.fileno())
        teks.detach()
    if n_tulis == 0:
        raise PemisahanDitolak("PARTISI", "tidak ada bar di dalam jendela")
    # Tanpa pasangan berurutan, M1/M5 bisa sebenarnya M5/M15 dengan celah.
    if mandat["timeframe_menit"] < 15 and not berurutan:
        raise PemisahanDitolak("WAKTU", "jarak bar tidak membuktikan timeframe")
    assert terakhir + lebar <= akhir  # tidak pernah ada bar holdout di keluaran
    return {"sha256": disalin.hexdigest(), "jumlah_bar": n_tulis, "bar_sebelum_jendela": n_sebelum,
            "bar_pertama_utc": pertama.isoformat(), "bar_terakhir_utc": terakhir.isoformat(),
            "berhenti": berhenti}
