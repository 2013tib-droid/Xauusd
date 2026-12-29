"""Hari yang dilewati H3 dan jadwal terbit H.15 (rencana §2.2 dan §2.3).

    python -m xauusd.riset_h3.kalender      # jumlah hari yang dilewati, tanpa data harga

Libur dan acara §7 dibaca dari kalender U3 milik H1. Yang berbeda hanya jendela posisinya.
Libur federal AS `LIBUR_FEDERAL` berkas terpisah, karena bursa dan kantor federal tidak selalu libur bersama::

    {"schema": "xauusd-libur-federal/1",
     "cakupan": {"dari": "2010-01-01", "sampai": "2027-01-01"},      # sampai = eksklusif
     "libur": [{"tanggal": "2010-01-18", "nama": "...", "sumber": "..."}]}

`tanggal` = hari kerja saat kantor federal tutup, jadi sudah digeser bila liburnya jatuh di akhir pekan.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from ..konsol import amankan
from ..riset_h1 import kalender as h1
from ..riset_h1.kalender import Acara, Kalender, KalenderTidakSah
from ..riset_h1.tahap import TAHAP
from ..riset_h1.waktu import LONDON, jam

BAR_SINYAL = "08:45"
BAR_ENTRY = "09:00"
JAM_TUTUP = "12:00"
JAM_PAKAI = "18:00"  # New York, di hari terbit
HARI_TRADING = (0, 1, 2, 3, 4)  # Senin–Jumat

SCHEMA_FEDERAL = "xauusd-libur-federal/1"
LIBUR_FEDERAL = Path(__file__).with_name("libur_federal_2010_2026.json")
LIBUR_PER_TAHUN_MIN = 9  # 10 atau 11 per tahun, tetapi 1 Januari bisa digeser ke tahun sebelumnya


class AcaraH3(Acara):
    def jendela(self) -> tuple[pd.Timestamp, pd.Timestamp]:
        if self.waktu is None:  # jamnya tidak tercatat: seharian menurut London
            besok = self.tanggal + timedelta(days=1)
            return jam(self.tanggal, "00:00", LONDON), jam(besok, "00:00", LONDON)
        sebelum, sesudah = h1.JENDELA[self.jenis]
        return self.waktu - pd.Timedelta(minutes=sebelum), self.waktu + pd.Timedelta(minutes=sesudah)

    def bertabrakan(self, hari: date) -> bool:
        """Jendela blackout menyentuh [09.00, 12.00] London, termasuk tepat di batasnya."""
        if self.waktu is None:
            return self.tanggal == hari
        mulai, akhir = self.jendela()
        return mulai <= jam(hari, JAM_TUTUP, LONDON) and akhir >= jam(hari, BAR_ENTRY, LONDON)


def untuk_h3(k: Kalender) -> Kalender:
    """Kalender yang sama dengan jendela posisi H3."""
    return Kalender(k.dari, k.sampai, k.libur,
                    [AcaraH3(a.jenis, a.tanggal, a.waktu, a.diumumkan) for a in k.acara])


def muat(path: Path | None = None) -> Kalender:
    return untuk_h3(h1.muat(path))


@dataclass(frozen=True)
class LiburFederal:
    dari: date
    sampai: date  # eksklusif
    tanggal: frozenset[date]

    def hari_terbit(self, pengamatan: date) -> date:
        """Hari terbit H.15 pertama sesudah tanggal pengamatan, menurut jadwal."""
        hari = pengamatan + timedelta(days=1)
        while hari.weekday() >= 5 or hari in self.tanggal:
            hari += timedelta(days=1)
        if not (self.dari <= pengamatan and hari < self.sampai):
            raise KalenderTidakSah(f"hari terbit sesudah {pengamatan} di luar cakupan libur federal")
        return hari

    def periksa_cakupan(self, mulai: date, akhir: date) -> None:
        # Angka terakhir tahap bisa terbit beberapa hari sesudah tahap berakhir.
        if self.dari > mulai or self.sampai < akhir + timedelta(days=7):
            raise KalenderTidakSah(f"cakupan libur federal {self.dari} – {self.sampai} tidak menutup {mulai} – {akhir}")


def baca_federal(isi: dict) -> LiburFederal:
    if isi.get("schema") != SCHEMA_FEDERAL:
        raise KalenderTidakSah(f"schema harus {SCHEMA_FEDERAL}")

    def tanggal(teks, di):
        try:
            return date.fromisoformat(teks)
        except (TypeError, ValueError) as exc:
            raise KalenderTidakSah(f"{di}: tanggal tidak sah: {teks!r}") from exc

    cakupan = isi.get("cakupan") or {}
    dari, sampai = (tanggal(cakupan.get(k), f"cakupan.{k}") for k in ("dari", "sampai"))
    ada: set[date] = set()
    for i, x in enumerate(isi.get("libur", [])):
        di, d = f"libur[{i}]", tanggal(x.get("tanggal"), f"libur[{i}]")
        if not x.get("sumber") or not x.get("nama"):
            raise KalenderTidakSah(f"{di}: nama atau sumber kosong")
        if d in ada or d.weekday() >= 5 or not dari <= d < sampai:
            raise KalenderTidakSah(f"{di}: {d} ganda, jatuh di akhir pekan, atau di luar cakupan")
        ada.add(d)
    for th in range(dari.year, (sampai - timedelta(days=1)).year + 1):
        penuh = dari <= date(th, 1, 1) and sampai >= date(th, 12, 31)
        if penuh and sum(d.year == th for d in ada) < LIBUR_PER_TAHUN_MIN:
            raise KalenderTidakSah(f"libur federal {th} kurang dari {LIBUR_PER_TAHUN_MIN}")
    return LiburFederal(dari, sampai, frozenset(ada))


def muat_federal(path: Path | None = None) -> LiburFederal:
    path = path or LIBUR_FEDERAL
    if not path.exists():
        raise KalenderTidakSah(f"LIBUR FEDERAL BELUM ADA: {path.name}. Tanpa daftar itu waktu terbit "
                               "DFII10 tidak bisa dihitung, jadi H3 tidak boleh dijalankan.")
    try:
        return baca_federal(json.loads(path.read_text(encoding="utf-8")))
    except json.JSONDecodeError as exc:
        raise KalenderTidakSah(f"{path.name} bukan JSON yang sah: {exc}") from exc


def rekap(kalender: Kalender, mulai: date, akhir: date) -> dict:
    """Hari Senin–Jumat di [mulai, akhir): berapa yang dilewati dan kenapa. Tanpa data harga."""
    hari = [h.date() for h in pd.date_range(mulai, akhir, inclusive="left") if h.weekday() in HARI_TRADING]
    per_alasan: dict[str, int] = {}
    per_tahun: dict[str, dict] = {}
    for h in hari:
        alasan = set(kalender.alasan_lewati(h))
        for a in alasan:
            per_alasan[a] = per_alasan.get(a, 0) + 1
        t = per_tahun.setdefault(str(h.year), {"senin_jumat": 0, "dilewati": 0})
        t["senin_jumat"] += 1
        t["dilewati"] += bool(alasan)
    return {"senin_jumat": len(hari), "dilewati": sum(t["dilewati"] for t in per_tahun.values()),
            "per_alasan": dict(sorted(per_alasan.items())), "per_tahun": per_tahun,
            "acara_mendadak_tidak_dilewati": sum(len(kalender.acara_mendadak(h)) for h in hari)}


def main(argv=None) -> int:
    amankan()
    argparse.ArgumentParser(prog="python -m xauusd.riset_h3.kalender", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    try:
        kalender = muat()
        for t in TAHAP.values():
            kalender.periksa_cakupan(t.mulai.date(), t.akhir.date())
    except KalenderTidakSah as exc:
        print(f"DITOLAK: {exc}", file=sys.stderr)
        return 1
    print("Hari Senin–Jumat sesudah pemanasan, dihitung dari kalender saja (tanpa data harga):")
    for t in TAHAP.values():
        r = rekap(kalender, t.trade_mulai.date(), t.akhir.date())
        print(f"{t.nama}: {r['senin_jumat']} hari, {r['dilewati']} dilewati; "
              + ", ".join(f"{a} {n}" for a, n in r["per_alasan"].items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
