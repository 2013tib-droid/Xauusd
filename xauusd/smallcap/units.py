"""Aliran peluang trade (unit) dan validasinya.

Satu unit = satu peluang sinyal dari protokol Phase 04 yang sudah dibekukan, dengan
lintasan harga eksekusinya. Harga disimpan sebagai mid + spread agar stress spread bisa
diterapkan ulang. Semua harga dalam USD/oz.
"""

from dataclasses import dataclass, fields
from datetime import datetime
import csv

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
        if min(self.entry_spread, self.exit_spread, self.adverse_spread, self.favorable_spread) < 0:
            raise ValueError("spread negatif")
        if datetime.fromisoformat(self.closed) <= datetime.fromisoformat(self.opened):
            raise ValueError("closed harus setelah opened")
        s = self.side
        if s * (self.stop - self.entry_mid) >= 0:
            raise ValueError("stop harus di sisi merugikan dari entry")
        # Mark adverse/favorable harus membungkus entry dan exit (dalam mid).
        if s * (self.adverse_mid - min(self.entry_mid, self.exit_mid, key=lambda p: s * p)) > 1e-9:
            raise ValueError("adverse_mid tidak boleh lebih baik dari entry/exit")
        if s * (self.favorable_mid - max(self.entry_mid, self.exit_mid, key=lambda p: s * p)) < -1e-9:
            raise ValueError("favorable_mid tidak boleh lebih buruk dari entry/exit")


FIELDS = [f.name for f in fields(Unit)]


def load_csv(path):
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            kw = {}
            for fl in fields(Unit):
                v = row[fl.name]
                kw[fl.name] = (v.strip().lower() in ("1", "true", "yes") if fl.type is bool or fl.type == "bool"
                               else int(v) if fl.type in (int, "int")
                               else float(v) if fl.type in (float, "float") else v)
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
