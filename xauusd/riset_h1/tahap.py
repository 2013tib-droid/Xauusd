"""Pembagian data dan urutan tahap (rencana §3 dan §4.2). Data di luar tahap ditolak, tidak dipotong."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import pandas as pd

PEMANASAN = pd.Timedelta(days=30)
TOLERANSI_UJUNG = pd.Timedelta(days=4)  # libur tahun baru yang menempel ke akhir pekan
T6_MIN_SELISIH_R = Fraction(5, 100)


class Ditolak(ValueError):
    """Run tidak boleh dijalankan. Berhenti dan lapor; tidak ada opsi untuk melewatinya."""


@dataclass(frozen=True)
class Tahap:
    nama: str
    mulai: pd.Timestamp  # UTC
    akhir: pd.Timestamp  # UTC, eksklusif

    @property
    def trade_mulai(self) -> pd.Timestamp:
        """30 hari kalender pertama hanya untuk indikator."""
        return self.mulai + PEMANASAN


def _tahap(nama, mulai, akhir):
    return Tahap(nama, pd.Timestamp(mulai, tz="UTC"), pd.Timestamp(akhir, tz="UTC"))


# 2020–2022 tidak ada di tahap mana pun: sudah dipakai dua kali, tidak dipakai lagi.
TAHAP = {t.nama: t for t in (
    _tahap("penemuan", "2010-01-01", "2020-01-01"),
    _tahap("validasi", "2023-01-01", "2025-01-01"),
    _tahap("holdout", "2025-01-01", "2026-12-01"),
)}


def periksa_bar(index: pd.DatetimeIndex, tahap: Tahap) -> None:
    """Satu bar pun di luar tahap = berhenti. Berkas tidak dipotong diam-diam, juga bila bar itu
    'hanya' untuk pemanasan."""
    luar = index[(index < tahap.mulai) | (index >= tahap.akhir)]
    if len(luar):
        raise Ditolak(
            f"{len(luar)} bar di luar tahap {tahap.nama} ({tahap.mulai.date()} s.d. sebelum "
            f"{tahap.akhir.date()} UTC), dari {luar[0]} sampai {luar[-1]}. Berkas harus hanya berisi tahap ini.")


def periksa_lengkap(index: pd.DatetimeIndex, tahap: Tahap) -> None:
    """Berkas harus menutup tahap dari awal sampai akhir. Bila mulai di tengah, masa pemanasan dianggap
    sudah lewat dan trade muncul sebelum EMA dan ATR matang; bila habis lebih awal, tahapnya diuji sebagian."""
    if not len(index) or index[0] >= tahap.mulai + TOLERANSI_UJUNG or index[-1] < tahap.akhir - TOLERANSI_UJUNG:
        isi = f"{index[0]} sampai {index[-1]}" if len(index) else "kosong"
        raise Ditolak(
            f"berkas tidak menutup seluruh tahap {tahap.nama} ({tahap.mulai.date()} s.d. sebelum "
            f"{tahap.akhir.date()} UTC, toleransi {TOLERANSI_UJUNG.days} hari di tiap ujung): isinya {isi}")


def _eksak(teks: str) -> Fraction:
    return Fraction(repr(float(teks)))


def terpilih(h1: dict, t6: dict) -> str:
    """Calon yang maju ke validasi sesudah H1 lolos penemuan (§4.2). Memakai angka belum dibulatkan."""
    if not t6["lolos"]:
        return "h1"
    a, b = h1["angka_mentah"], t6["angka_mentah"]
    lebih_baik = _eksak(b["expectancy_r"]) - _eksak(a["expectancy_r"]) >= T6_MIN_SELISIH_R
    dd_tidak_lebih = _eksak(b["max_drawdown_pct"]) <= _eksak(a["max_drawdown_pct"])
    return "h1-t6" if lebih_baik and dd_tidak_lebih else "h1"


def periksa_urutan(strategi: str, tahap: str, sebelumnya: dict[tuple[str, str], dict]) -> None:
    """Tolak run yang mendahului urutan §4.2. `sebelumnya`: (strategi, tahap) -> hasil run itu."""
    def wajib(s, t, harus_lolos=True):
        hasil = sebelumnya.get((s, t))
        if hasil is None:
            raise Ditolak(f"{strategi} di {tahap} butuh manifest {s} di {t} (--sebelumnya)")
        if harus_lolos and not hasil["lolos"]:
            raise Ditolak(f"{strategi} di {tahap} tidak boleh jalan: {s} gagal di {t}")
        return hasil

    if tahap == "penemuan":
        if strategi == "h1-t6":
            wajib("h1", "penemuan")
        return
    # Validasi menunggu kedua run penemuan; yang tidak terpilih ditutup dan bukan cadangan.
    pilihan = terpilih(wajib("h1", "penemuan"), wajib("h1-t6", "penemuan", harus_lolos=False))
    if strategi != pilihan:
        raise Ditolak(f"calon yang maju menurut §4.2 adalah {pilihan}, bukan {strategi}")
    if tahap == "holdout":
        wajib(strategi, "validasi")
