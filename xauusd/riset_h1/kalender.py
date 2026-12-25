"""Daftar libur dan blackout untuk H1 (rencana §2.1). Tidak membaca data harga.

MENUNGGU U3: kalender resmi 2010-2026 belum diizinkan diunduh. `KALENDER_SHA256` baru diisi
sesudah berkas U3 disusun dan direview. Selama None, `run` menolak berjalan. Satu-satunya
kalender di repo adalah fixture sintetis di `tests/`.

Bentuk berkas (JSON):

    {"schema": "xauusd-kalender-h1/1",
     "status": "SINTETIS" atau "RESMI",
     "cakupan": {"sejak": "2010-01-01", "sampai": "2026-12-01"},        # sampai: tidak termasuk
     "libur": [{"tanggal": "2010-05-03", "jenis": "bank_inggris", "nama": "..."}],
     "event": [{"jenis": "FOMC", "tanggal": "2011-04-27", "jam": "12:30",
                "zona": "America/New_York", "diumumkan_hari_itu": false, "sumber": "..."}]}

`diumumkan_hari_itu` true berarti sumber resmi menunjukkan acara baru diumumkan di hari yang sama,
jadi harinya tidak dilewati. null berarti tidak jelas, dan dianggap sudah diumumkan.
`jam` boleh null hanya untuk KETUA_FED; harinya lalu selalu dilewati.
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import pandas as pd

from .penjaga import Ditolak, Tahap

SCHEMA = "xauusd-kalender-h1/1"
KALENDER_SHA256: str | None = None  # MENUNGGU U3 (§6 langkah 2b)

LONDON, NEW_YORK, WIB = "Europe/London", "America/New_York", "Asia/Jakarta"
JENIS_LIBUR = ("bank_inggris", "bursa_as", "bursa_as_tutup_awal")
# Menit sebelum dan sesudah, TRADING_PLAN §7.
BLACKOUT_MENIT = {"FOMC": (30, 60), "CPI": (15, 15), "NFP": (15, 15), "PPI": (15, 15),
                  "RETAIL_SALES": (15, 15), "PCE": (15, 15), "KETUA_FED": (15, 15)}
HARI_TRADE = (0, 1, 2, 3)  # Senin-Kamis


def jam_utc(tanggal: dt.date, jam: str, zona: str) -> pd.Timestamp:
    """Jam dinding di `zona` menjadi UTC. Jam yang ganda atau tidak ada karena DST menjadi error."""
    return pd.Timestamp(f"{tanggal.isoformat()} {jam}").tz_localize(zona).tz_convert("UTC")


def jam_entry(tanggal: dt.date) -> pd.Timestamp:
    return jam_utc(tanggal, "15:15", LONDON)


def batas_wib(tanggal: dt.date) -> pd.Timestamp:
    return jam_utc(tanggal, "23:45", WIB)


def _tanggal(teks) -> dt.date:
    if not isinstance(teks, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", teks):
        raise ValueError(f"tanggal harus YYYY-MM-DD: {teks!r}")
    return dt.date.fromisoformat(teks)


class Kalender:
    def __init__(self, isi: dict):
        try:
            self._baca(isi)
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            raise Ditolak(f"kalender tidak sah: {exc!r}") from exc

    def _baca(self, isi: dict) -> None:
        if isi["schema"] != SCHEMA:
            raise ValueError(f"schema harus {SCHEMA}")
        if isi["status"] not in ("SINTETIS", "RESMI"):
            raise ValueError("status harus SINTETIS atau RESMI")
        self.status = isi["status"]
        self.sejak, self.sampai = (_tanggal(isi["cakupan"][k]) for k in ("sejak", "sampai"))
        if self.sejak >= self.sampai:
            raise ValueError("cakupan terbalik")
        self.libur: dict[dt.date, str] = {}
        for x in isi["libur"]:
            if x["jenis"] not in JENIS_LIBUR:
                raise ValueError(f"jenis libur tidak dikenal: {x['jenis']!r}")
            self.libur.setdefault(self._dalam(x["tanggal"]), x["jenis"])
        # Tanggal -> daftar event yang blackout-nya menyentuh jam H1, dipisah menurut status pengumuman.
        self.blackout: dict[dt.date, list[dict]] = {}
        self.mendadak: dict[dt.date, list[dict]] = {}
        for x in isi["event"]:
            if x["jenis"] not in BLACKOUT_MENIT:
                raise ValueError(f"jenis event tidak ada di §7: {x['jenis']!r}")
            umum = x["diumumkan_hari_itu"]
            if umum is not None and not isinstance(umum, bool):
                raise ValueError("diumumkan_hari_itu harus true, false atau null")
            if umum is True and not x["sumber"]:
                raise ValueError(f"acara mendadak {x['tanggal']} butuh sumber resmi")
            # Tanpa jam mulai, harinya selalu dilewati, juga bila acaranya mendadak.
            tidak_dilewati = umum is True and x["jam"] is not None
            for hari in self._bentrok(x):
                (self.mendadak if tidak_dilewati else self.blackout).setdefault(hari, []).append(x)

    def _dalam(self, teks: str) -> dt.date:
        hari = _tanggal(teks)
        if not self.sejak <= hari < self.sampai:
            raise ValueError(f"{teks} di luar cakupan kalender")
        return hari

    def _bentrok(self, x: dict) -> list[dt.date]:
        """Hari yang jam H1-nya (entry sampai 23.45 WIB) tersentuh blackout, termasuk tepat di batas."""
        hari, zona = self._dalam(x["tanggal"]), x["zona"]
        if x["jam"] is None:
            if x["jenis"] != "KETUA_FED":
                raise ValueError(f"{x['jenis']} {x['tanggal']} tidak punya jam rilis")
            # Jam mulai tidak tercatat: acara bisa mulai kapan saja di tanggal itu.
            awal = jam_utc(hari, "00:00", zona)
            akhir = jam_utc(hari, "23:59", zona)
        else:
            if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x["jam"]):
                raise ValueError(f"jam harus HH:MM: {x['jam']!r}")
            awal = akhir = jam_utc(hari, x["jam"], zona)
        sebelum, sesudah = BLACKOUT_MENIT[x["jenis"]]
        awal -= pd.Timedelta(minutes=sebelum)
        akhir += pd.Timedelta(minutes=sesudah)
        return [h for h in (hari + dt.timedelta(days=k) for k in (-1, 0, 1))
                if awal <= batas_wib(h) and akhir >= jam_entry(h)]

    def alasan_lewati(self, hari: dt.date) -> str | None:
        """Alasan hari ini tidak ditradingkan menurut kalender, atau None."""
        if not self.sejak <= hari < self.sampai:
            raise Ditolak(f"kalender tidak mencakup {hari}")
        if hari.month == 12 and hari.day in (24, 31):
            return "24_31_des"
        if hari in self.libur:
            return f"libur_{self.libur[hari]}"
        return "blackout" if hari in self.blackout else None

    def periksa_cakupan(self, tahap: Tahap) -> None:
        if self.sejak > tahap.awal.date() or self.sampai < tahap.akhir.date():
            raise Ditolak(f"kalender ({self.sejak} s.d. sebelum {self.sampai}) tidak mencakup tahap {tahap.nama}")

    def hitung_hari(self, tahap: Tahap) -> dict:
        """Jumlah hari Senin-Kamis yang dilewati di satu tahap, untuk laporan ke owner (§6 langkah 4)."""
        self.periksa_cakupan(tahap)
        semua = [d.date() for d in pd.date_range(tahap.mulai_trade, tahap.akhir, freq="D", inclusive="left")
                 if d.weekday() in HARI_TRADE]
        alasan = pd.Series([self.alasan_lewati(h) for h in semua], dtype=object).dropna()
        return {
            "tahap": tahap.nama, "kalender": self.status, "hari_senin_kamis": len(semua),
            "dilewati": len(alasan), "sisa": len(semua) - len(alasan),
            "per_alasan": {k: int(v) for k, v in sorted(alasan.value_counts().items())},
            # Dua jumlah yang wajib dilaporkan (§2.1), dihitung per hari yang bertabrakan.
            "hari_acara_mendadak_tidak_dilewati": sum(
                h in self.mendadak and self.alasan_lewati(h) is None for h in semua),
            "hari_pengumuman_tidak_jelas_dilewati": sum(
                self.alasan_lewati(h) == "blackout"
                and any(x["diumumkan_hari_itu"] is None for x in self.blackout[h]) for h in semua),
        }


def muat(path: str | Path) -> Kalender:
    try:
        isi = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Ditolak(f"kalender tidak terbaca: {exc}") from exc
    return Kalender(isi)
