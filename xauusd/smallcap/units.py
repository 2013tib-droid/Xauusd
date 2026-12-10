"""Aliran peluang trade (unit) dan validasinya.

Satu unit = satu peluang sinyal dari protokol Phase 04 yang sudah dibekukan, dengan
lintasan harga eksekusinya. Harga disimpan sebagai mid + spread agar stress spread bisa
diterapkan ulang. Semua harga dalam USD/oz.

Penanda fold (MED-A): kolom `fold` menandai jendela uji walk-forward. Skor per fold mereset
akun di awal tiap fold. `segment` (segmen OOS kontinu untuk blok bootstrap) bersarang di dalam
fold: satu segmen tidak boleh menyeberang batas fold.

Skip hulu (MED-B): peluang yang sudah di-skip protokol Phase 04 sebelum sampai ke akun dibawa
sebagai unit dengan `skip_reason` (lihat UPSTREAM_SKIPS). Unit itu masuk penyebut skip rate,
tidak pernah dieksekusi, dan tidak boleh membawa harga eksekusi.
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
    fold: int = 0           # jendela uji walk-forward; akun direset per fold untuk skor
    skip_reason: str = ""   # "" = peluang sampai ke akun; selain itu skip hulu (UPSTREAM_SKIPS)

    source_id: str = ""   # identitas sinyal 03C di dalam fold/segmen
    carry_nights: int | None = None  # allowance rollover yang ditetapkan sebelum entry

    def validate(self):
        if self.carry_nights is not None and (type(self.carry_nights) is not int or self.carry_nights < 0):
            raise ValueError("carry_nights harus bilangan bulat >= 0 atau kosong")
        if self.side not in (1, -1):
            raise ValueError("side harus 1 atau -1")
        if isinstance(self.fold, bool) or not isinstance(self.fold, int) or self.fold < 0:
            raise ValueError("fold harus bilangan bulat >= 0")
        if not isinstance(self.skip_reason, str) or (self.skip_reason and self.skip_reason not in UPSTREAM_SKIPS):
            raise ValueError(f"skip_reason tidak dikenal: {self.skip_reason!r} (yang sah: {UPSTREAM_SKIPS})")
        if self.skip_reason:
            self._validate_skip()
            return
        if self.exit_reason == SKIPPED:
            raise ValueError("exit_reason SKIPPED hanya untuk unit dengan skip_reason")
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
        # LOW-1b: exit STOP berarti harga tutup terburuk (bid long / ask short) menyentuh stop.
        if self.exit_reason == "STOP" and s * (self.adverse_mid - s * 0.5 * self.adverse_spread - self.stop) > 1e-9:
            raise ValueError("exit_reason STOP tetapi harga tutup terburuk tidak pernah menyentuh stop")

    def _validate_skip(self):
        """Unit skip hulu: tidak ada posisi, jadi tidak boleh ada harga eksekusi atau lintasan."""
        if self.exit_reason != SKIPPED:
            raise ValueError(f"unit skip hulu harus exit_reason {SKIPPED!r}, bukan {self.exit_reason!r}")
        if self.closed != self.opened:
            raise ValueError("unit skip hulu tidak punya posisi: closed harus sama dengan opened")
        datetime.fromisoformat(self.opened)
        if self.nights != 0 or self.carry_nights is not None or self.censored is not False:
            raise ValueError("unit skip hulu tidak boleh membawa nights atau censored")
        for name in EXECUTION_FIELDS:
            v = getattr(self, name)
            if not (isinstance(v, float) and math.isnan(v)):
                raise ValueError(f"unit skip hulu tidak boleh membawa harga eksekusi: {name} = {v!r} (harus kosong)")
        signal = [getattr(self, k) for k in SIGNAL_FIELDS]
        nan = [isinstance(v, float) and math.isnan(v) for v in signal]
        if any(nan) and not all(nan):
            raise ValueError("unit skip hulu: entry_mid, entry_spread dan stop diisi semua atau dikosongkan semua")
        if not any(nan):
            for name, v in zip(SIGNAL_FIELDS, signal):
                if not _finite_number(v):
                    raise ValueError(f"{name} harus angka berhingga, bukan {v!r}")
            if self.entry_spread < 0:
                raise ValueError("spread negatif")
            if self.side * (self.stop - self.entry_mid) >= 0:
                raise ValueError("stop harus di sisi merugikan dari entry")


def _finite_number(v):
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


FIELDS = [f.name for f in fields(Unit)]
OPTIONAL_FIELDS = ("source_id", "carry_nights")
LEGACY_FIELDS = FIELDS[:-len(OPTIONAL_FIELDS)]
PRICE_FIELDS = ("entry_mid", "entry_spread", "stop", "exit_mid", "exit_spread",
                "adverse_mid", "adverse_spread", "favorable_mid", "favorable_spread")
SIGNAL_FIELDS = ("entry_mid", "entry_spread", "stop")
EXECUTION_FIELDS = tuple(k for k in PRICE_FIELDS if k not in SIGNAL_FIELDS)
SKIPPED = "SKIPPED"
# Kategori skip hulu dari preregistrasi. Urutan tuple ini = urutan tampil di laporan; alasan
# yang dicatat per unit adalah alasan PERTAMA yang dikeluarkan protokol Phase 04 (satu per unit).
UPSTREAM_SKIPS = ("BLACKOUT", "EXPOSURE_CAP", "MISSING_EVIDENCE")


def units_digest(units):
    """SHA-256 kanonik isi aliran unit (urutan dan nilai), tidak bergantung format file.

    Dipakai untuk mengikat manifest kualifikasi dan penanda asal sintetis ke data yang
    persis sama. Float ditulis dengan repr() sehingga round-trip eksak.
    """
    h = hashlib.sha256()
    for u in units:
        names = FIELDS if u.source_id or u.carry_nights is not None else LEGACY_FIELDS
        row = [float.__repr__(float(v)) if isinstance(v, float) else v
               for v in (getattr(u, k) for k in names)]
        h.update(json.dumps(row, separators=(",", ":"), ensure_ascii=True).encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()


def _num(v, name, line):
    if v.strip() == "":
        return math.nan  # sel kosong: hanya sah untuk unit skip hulu (dicek Unit.validate)
    x = float(v)  # float() menerima "nan"/"inf"; keduanya ditolak di sini, bukan dibiarkan meracuni hasil
    if not math.isfinite(x):
        raise ValueError(f"baris {line}: {name} = {v!r} bukan angka berhingga")
    return x


def load_csv(path):
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [k for k in FIELDS if k not in OPTIONAL_FIELDS and k not in (reader.fieldnames or [])]
        if missing:
            # Fail-closed: kolom fold/skip_reason yang hilang tidak boleh diam-diam jadi default.
            raise ValueError(f"kolom unit hilang: {missing}")
        for line, row in enumerate(reader, start=2):
            kw = {}
            for fl in fields(Unit):
                if fl.name == "carry_nights":
                    v = row.get(fl.name, "")
                    kw[fl.name] = int(v) if v else None
                    continue
                v = row.get(fl.name, "")
                kw[fl.name] = (v.strip().lower() in ("1", "true", "yes") if fl.type is bool or fl.type == "bool"
                               else int(v) if fl.type in (int, "int")
                               else _num(v, fl.name, line) if fl.type in (float, "float") else v)
            out.append(Unit(**kw))
    return out


def write_csv(units, path):
    units = tuple(units)
    names = FIELDS if any(u.source_id or u.carry_nights is not None for u in units) else LEGACY_FIELDS
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=names)
        w.writeheader()
        for u in units:
            w.writerow({k: ("" if isinstance(v, float) and math.isnan(v) else v)
                        for k, v in ((k, getattr(u, k)) for k in names)})


def validate_stream(units):
    """Aliran harus kronologis, tidak tumpang-tindih (positions = 1), segmen dan fold tidak mundur.

    Unit skip hulu boleh jatuh di dalam posisi yang sedang terbuka (misalnya EXPOSURE_CAP), jadi
    hanya diwajibkan urut menurut `opened`. Segmen bersarang di dalam fold.
    """
    if not units:
        raise ValueError("aliran unit kosong")
    prev_close, prev_open, prev_seg, prev_fold = None, None, None, None
    seg_fold = {}
    seen_sources = set()
    for u in units:
        u.validate()
        if u.source_id:
            key = (u.fold, u.segment, u.source_id)
            if key in seen_sources:
                raise ValueError("identitas sumber unit duplikat")
            seen_sources.add(key)
        if prev_seg is not None and u.segment < prev_seg:
            raise ValueError("segmen harus non-menurun")
        if prev_fold is not None and u.fold < prev_fold:
            raise ValueError("fold harus non-menurun")
        if seg_fold.setdefault(u.segment, u.fold) != u.fold:
            raise ValueError("segmen menyeberang batas fold: blok bootstrap tidak boleh membawa ekuitas antar-fold")
        opened = datetime.fromisoformat(u.opened)
        if prev_open is not None and opened < prev_open:
            raise ValueError("unit harus urut menurut opened")
        if not u.skip_reason:
            if prev_close is not None and opened < prev_close:
                raise ValueError("unit tumpang-tindih: protokol membekukan positions = 1")
            prev_close = datetime.fromisoformat(u.closed)
        prev_open, prev_seg, prev_fold = opened, u.segment, u.fold


def to_arrays(units):
    a = {k: np.array([getattr(u, k) for u in units]) for k in FIELDS
         if k not in ("opened", "closed", "exit_reason", "skip_reason", *OPTIONAL_FIELDS)}
    a["carry_nights"] = np.array([u.nights if u.carry_nights is None else u.carry_nights for u in units])
    a["is_stop"] = np.array([u.exit_reason == "STOP" for u in units])
    a["upstream_skip"] = np.array([bool(u.skip_reason) for u in units])
    a["skip_reason"] = np.array([u.skip_reason for u in units], dtype=object)
    return a
