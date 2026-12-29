"""Penilaian §4.1 dan urutan run §4.2. Semua dari angka yang belum dibulatkan."""

from __future__ import annotations

import re
from fractions import Fraction
from math import inf, sqrt

import pandas as pd

from .. import metrics
from ..diagnostik import _clean
from ..riset_h1.tahap import Ditolak

T_MIN = 3.0
PARUH = pd.Timestamp("2015-01-01", tz="UTC")
SELISIH_MIN_R = Fraction(5, 100)
PENENTU = "biaya_stress"
LOLOS, LEMAH, GAGAL = "LOLOS", "LOLOS LEMAH", "GAGAL"
# Run ke berapa di data tahap itu, menurut tabel §9.
PERCOBAAN_KE = {("h3-a", "penemuan"): 2, ("h3-b", "penemuan"): 3}


def t_stat(r: pd.Series) -> float:
    """Rata-rata R ÷ (simpangan baku sampel ÷ √n). Kurang dari dua trade = 0."""
    if len(r) < 2:
        return 0.0
    rata, sd = float(r.mean()), float(r.std(ddof=1))
    if sd == 0:
        return inf if rata > 0 else -inf if rata < 0 else 0.0
    return rata / (sd / sqrt(len(r)))


def _bulatkan(teks: str) -> str:
    """Teks alasan ikut digest, jadi angkanya dibulatkan sama seperti angka lain di digest."""
    return re.sub(r"-?\d+\.\d+(?:e[+-]?\d+)?", lambda m: str(_clean(float(m[0]))), teks)


def nilai(trades: pd.DataFrame, ringkasan: dict, tahap: str) -> dict:
    """Kriteria satu skenario biaya. Syarat t dan dua paruh hanya mengikat di penemuan."""
    _, alasan = metrics.passes(ringkasan)
    alasan = list(alasan)
    t = t_stat(trades["r"]) if len(trades) else 0.0
    paruh = {}
    if tahap == "penemuan":
        awal = trades["entry_time"] < PARUH if len(trades) else pd.Series(dtype=bool)
        for nama, r in (("2010-2014", trades["r"][awal] if len(trades) else []),
                        ("2015-2019", trades["r"][~awal] if len(trades) else [])):
            paruh[nama] = float(r.mean()) if len(r) else 0.0
            if not paruh[nama] > 0:
                alasan.append(f"expectancy {nama} {paruh[nama]}R tidak di atas 0")
        if not t >= T_MIN:
            alasan.append(f"t {t} < {T_MIN}")
    return {"lolos": not alasan, "alasan": [_bulatkan(a) for a in alasan], "t": t, "expectancy_paruh": paruh}


def _eksak(x) -> Fraction:
    return Fraction(repr(float(x)))


def putusan(tahap: str, kriteria: dict[str, dict], expectancy: float | None, pembanding: float | None) -> str:
    """Kedua skenario wajib lolos. Di validasi dan holdout, keunggulan atas pembanding ikut menentukan."""
    if not all(k["lolos"] for k in kriteria.values()):
        return GAGAL
    if tahap == "penemuan":
        return LOLOS
    if pembanding is None or _eksak(expectancy) - _eksak(pembanding) < SELISIH_MIN_R:
        return LEMAH
    return LOLOS


def terpilih(a: dict, b: dict) -> str:
    """Calon yang maju sesudah H3-A lolos penemuan (§4.2), dari angka `biaya_stress`."""
    if b["putusan"] != LOLOS:
        return "h3-a"
    x, y = a["angka_mentah"], b["angka_mentah"]
    lebih = _eksak(y["expectancy_r"]) - _eksak(x["expectancy_r"]) >= SELISIH_MIN_R
    return "h3-b" if lebih and _eksak(y["max_drawdown_pct"]) <= _eksak(x["max_drawdown_pct"]) else "h3-a"


def periksa_urutan(strategi: str, tahap: str, sebelumnya: dict[tuple[str, str], dict]) -> None:
    """Tolak run yang mendahului urutan §4.2. LOLOS LEMAH dihitung tidak lolos."""
    def wajib(s, t, harus_lolos=True):
        hasil = sebelumnya.get((s, t))
        if hasil is None:
            raise Ditolak(f"{strategi} di {tahap} butuh manifest {s} di {t} (--sebelumnya)")
        if harus_lolos and hasil["putusan"] != LOLOS:
            raise Ditolak(f"{strategi} di {tahap} tidak boleh jalan: {s} {hasil['putusan']} di {t}")
        return hasil

    if tahap == "penemuan":
        if strategi == "h3-b":
            wajib("h3-a", "penemuan")
        return
    calon = terpilih(wajib("h3-a", "penemuan"), wajib("h3-b", "penemuan", harus_lolos=False))
    if strategi != calon:
        raise Ditolak(f"calon yang maju menurut §4.2 adalah {calon}, bukan {strategi}")
    if tahap == "holdout":
        wajib(strategi, "validasi")
