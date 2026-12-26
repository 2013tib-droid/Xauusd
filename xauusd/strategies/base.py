"""Kontrak dasar strategi.

Sebuah strategi mengubah DataFrame M15 (sudah ber-kolom `session`, `hour_wib`,
dan `atr`) menjadi tabel sinyal dengan index yang sama dan kolom:

    side       : +1 buy, -1 sell, 0 tidak ada sinyal
    sl         : harga stop loss
    tp         : harga take profit
    inv_level  : level yang, kalau ditembus balik oleh harga close, membatalkan
                 setup (opsional, isi NaN kalau tidak dipakai)
    tp_rr      : kelipatan jarak SL untuk TP (opsional). Kalau terisi, engine
                 menghitung TP dari harga entry sebenarnya, termasuk spread dan
                 slippage, bukan dari close bar sinyal
    tp_level   : level struktur untuk TP (opsional, hanya bersama tp_rr). Engine
                 memakai yang lebih jauh dari entry
    entry_at   : jam buka bar entry, milidetik UTC (opsional). Kalau terisi dan bar
                 berikutnya di data bukan bar itu, setup dilewati
    exit_at    : jam tutup posisi, milidetik UTC (opsional). Posisi ditutup di open bar
                 pertama yang jamnya sama atau sesudahnya

Sinyal pada baris ke-i berarti "setup terkonfirmasi saat bar ke-i close".
Engine akan mengeksekusinya di open bar ke-(i+1). Semua kolom sl/tp karenanya
hanya boleh memakai informasi sampai bar ke-i.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN_RR = 1.5  # TRADING_PLAN §0: di bawah ini, skip.
# TP yang dipasang tepat 1,5R sering terbaca 1,4999999999999998 di float. Toleransi
# ini hanya menutup pembulatan itu, bukan melonggarkan ambang. Batas gap entry memakainya juga.
RR_TOL = 1e-9


class Strategy:
    name = "base"
    # True = engine melewati setup bila open bar entry terlalu jauh dari close bar sinyal
    # (`Config.max_entry_gap_atr`). smc tidak dikenai: TP-nya level tetap.
    entry_gap_limited = False

    def generate(self, df: pd.DataFrame) -> pd.DataFrame:
        raise NotImplementedError

    @staticmethod
    def empty_signals(df: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame(
            {
                "side": np.zeros(len(df), dtype=int),
                "sl": np.full(len(df), np.nan),
                "tp": np.full(len(df), np.nan),
                "inv_level": np.full(len(df), np.nan),
            },
            index=df.index,
        )

    @staticmethod
    def enforce_rr(sig: pd.DataFrame, ref_price: pd.Series, min_rr: float = MIN_RR) -> pd.DataFrame:
        """Buang sinyal yang risk-reward-nya di bawah ambang."""
        risk = (ref_price - sig["sl"]).abs()
        reward = (sig["tp"] - ref_price).abs()
        bad = (risk <= 0) | (reward / risk.replace(0, np.nan) < min_rr - RR_TOL)
        sig.loc[bad.fillna(True), ["side", "sl", "tp", "inv_level"]] = [0, np.nan, np.nan, np.nan]
        return sig

    @staticmethod
    def tp_from_entry(sig: pd.DataFrame, rr: float, long_level=None, short_level=None) -> pd.DataFrame:
        """Minta engine memasang TP `rr` × jarak SL dari harga entry sebenarnya.

        Dipanggil sesudah `enforce_rr`. Kolom `tp` tetap acuan dari close bar sinyal."""
        active = sig["side"] != 0
        sig["tp_rr"] = np.where(active, rr, np.nan)
        if long_level is not None:
            level = np.where(sig["side"] == 1, long_level, short_level)
            sig["tp_level"] = np.where(active, level, np.nan)
        return sig
