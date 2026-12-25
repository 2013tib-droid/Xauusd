"""Aturan sinyal H1 dan H1-T6, rencana §2.1 dan §2.3 (dikunci di `5395e35`)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..indicators import htf_bias
from ..strategies.base import RR_TOL, Strategy
from .kalender import Kalender
from .waktu import BAR, BAR_ENTRY, BAR_SINYAL, HARI_TRADING, LONDON, TUTUP_T6, TUTUP_WIB, WIB, jam, ms

DORONGAN_MIN_ATR = 0.25
SL_DASAR_ATR = 1.5
SL_BUFFER_ATR = 0.3
TP_RR = 1.5

# Status tiap hari Senin–Kamis; yang pertama terpenuhi yang dicatat.
PEMANASAN, LEWATI, BAR_HILANG = "pemanasan", "libur_atau_blackout", "bar_1400_1500_hilang"
DORONGAN_KECIL, BIAS, SINYAL = "dorongan_kecil", "bias_tidak_searah", "sinyal"


class H1(Strategy):
    """Melawan dorongan satu jam menjelang lelang emas 15.00 London.

    Args:
        kalender: daftar libur dan event §7.
        trade_mulai: entry sebelum waktu ini (UTC) tidak boleh ada (pemanasan 30 hari).
    """

    name = "h1"
    entry_gap_limited = True

    def __init__(self, kalender: Kalender, trade_mulai: pd.Timestamp):
        self.kalender, self.trade_mulai = kalender, trade_mulai
        self.status: pd.Series | None = None  # tanggal -> status, diisi `generate`

    def jam_tutup(self, hari) -> pd.Timestamp:
        return jam(hari, TUTUP_WIB, WIB)

    def _status(self, hari, baris, entry, o, h, lo, c, atr, bias) -> tuple[str, tuple | None]:
        """Status hari itu, dan (side, sl) bila ada sinyal. `baris` = nomor bar 14.00 s.d. 15.00."""
        if entry < self.trade_mulai:
            return PEMANASAN, None
        if self.kalender.alasan_lewati(hari):
            return LEWATI, None
        if (baris < 0).any():
            return BAR_HILANG, None
        s = baris[-1]
        dorongan = c[baris[3]] - o[baris[0]]  # close 14.45 - open 14.00
        # Toleransi hanya menutup pembulatan float: tepat 0,25 x ATR diterima (§2.1).
        if not abs(dorongan) >= DORONGAN_MIN_ATR * atr[s] - RR_TOL or dorongan == 0:
            return DORONGAN_KECIL, None
        side = -1 if dorongan > 0 else 1
        # §4: bias H4 dan H1 sama dan tidak netral. Arahnya sendiri tidak harus sama dengan trade.
        if bias["4h"][s] == 0 or bias["4h"][s] != bias["1h"][s]:
            return BIAS, None
        dasar = c[s] - side * SL_DASAR_ATR * atr[s]
        if side == 1:
            sl = min(dasar, lo[baris].min() - SL_BUFFER_ATR * atr[s])
        else:
            sl = max(dasar, h[baris].max() + SL_BUFFER_ATR * atr[s])
        return SINYAL, (side, sl)

    def generate(self, df: pd.DataFrame) -> pd.DataFrame:
        sig = self.empty_signals(df)
        for kolom in ("tp_rr", "entry_at", "exit_at"):
            sig[kolom] = np.nan
        nilai = {k: sig[k].to_numpy(copy=True) for k in sig}
        o, h, lo, c, atr = df[["open", "high", "low", "close", "atr"]].to_numpy(dtype=float).T
        bias = {tf: htf_bias(df, tf).to_numpy() for tf in ("4h", "1h")}
        stempel = df.index.as_unit("ms").asi8

        status = {}
        lokal = df.index.tz_convert(LONDON)
        for t in pd.date_range(lokal[0].date(), lokal[-1].date()):
            if t.weekday() not in HARI_TRADING:
                continue
            hari = t.date()
            sinyal, entry = jam(hari, BAR_SINYAL, LONDON), jam(hari, BAR_ENTRY, LONDON)
            if ms(sinyal) > stempel[-1]:
                break  # bar sinyal hari itu belum ada
            cari = np.array([ms(sinyal - k * BAR) for k in (4, 3, 2, 1, 0)])  # 14.00 … 15.00
            baris = np.searchsorted(stempel, cari)
            baris = np.where((baris < len(stempel)) & (stempel[np.minimum(baris, len(stempel) - 1)] == cari),
                             baris, -1)
            status[hari], hasil = self._status(hari, baris, entry, o, h, lo, c, atr, bias)
            if hasil is None:
                continue
            side, sl = hasil
            s = baris[-1]
            nilai["side"][s], nilai["sl"][s] = side, sl
            nilai["tp"][s] = c[s] + side * TP_RR * abs(c[s] - sl)  # acuan; engine menghitung dari entry
            nilai["tp_rr"][s] = TP_RR
            nilai["entry_at"][s] = ms(entry)
            nilai["exit_at"][s] = ms(self.jam_tutup(hari))
        self.status = pd.Series(status, dtype=object)
        return pd.DataFrame(nilai, index=df.index)


class H1T6(H1):
    """Sama persis dengan H1, tetapi ditutup di open bar 16.45 London. 23.45 WIB tetap berlaku."""

    name = "h1-t6"

    def jam_tutup(self, hari) -> pd.Timestamp:
        return min(jam(hari, TUTUP_T6, LONDON), super().jam_tutup(hari))


STRATEGI = {H1.name: H1, H1T6.name: H1T6}
