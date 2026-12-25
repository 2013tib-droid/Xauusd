"""Aturan sinyal H1 dan H1-T6 (rencana §2.1 dan §2.3, terkunci pada 5395e35).

Exit, sizing, partial, breakeven dan rem risiko dikerjakan `xauusd.engine`. Di sini hanya sinyal,
hari yang dilewati, jam entry (`entry_due`) dan jam tutup (`exit_due`).
"""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from ..indicators import htf_bias
from ..strategies.base import RR_TOL, Strategy
from .kalender import HARI_TRADE, LONDON, Kalender, batas_wib, jam_entry, jam_utc
from .penjaga import Tahap

MIN_DORONGAN_ATR = 0.25
SL_DASAR_ATR = 1.5
SL_BUFFER_ATR = 0.3
TP_RR = 1.5
BAR_MS = 15 * 60_000
BAR_SEBELUM_ENTRY = 5  # 14.00, 14.15, 14.30, 14.45 dan 15.00 London


def _ms(ts: pd.Timestamp) -> int:
    return ts.value // 1_000_000  # Timestamp.value selalu nanodetik


class H1(Strategy):
    name = "H1"
    entry_gap_limited = True
    min_rr = TP_RR

    def __init__(self, kalender: Kalender, tahap: Tahap):
        self.kalender = kalender
        self.tahap = tahap
        self.hari = pd.DataFrame(columns=["tanggal", "status"])  # satu baris per hari Senin-Kamis

    @staticmethod
    def jam_tutup(hari: dt.date) -> pd.Timestamp:
        return batas_wib(hari)

    def generate(self, df: pd.DataFrame) -> pd.DataFrame:
        sig = self.empty_signals(df)
        o, h, lo, c, atr = df[["open", "high", "low", "close", "atr"]].to_numpy(dtype=float).T
        h4, h1 = htf_bias(df, "4h").to_numpy(), htf_bias(df, "1h").to_numpy()
        letak = {ms: i for i, ms in enumerate(df.index.as_unit("ms").asi8.tolist())}
        n = len(df)
        side = np.zeros(n, dtype=int)
        sl, tp, entry_due, exit_due = (np.full(n, np.nan) for _ in range(4))

        catatan = []
        for hari in pd.date_range(self.tahap.mulai_trade, df.index[-1].normalize(), freq="D"):
            if hari.weekday() not in HARI_TRADE:
                continue
            hari = hari.date()
            due = _ms(jam_entry(hari))
            baris = [letak.get(due - k * BAR_MS) for k in range(BAR_SEBELUM_ENTRY, 0, -1)]
            status = self.kalender.alasan_lewati(hari)
            if status is None and None in baris:
                status = "bar_sinyal_hilang"
            if status is None:
                awal, s = baris[0], baris[-1]  # bar 14.00 dan bar sinyal 15.00 London
                dorongan = c[baris[3]] - o[awal]
                if h4[s] == 0 or h1[s] == 0:
                    status = "bias_netral"
                elif h4[s] != h1[s]:
                    status = "bias_berlawanan"
                elif not (atr[s] > 0 and abs(dorongan) >= MIN_DORONGAN_ATR * atr[s] - RR_TOL):
                    status = "dorongan_kecil"
                else:
                    status = "sinyal"
                    arah = -1 if dorongan > 0 else 1
                    ujung = lo[awal:s + 1].min() if arah == 1 else h[awal:s + 1].max()
                    # Yang lebih jauh dari close: SL dasar, atau ujung harga 14.00-15.15 + buffer.
                    jarak = max(SL_DASAR_ATR * atr[s], arah * (c[s] - ujung) + SL_BUFFER_ATR * atr[s])
                    side[s], sl[s] = arah, c[s] - arah * jarak
                    tp[s] = c[s] + arah * TP_RR * jarak  # acuan; engine menghitung ulang dari entry
                    entry_due[s], exit_due[s] = due, _ms(self.jam_tutup(hari))
            catatan.append((hari, status))

        self.hari = pd.DataFrame(catatan, columns=["tanggal", "status"])
        return sig.assign(side=side, sl=sl, tp=tp, tp_rr=TP_RR, entry_due=entry_due, exit_due=exit_due)


class H1T6(H1):
    """H1 yang ditutup di open bar 16.45 London. Batas 23.45 WIB dan hari yang dilewati tetap sama."""

    name = "H1-T6"

    @staticmethod
    def jam_tutup(hari: dt.date) -> pd.Timestamp:
        return min(jam_utc(hari, "16:45", LONDON), batas_wib(hari))


STRATEGI = {s.name: s for s in (H1, H1T6)}
