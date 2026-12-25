"""Penjaga tanggal: tiap tahap hanya boleh memuat bar di periodenya sendiri (rencana §3).

Berkas yang memuat satu bar saja di luar tahapnya DITOLAK, bukan dipotong: §6 meminta berhenti dan
lapor. 2020-2022 tidak ada di tahap mana pun, jadi selalu ditolak, termasuk untuk pemanasan.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

PEMANASAN_HARI = 30  # hari kalender pertama tiap tahap, tanpa trade (§2.1)


class Ditolak(Exception):
    """Syarat tidak terpenuhi: berhenti dan lapor. Pesannya tidak pernah memuat angka hasil."""


@dataclass(frozen=True)
class Tahap:
    nama: str
    awal: pd.Timestamp   # termasuk, UTC
    akhir: pd.Timestamp  # tidak termasuk, UTC

    @property
    def mulai_trade(self) -> pd.Timestamp:
        return self.awal + pd.Timedelta(days=PEMANASAN_HARI)


def _tahap(nama: str, awal: str, akhir: str) -> Tahap:
    return Tahap(nama, pd.Timestamp(awal, tz="UTC"), pd.Timestamp(akhir, tz="UTC"))


TAHAP = {t.nama: t for t in (
    _tahap("penemuan", "2010-01-01", "2020-01-01"),
    _tahap("validasi", "2023-01-01", "2025-01-01"),
    _tahap("holdout", "2025-01-01", "2026-12-01"),
)}
TIDAK_DIPAKAI = _tahap("tidak dipakai", "2020-01-01", "2023-01-01")


def ambil_tahap(nama: str) -> Tahap:
    if nama not in TAHAP:
        raise Ditolak(f"tahap tidak dikenal: {nama!r}. Pilihan: {', '.join(TAHAP)}")
    return TAHAP[nama]


def periksa_bar(index: pd.DatetimeIndex, nama_tahap: str) -> Tahap:
    """Tolak kecuali semua bar adalah M15 UTC yang berurutan dan ada di dalam tahap."""
    tahap = ambil_tahap(nama_tahap)
    if not isinstance(index, pd.DatetimeIndex) or index.tz is None or str(index.tz) != "UTC":
        raise Ditolak("index data harus waktu UTC")
    if index.empty:
        raise Ditolak("data kosong")
    if index.hasnans or not index.is_monotonic_increasing or not index.is_unique:
        raise Ditolak("waktu bar harus berurutan, unik dan lengkap")
    terlarang = (index >= TIDAK_DIPAKAI.awal) & (index < TIDAK_DIPAKAI.akhir)
    if terlarang.any():
        raise Ditolak(f"{int(terlarang.sum())} bar ada di 2020-2022, yang tidak pernah boleh dipakai (§3)")
    luar = (index < tahap.awal) | (index >= tahap.akhir)
    if luar.any():
        raise Ditolak(
            f"{int(luar.sum())} bar di luar tahap {tahap.nama} "
            f"({tahap.awal:%Y-%m-%d} s.d. sebelum {tahap.akhir:%Y-%m-%d} UTC); berkas tidak dipotong")
    if (index.as_unit("ms").asi8 % 900_000 != 0).any() or (
            len(index) > 1 and index.to_series().diff().median() != pd.Timedelta(minutes=15)):
        raise Ditolak("data harus bar M15")
    return tahap
