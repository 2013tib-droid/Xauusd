"""Daftar hari yang dilewati H1: libur, 24 dan 31 Des, serta tabrakan blackout §7 (rencana §2.1).

    python -m xauusd.riset_h1.kalender                 # jumlah hari yang dilewati, tanpa data harga

Kalender resminya (U3) `KALENDER_RESMI`. Sumber, cara menyusun dan kekurangannya ada di
`reports/riset_strategi_baru_20261225/kalender_u3/KALENDER_U3.md`. Jangan diedit dengan tangan.

Bentuk berkas (JSON)::

    {"schema": "xauusd-kalender-h1/1",
     "cakupan": {"dari": "2010-01-01", "sampai": "2026-12-01"},      # sampai = eksklusif
     "libur": [{"tanggal": "2013-08-26", "jenis": "BANK_INGGRIS", "sumber": "..."}],
     "acara": [{"jenis": "PCE", "tanggal": "2024-11-27", "jam": "10:00",
                "zona": "America/New_York", "sumber": "..."}]}

Kolom acara tambahan, opsional: `"diumumkan": "SEBELUMNYA" | "HARI_YANG_SAMA" | "TIDAK_JELAS"`
(tanpa kolom ini = SEBELUMNYA) dan `"bukti_mendadak"`, wajib untuk HARI_YANG_SAMA.
`"jam": null` hanya boleh untuk pidato dan kesaksian Ketua Fed.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from ..konsol import amankan
from .waktu import BAR_ENTRY, HARI_TRADING, LONDON, TUTUP_WIB, WIB, jam

SCHEMA = "xauusd-kalender-h1/1"
KALENDER_RESMI = Path(__file__).with_name("kalender_2010_2026.json")

JENIS_LIBUR = ("BANK_INGGRIS", "BURSA_AS_LIBUR", "BURSA_AS_TUTUP_AWAL")
KETUA_FED = ("PIDATO_KETUA_FED", "KESAKSIAN_KETUA_FED")
# (menit sebelum, menit sesudah), TRADING_PLAN §7
JENDELA = {"FOMC": (30, 60)} | {
    j: (15, 15) for j in ("CPI", "NFP", "PPI", "RETAIL_SALES", "PCE", *KETUA_FED)}
DIUMUMKAN = ("SEBELUMNYA", "HARI_YANG_SAMA", "TIDAK_JELAS")


class KalenderTidakSah(ValueError):
    """Kalender tidak ada, tidak lengkap, atau isinya tidak bisa ditafsirkan tanpa menebak."""


@dataclass(frozen=True)
class Acara:
    jenis: str
    tanggal: date          # tanggal di `zona`
    waktu: pd.Timestamp | None  # UTC; None = jam mulai tidak tercatat
    diumumkan: str

    @property
    def dikecualikan(self) -> bool:
        """Acara mendadak tidak membuat harinya dilewati, kecuali jam mulainya tidak tercatat
        (keputusan owner 25 Des 2026)."""
        return self.diumumkan == "HARI_YANG_SAMA" and self.waktu is not None

    def bertabrakan(self, hari: date) -> bool:
        """Jendela blackout menyentuh [15.15 London, 23.45 WIB], termasuk tepat di batasnya."""
        if self.waktu is None:
            return self.tanggal == hari
        sebelum, sesudah = JENDELA[self.jenis]
        return (self.waktu - pd.Timedelta(minutes=sebelum) <= jam(hari, TUTUP_WIB, WIB)
                and self.waktu + pd.Timedelta(minutes=sesudah) >= jam(hari, BAR_ENTRY, LONDON))


@dataclass
class Kalender:
    dari: date
    sampai: date  # eksklusif
    libur: dict[date, list[str]]
    acara: list[Acara]
    _per_hari: dict[date, list[Acara]] = field(init=False, repr=False)

    def __post_init__(self):
        self._per_hari = {}
        for a in self.acara:
            # Acara di zona lain bisa jatuh di tanggal WIB/London tetangganya.
            pusat = pd.Timestamp(a.tanggal) if a.waktu is None else a.waktu.tz_localize(None).normalize()
            for geser in (-1, 0, 1):
                hari = (pusat + pd.Timedelta(days=geser)).date()
                if a.bertabrakan(hari):
                    self._per_hari.setdefault(hari, []).append(a)

    def alasan_lewati(self, hari: date) -> list[str]:
        """Semua alasan hari itu dilewati; kosong = boleh trading."""
        if not self.dari <= hari < self.sampai:
            raise KalenderTidakSah(f"{hari} di luar cakupan kalender {self.dari} – {self.sampai}")
        alasan = list(self.libur.get(hari, []))
        if (hari.month, hari.day) in ((12, 24), (12, 31)):
            alasan.append("24_31_DES")
        for a in self._per_hari.get(hari, []):
            if not a.dikecualikan:
                alasan.append(a.jenis if a.waktu is not None else f"{a.jenis}_TANPA_JAM")
        return alasan

    def acara_mendadak(self, hari: date) -> list[Acara]:
        """Acara yang bertabrakan tetapi baru diumumkan di hari itu, jadi harinya tidak dilewati."""
        return [a for a in self._per_hari.get(hari, []) if a.dikecualikan]

    def pengumuman_tidak_jelas(self, hari: date) -> list[Acara]:
        """Acara yang bertabrakan dan waktu pengumumannya tidak jelas: dianggap sudah diumumkan."""
        return [a for a in self._per_hari.get(hari, []) if a.diumumkan == "TIDAK_JELAS"]

    def periksa_cakupan(self, mulai: date, akhir: date) -> None:
        """Tolak kalender yang tidak menutup [mulai, akhir), atau yang satu jenisnya kosong di satu tahun."""
        if self.dari > mulai or self.sampai < akhir:
            raise KalenderTidakSah(f"cakupan kalender {self.dari} – {self.sampai} tidak menutup {mulai} – {akhir}")
        ada = {(a.jenis, a.tanggal.year) for a in self.acara}
        ada |= {(j, d.year) for d, daftar in self.libur.items() for j in daftar}
        tahun = range(mulai.year, (akhir - pd.Timedelta(days=1)).year + 1)
        kosong = [f"{j} {t}" for t in tahun for j in (*JENDELA, "BANK_INGGRIS") if (j, t) not in ada]
        kosong += [f"BURSA_AS {t}" for t in tahun
                   if not {("BURSA_AS_LIBUR", t), ("BURSA_AS_TUTUP_AWAL", t)} & ada]
        if kosong:
            raise KalenderTidakSah(f"kalender tidak punya satu pun: {', '.join(kosong)}")


def _tanggal(teks, di: str) -> date:
    try:
        hasil = date.fromisoformat(teks)
    except (TypeError, ValueError) as exc:
        raise KalenderTidakSah(f"{di}: tanggal tidak sah: {teks!r}") from exc
    return hasil


def _acara(x: dict, di: str) -> Acara:
    jenis, diumumkan = x.get("jenis"), x.get("diumumkan", "SEBELUMNYA")
    if jenis not in JENDELA:
        raise KalenderTidakSah(f"{di}: jenis tidak dikenal: {jenis!r}")
    if not x.get("sumber"):
        raise KalenderTidakSah(f"{di}: sumber kosong")
    if diumumkan not in DIUMUMKAN:
        raise KalenderTidakSah(f"{di}: diumumkan tidak dikenal: {diumumkan!r}")
    if diumumkan == "HARI_YANG_SAMA" and not x.get("bukti_mendadak"):
        raise KalenderTidakSah(f"{di}: HARI_YANG_SAMA wajib punya bukti_mendadak dari sumber resmi")
    tanggal = _tanggal(x.get("tanggal"), di)
    if "jam" not in x:
        raise KalenderTidakSah(f"{di}: kolom jam tidak ada (isi null bila memang tidak tercatat)")
    if x["jam"] is None:
        if jenis not in KETUA_FED:
            raise KalenderTidakSah(f"{di}: {jenis} wajib punya jam rilis yang sebenarnya")
        return Acara(jenis, tanggal, None, diumumkan)
    try:
        # Format tetap JJ:MM supaya "10" atau "10:00 AM" tidak ditafsirkan diam-diam.
        pd.to_datetime(x["jam"], format="%H:%M")
        waktu = jam(tanggal, x["jam"], x["zona"])
    except Exception as exc:  # zona hilang/tidak dikenal, jam salah format, atau jam DST ambigu
        raise KalenderTidakSah(f"{di}: jam atau zona tidak sah: {x.get('jam')!r} {x.get('zona')!r}") from exc
    return Acara(jenis, tanggal, waktu, diumumkan)


def baca(isi: dict) -> Kalender:
    if isi.get("schema") != SCHEMA:
        raise KalenderTidakSah(f"schema harus {SCHEMA}")
    cakupan = isi.get("cakupan") or {}
    dari, sampai = (_tanggal(cakupan.get(k), f"cakupan.{k}") for k in ("dari", "sampai"))
    if dari >= sampai:
        raise KalenderTidakSah("cakupan.dari harus sebelum cakupan.sampai")
    libur: dict[date, list[str]] = {}
    for i, x in enumerate(isi.get("libur", [])):
        di = f"libur[{i}]"
        if x.get("jenis") not in JENIS_LIBUR:
            raise KalenderTidakSah(f"{di}: jenis tidak dikenal: {x.get('jenis')!r}")
        if not x.get("sumber"):
            raise KalenderTidakSah(f"{di}: sumber kosong")
        daftar = libur.setdefault(_tanggal(x.get("tanggal"), di), [])
        if x["jenis"] in daftar:
            raise KalenderTidakSah(f"{di}: entri ganda {x['tanggal']} {x['jenis']}")
        daftar.append(x["jenis"])
    acara = [_acara(x, f"acara[{i}]") for i, x in enumerate(isi.get("acara", []))]
    if len(set(acara)) != len(acara):
        raise KalenderTidakSah("ada acara yang tercatat dua kali")
    for d in [*libur, *(a.tanggal for a in acara)]:
        if not dari <= d < sampai:
            raise KalenderTidakSah(f"{d} di luar cakupan {dari} – {sampai}")
    return Kalender(dari, sampai, libur, acara)


def muat(path: Path | None = None) -> Kalender:
    path = path or KALENDER_RESMI
    if not path.exists():
        raise KalenderTidakSah(
            f"KALENDER BELUM ADA: {path.name}. Tanpa daftar libur dan event §7 (U3), "
            f"H1 tidak boleh dijalankan.")
    try:
        isi = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise KalenderTidakSah(f"{path.name} bukan JSON yang sah: {exc}") from exc
    return baca(isi)


def rekap(kalender: Kalender, mulai: date, akhir: date) -> dict:
    """Hari Senin–Kamis di [mulai, akhir): berapa yang dilewati dan kenapa. Tanpa data harga."""
    hari = [h.date() for h in pd.date_range(mulai, akhir, inclusive="left") if h.weekday() in HARI_TRADING]
    alasan = {h: kalender.alasan_lewati(h) for h in hari}
    per_jenis: dict[str, int] = {}
    for daftar in alasan.values():
        for j in set(daftar):
            per_jenis[j] = per_jenis.get(j, 0) + 1
    per_tahun: dict[str, dict] = {}
    for h, daftar in alasan.items():
        t = per_tahun.setdefault(str(h.year), {"senin_kamis": 0, "dilewati": 0})
        t["senin_kamis"] += 1
        t["dilewati"] += bool(daftar)
    return {
        "senin_kamis": len(hari),
        "dilewati": sum(bool(d) for d in alasan.values()),
        "per_alasan": dict(sorted(per_jenis.items())),  # satu hari bisa punya lebih dari satu alasan
        "per_tahun": per_tahun,
        "acara_mendadak_tidak_dilewati": sum(len(kalender.acara_mendadak(h)) for h in hari),
        "acara_pengumuman_tidak_jelas": sum(len(kalender.pengumuman_tidak_jelas(h)) for h in hari),
    }


def main(argv=None) -> int:
    from .tahap import TAHAP

    amankan()
    argparse.ArgumentParser(prog="python -m xauusd.riset_h1.kalender", description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    try:
        kalender = muat()
        for t in TAHAP.values():
            kalender.periksa_cakupan(t.mulai.date(), t.akhir.date())
    except KalenderTidakSah as exc:
        print(f"DITOLAK: {exc}", file=sys.stderr)
        return 1
    print("Hari Senin–Kamis sesudah pemanasan, dihitung dari kalender saja (tanpa data harga):")
    for t in TAHAP.values():
        r = rekap(kalender, t.trade_mulai.date(), t.akhir.date())
        print(f"\n{t.nama}: {r['senin_kamis']} hari, {r['dilewati']} dilewati")
        for j, n in r["per_alasan"].items():
            print(f"  {j}: {n}")
        for th, x in r["per_tahun"].items():
            print(f"  {th}: {x['dilewati']} dari {x['senin_kamis']}")
        print(f"  acara mendadak, tidak dilewati: {r['acara_mendadak_tidak_dilewati']}")
        print(f"  pengumuman tidak jelas, dianggap sudah diumumkan: {r['acara_pengumuman_tidak_jelas']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
