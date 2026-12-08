"""Aliran peluang trade (unit) dan validasinya.

Satu unit = satu peluang sinyal dari protokol Phase 04 yang sudah dibekukan, dengan
lintasan harga eksekusinya. Harga disimpan sebagai mid + spread agar stress spread bisa
diterapkan ulang. Semua harga dalam USD/oz.
"""

from dataclasses import dataclass, fields
from datetime import datetime
import csv
import hashlib
import json
import math

import numpy as np


@dataclass(frozen=True)
class Unit:
    segment: int          # segmen OOS kontinu (blok bootstrap tidak menyeberang segmen)
    opened: str           # ISO-8601 UTC
    closed: str
    side: int             # 1 long, -1 short
    entry_mid: float
    entry_spread: float
    stop: float           # level stop pada sisi eksekusi (bid untuk long, ask untuk short)
    exit_mid: float
    exit_spread: float
    exit_reason: str      # STOP, TARGET, TIME, DATA_GAP, ...
    adverse_mid: float    # mark terburuk yang teramati selama posisi terbuka
    adverse_spread: float
    favorable_mid: float  # mark terbaik yang teramati selama posisi terbuka
    favorable_spread: float
    nights: int = 0
    censored: bool = False  # harga eksekusi tidak bisa dipastikan di hulu

    def validate(self):
        if self.side not in (1, -1):
            raise ValueError("side harus 1 atau -1")
        # Perbandingan dengan NaN selalu False, jadi NaN/inf harus ditolak eksplisit
        # sebelum pemeriksaan lain; kalau lolos, ekuitas menjadi NaN tanpa error.
        for name in PRICE_FIELDS:
            v = getattr(self, name)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"{name} harus angka berhingga, bukan {v!r}")
        if min(self.entry_spread, self.exit_spread, self.adverse_spread, self.favorable_spread) < 0:
            raise ValueError("spread negatif")
        if isinstance(self.nights, bool) or not isinstance(self.nights, int) or self.nights < 0:
            raise ValueError("nights harus bilangan bulat >= 0")
        if datetime.fromisoformat(self.closed) <= datetime.fromisoformat(self.opened):
            raise ValueError("closed harus setelah opened")
        s = self.side
        if s * (self.stop - self.entry_mid) >= 0:
            raise ValueError("stop harus di sisi merugikan dari entry")
        # stop adalah level sisi eksekusi tutup (bid untuk long, ask untuk short). Stop yang
        # sudah tersentuh oleh harga tutup saat entry bukan peluang yang sah.
        if s * (self.stop - (self.entry_mid - s * 0.5 * self.entry_spread)) >= 0:
            raise ValueError("stop sudah tersentuh di harga tutup saat entry (di dalam spread)")
        # Mark adverse/favorable harus membungkus entry dan exit (dalam mid).
        if s * (self.adverse_mid - min(self.entry_mid, self.exit_mid, key=lambda p: s * p)) > 1e-9:
            raise ValueError("adverse_mid tidak boleh lebih baik dari entry/exit")
        if s * (self.favorable_mid - max(self.entry_mid, self.exit_mid, key=lambda p: s * p)) < -1e-9:
            raise ValueError("favorable_mid tidak boleh lebih buruk dari entry/exit")


FIELDS = [f.name for f in fields(Unit)]
PRICE_FIELDS = ("entry_mid", "entry_spread", "stop", "exit_mid", "exit_spread",
                "adverse_mid", "adverse_spread", "favorable_mid", "favorable_spread")


def units_digest(units):
    """SHA-256 kanonik isi aliran unit (urutan dan nilai), tidak bergantung format file.

    Dipakai untuk mengikat manifest kualifikasi dan penanda asal sintetis ke data yang
    persis sama. Float ditulis dengan repr() sehingga round-trip eksak.
    """
    h = hashlib.sha256()
    for u in units:
        row = [float.__repr__(float(v)) if isinstance(v, float) else v
               for v in (getattr(u, k) for k in FIELDS)]
        h.update(json.dumps(row, separators=(",", ":"), ensure_ascii=True).encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()


def _num(v, name, line):
    x = float(v)  # float() menerima "nan"/"inf"; keduanya ditolak di sini, bukan dibiarkan meracuni hasil
    if not math.isfinite(x):
        raise ValueError(f"baris {line}: {name} = {v!r} bukan angka berhingga")
    return x


def load_csv(path):
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for line, row in enumerate(csv.DictReader(f), start=2):
            kw = {}
            for fl in fields(Unit):
                v = row[fl.name]
                kw[fl.name] = (v.strip().lower() in ("1", "true", "yes") if fl.type is bool or fl.type == "bool"
                               else int(v) if fl.type in (int, "int")
                               else _num(v, fl.name, line) if fl.type in (float, "float") else v)
            out.append(Unit(**kw))
    return out


def write_csv(units, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for u in units:
            w.writerow({k: getattr(u, k) for k in FIELDS})


def validate_stream(units):
    """Aliran harus kronologis, tidak tumpang-tindih (positions = 1), segmen tidak mundur."""
    if not units:
        raise ValueError("aliran unit kosong")
    prev_close, prev_seg = None, None
    for u in units:
        u.validate()
        if prev_seg is not None and u.segment < prev_seg:
            raise ValueError("segmen harus non-menurun")
        if prev_close is not None and datetime.fromisoformat(u.opened) < prev_close:
            raise ValueError("unit tumpang-tindih: protokol membekukan positions = 1")
        prev_close, prev_seg = datetime.fromisoformat(u.closed), u.segment


def to_arrays(units):
    a = {k: np.array([getattr(u, k) for u in units]) for k in FIELDS if k not in ("opened", "closed", "exit_reason")}
    a["is_stop"] = np.array([u.exit_reason == "STOP" for u in units])
    return a
