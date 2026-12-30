"""DFII10 dari ALFRED: angka pertama, waktu boleh pakai, dan perubahan untuk sinyal (rencana §2.1 dan §2.2).

    python -m xauusd.riset_h3.dfii10 --tahap penemuan --dfii10 <csv> --sha-dfii10 <64 hex>

Perintah itu hanya menampilkan jumlah per tahun, tidak pernah angka atau arahnya, dan dijalankan sebelum
berkas harga dibuka. Setiap unduhan DFII10 butuh izin tertulis owner.

Bentuk berkas: CSV "semua pengamatan menurut tanggal versi", satu kolom per versi. Boleh beberapa berkas
bila ALFRED memecah kolomnya; `--dfii10` dan `--sha-dfii10` lalu diulang dengan urutan yang sama::

    observation_date,DFII10_20100104,DFII10_20100105
    2010-01-04,,1.23

Sel kosong atau "." = belum ada angka di versi itu. Pesan kesalahan menyebut baris dan kolom, bukan isinya.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pandas as pd

from ..diagnostik import sha256_file
from ..konsol import amankan
from ..riset_h1.kalender import KalenderTidakSah
from ..riset_h1.tahap import TAHAP, Ditolak, Tahap
from ..riset_h1.waktu import LONDON, NEW_YORK, jam
from .kalender import BAR_ENTRY, HARI_TRADING, JAM_PAKAI, LiburFederal, muat_federal

SERI = "DFII10"
TOLERANSI_UJUNG = timedelta(days=7)
MAKS_UMUR_HARI = 6
MAKS_TIDAK_TERSEDIA = 10  # persen, gabungan tidak diketahui dan terlambat
_ANGKA = re.compile(r"-?(\d+(\.\d{1,2})?|\.\d{1,2})")


@dataclass(frozen=True)
class Varian:
    nama: str
    mundur: int      # berapa pengamatan sebelum D
    min_bp: int
    maks_jarak: int  # hari kalender antara D dan pembandingnya


VARIAN = {v.nama: v for v in (Varian("h3-a", 1, 2, 5), Varian("h3-b", 5, 5, 12))}


@dataclass(frozen=True)
class Angka:
    tanggal: date
    bp: int | None                 # None = versi pertamanya tidak diketahui
    versi: date | None
    terbit_jadwal: date
    boleh_pakai: pd.Timestamp | None  # UTC

    @property
    def terlambat(self) -> bool:
        return self.versi is not None and self.versi > self.terbit_jadwal


def waktu_pakai(versi: date, terbit_jadwal: date) -> pd.Timestamp:
    """§2.2 butir 1: 18.00 New York di yang lebih lambat dari hari terbit jadwal dan tanggal versi."""
    return jam(max(versi, terbit_jadwal), JAM_PAKAI, NEW_YORK)


def _baca_berkas(path: Path) -> tuple[list[date], dict[date, dict[date, int]]]:
    """(tanggal versi, tanggal pengamatan -> {versi: basis poin}). Sel kosong tidak disimpan."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        baris = list(csv.reader(f))
    if not baris or not baris[0] or baris[0][0].strip() != "observation_date":
        raise Ditolak(f"{path.name}: kolom pertama harus observation_date")
    versi = []
    for k, nama in enumerate(baris[0][1:], 2):
        cocok = re.fullmatch(rf"{SERI}_(\d{{8}})", nama.strip())
        try:
            versi.append(datetime.strptime(cocok[1], "%Y%m%d").date())
        except (TypeError, ValueError) as exc:
            raise Ditolak(f"{path.name}: judul kolom {k} bukan {SERI}_TTTTBBHH") from exc
    if not versi or len(set(versi)) != len(versi):
        raise Ditolak(f"{path.name}: tidak ada kolom versi, atau ada versi yang ganda")
    isi: dict[date, dict[date, int]] = {}
    for n, sel in enumerate(baris[1:], 2):
        if len(sel) != len(versi) + 1:
            raise Ditolak(f"{path.name} baris {n}: jumlah kolom tidak sama dengan judulnya")
        try:
            d = date.fromisoformat(sel[0].strip())
        except ValueError as exc:
            raise Ditolak(f"{path.name} baris {n}: tanggal pengamatan tidak sah") from exc
        if d in isi:
            raise Ditolak(f"{path.name} baris {n}: tanggal pengamatan ganda")
        isi[d] = {}
        for k, (v, teks) in enumerate(zip(versi, sel[1:]), 2):
            teks = teks.strip()
            if teks in ("", "."):
                continue
            if not _ANGKA.fullmatch(teks):
                raise Ditolak(f"{path.name} baris {n} kolom {k}: bukan angka persen dengan paling banyak dua desimal")
            isi[d][v] = int(Decimal(teks) * 100)
    return versi, isi


def muat(paths, tahap: Tahap, federal: LiburFederal) -> list[Angka]:
    """Semua pengamatan satu tahap menurut tanggal, dengan angka pertama yang tidak kosong."""
    mulai, akhir = tahap.mulai.date(), tahap.akhir.date()
    federal.periksa_cakupan(mulai, akhir)
    semua: set[date] = set()
    gabung: dict[date, dict[date, int]] = {}
    for p in paths:
        versi, isi = _baca_berkas(Path(p))
        if semua & set(versi):
            raise Ditolak(f"{Path(p).name}: ada versi yang juga ada di berkas lain")
        semua |= set(versi)
        for d, nilai in isi.items():
            gabung.setdefault(d, {}).update(nilai)
    luar = [d for d in (*semua, *gabung) if not mulai <= d < akhir]
    if luar or not gabung:
        raise Ditolak(f"DFII10: {len(luar)} tanggal pengamatan atau versi di luar tahap {tahap.nama}, atau berkas "
                      f"kosong. Berkas harus hanya berisi {mulai} s.d. sebelum {akhir}.")
    tertua = min(semua)
    hasil = []
    for d in sorted(gabung):
        nilai = gabung[d]
        if not nilai:
            continue  # kosong di semua versi: bukan pengamatan
        v = min(nilai)
        if v < d:
            raise Ditolak(f"DFII10: pengamatan {d} sudah ada di versi {v}, sebelum tanggalnya")
        terbit = federal.hari_terbit(d)
        # §2.2 butir 4: waktu munculnya tidak terlihat. T5: versi di tanggal pengamatannya sendiri tidak
        # dipercaya, dan versi berikutnya tidak menjadi pengganti.
        if v in (tertua, d):
            hasil.append(Angka(d, None, None, terbit, None))
        else:
            hasil.append(Angka(d, nilai[v], v, terbit, waktu_pakai(v, terbit)))
    ujung = [mulai + TOLERANSI_UJUNG, akhir - TOLERANSI_UJUNG]
    if not hasil or max(tertua, hasil[0].tanggal) > ujung[0] or min(max(semua), hasil[-1].tanggal) < ujung[1]:
        raise Ditolak(f"DFII10 tidak menutup seluruh tahap {tahap.nama} (toleransi {TOLERANSI_UJUNG.days} hari)")
    return hasil


def ketersediaan(angka: list[Angka], federal: LiburFederal) -> dict:
    """Jumlah per tahun saja (§2.2 butir 5). Tidak memuat angka atau arahnya."""
    kosong = {"pengamatan": 0, "versi_tidak_diketahui": 0, "terlambat": 0, "hari_kerja_tanpa_pengamatan": 0}
    per_tahun = {str(t): dict(kosong) for t in range(angka[0].tanggal.year, angka[-1].tanggal.year + 1)}
    ada = {a.tanggal for a in angka}
    for a in angka:
        t = per_tahun[str(a.tanggal.year)]
        t["pengamatan"] += 1
        t["versi_tidak_diketahui"] += a.versi is None
        t["terlambat"] += a.terlambat
    # Keterangan saja: pasar obligasi juga libur di Jumat Agung dan beberapa hari lain.
    for h in pd.date_range(angka[0].tanggal, angka[-1].tanggal):
        d = h.date()
        if d.weekday() < 5 and d not in federal.tanggal and d not in ada:
            per_tahun[str(d.year)]["hari_kerja_tanpa_pengamatan"] += 1
    total = {k: sum(t[k] for t in per_tahun.values()) for k in kosong}
    buruk = total["versi_tidak_diketahui"] + total["terlambat"]
    return {"per_tahun": per_tahun, "total": total, "tidak_tersedia_pct": 100 * buruk / total["pengamatan"],
            "terpenuhi": buruk * 100 <= MAKS_TIDAK_TERSEDIA * total["pengamatan"]}


def periksa_ketersediaan(k: dict) -> None:
    if not k["terpenuhi"]:
        raise Ditolak(f"ketersediaan DFII10 tidak terpenuhi: {k['tidak_tersedia_pct']:.2f}% tidak diketahui atau "
                      f"terlambat, batasnya {MAKS_TIDAK_TERSEDIA}%. H3 tidak dijalankan (rencana §7).")


# Status tiap hari menurut DFII10 saja; yang pertama terpenuhi yang dicatat.
TIDAK_ADA_BARU, TERLALU_TUA = "tidak_ada_angka_baru", "angka_terlalu_tua"
PEMBANDING, BERJAUHAN = "pembanding_tidak_boleh_dipakai", "pengamatan_terlalu_berjauhan"
PERUBAHAN_KECIL, ADA_ARAH = "perubahan_kecil", "ada_arah"


def _entry_pertama(boleh: pd.Timestamp) -> date:
    """Hari 09.00 London Senin–Jumat pertama sesudah waktu boleh pakai."""
    hari = boleh.tz_convert(LONDON).date()
    while hari.weekday() not in HARI_TRADING or jam(hari, BAR_ENTRY, LONDON) < boleh:
        hari += timedelta(days=1)
    return hari


def arah_harian(angka: list[Angka], varian: Varian) -> dict[date, tuple[str, int]]:
    """Hari entry -> (status, arah). Hari yang tidak ada di sini tidak punya angka baru.

    Arah +1 = BUY (imbal hasil turun), -1 = SELL (naik), 0 = tidak ada trade."""
    slot: dict[date, int] = {}
    for i, a in enumerate(angka):
        if a.boleh_pakai is not None:
            hari = _entry_pertama(a.boleh_pakai)
            slot[hari] = max(i, slot.get(hari, i))
    hasil, terbaru = {}, -1
    for hari in sorted(slot):
        i = slot[hari]
        if i < terbaru:
            continue  # angka lama yang datang terlambat: bukan pengamatan terbaru, jadi hangus
        terbaru = i
        hasil[hari] = _arah(angka, i, hari, varian)
    return hasil


def _arah(angka, i, hari, varian) -> tuple[str, int]:
    a = angka[i]
    if (hari - a.tanggal).days > MAKS_UMUR_HARI:
        return TERLALU_TUA, 0
    entry = jam(hari, BAR_ENTRY, LONDON)
    sebelum = angka[max(i - varian.mundur, 0):i]
    if len(sebelum) < varian.mundur or any(b.boleh_pakai is None or b.boleh_pakai > entry for b in sebelum):
        return PEMBANDING, 0
    if (a.tanggal - sebelum[0].tanggal).days > varian.maks_jarak:
        return BERJAUHAN, 0
    delta = a.bp - sebelum[0].bp
    if abs(delta) < varian.min_bp:
        return PERUBAHAN_KECIL, 0
    return ADA_ARAH, 1 if delta < 0 else -1


def periksa_sha(paths, sha) -> list[dict]:
    paths, sha = [Path(p) for p in paths], list(sha)
    if not paths or len(paths) != len(sha):
        raise Ditolak("jumlah --dfii10 dan --sha-dfii10 harus sama dan tidak nol")
    for p, s in zip(paths, sha):
        if not p.is_file():
            raise Ditolak(f"berkas tidak ditemukan: {p}")
        nyata = sha256_file(p)
        if nyata != s:
            raise Ditolak(f"SHA-256 DFII10 {nyata} tidak sama dengan {s}")
    return [{"path_name": p.name, "sha256": s} for p, s in zip(paths, sha)]


def ke_teks(k: dict) -> str:
    L = ["Ketersediaan DFII10 (jumlah saja, tanpa angka atau arah):"]
    for th, t in [*k["per_tahun"].items(), ("total", k["total"])]:
        L.append(f"  {th}: " + ", ".join(f"{a} {n}" for a, n in t.items()))
    L.append(f"Tidak diketahui + terlambat: {k['tidak_tersedia_pct']:.2f}%, batas {MAKS_TIDAK_TERSEDIA}%: "
             + ("TERPENUHI" if k["terpenuhi"] else "TIDAK TERPENUHI, H3 tidak dijalankan"))
    return "\n".join(L)


def main(argv=None) -> int:
    amankan()
    ap = argparse.ArgumentParser(prog="python -m xauusd.riset_h3.dfii10", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tahap", required=True, choices=list(TAHAP))
    ap.add_argument("--dfii10", required=True, action="append", type=Path)
    ap.add_argument("--sha-dfii10", required=True, action="append")
    a = ap.parse_args(argv)
    try:
        periksa_sha(a.dfii10, a.sha_dfii10)
        federal = muat_federal()
        k = ketersediaan(muat(a.dfii10, TAHAP[a.tahap], federal), federal)
    except (Ditolak, KalenderTidakSah) as exc:
        print(f"DITOLAK: {exc}", file=sys.stderr)
        return 1
    print(ke_teks(k))
    return 0 if k["terpenuhi"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
