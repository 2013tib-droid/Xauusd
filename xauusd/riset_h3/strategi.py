"""Sinyal H3-A, H3-B dan pembanding "selalu BUY" di engine (rencana §2.1, §2.3 dan §4.1)."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from ..indicators import htf_bias
from ..riset_h1.kalender import Kalender
from ..riset_h1.waktu import LONDON, jam, ms
from ..strategies.base import Strategy
from .dfii10 import ADA_ARAH, TIDAK_ADA_BARU
from .kalender import BAR_ENTRY, BAR_SINYAL, HARI_TRADING, JAM_TUTUP

SL_ATR = 1.5
TP_RR = 1.5

PEMANASAN, LEWATI, BAR_HILANG = "pemanasan", "libur_atau_blackout", "bar_0845_hilang"
BIAS, SINYAL = "bias_tidak_searah", "sinyal"


class H3(Strategy):
    """Arah dari `dfii10.arah_harian`; harga hanya menentukan bias, SL dan TP.

    Args:
        arah: hari entry -> (status, arah).
        kalender: kalender dengan jendela H3 (`kalender.untuk_h3`).
        trade_mulai: entry sebelum waktu ini (UTC) tidak boleh ada (pemanasan 30 hari).
        selalu_buy: pembanding §4.1. Hari, jam dan jarak SL sama, arahnya selalu BUY.
    """

    entry_gap_limited = True

    def __init__(self, nama: str, arah: dict[date, tuple[str, int]], kalender: Kalender,
                 trade_mulai: pd.Timestamp, selalu_buy: bool = False):
        self.name = nama + ("-selalu-buy" if selalu_buy else "")
        self.arah, self.kalender, self.trade_mulai, self.selalu_buy = arah, kalender, trade_mulai, selalu_buy
        self.status: pd.Series | None = None  # tanggal -> status, diisi `generate`

    def generate(self, df: pd.DataFrame) -> pd.DataFrame:
        sig = self.empty_signals(df)
        for kolom in ("tp_rr", "entry_at", "exit_at"):
            sig[kolom] = np.nan
        nilai = {k: sig[k].to_numpy(copy=True) for k in sig}
        c, atr = df[["close", "atr"]].to_numpy(dtype=float).T
        h4, h1 = (htf_bias(df, tf).to_numpy() for tf in ("4h", "1h"))
        stempel = df.index.as_unit("ms").asi8

        status = {}
        lokal = df.index.tz_convert(LONDON)
        for t in pd.date_range(lokal[0].date(), lokal[-1].date()):
            if t.weekday() not in HARI_TRADING:
                continue
            hari = t.date()
            sinyal, entry = ms(jam(hari, BAR_SINYAL, LONDON)), jam(hari, BAR_ENTRY, LONDON)
            if sinyal > stempel[-1]:
                break  # bar sinyal hari itu belum ada
            s = int(np.searchsorted(stempel, sinyal))
            dfii, side = self.arah.get(hari, (TIDAK_ADA_BARU, 0))
            if entry < self.trade_mulai:
                status[hari] = PEMANASAN
            elif self.kalender.alasan_lewati(hari):
                status[hari] = LEWATI
            elif dfii != ADA_ARAH:
                status[hari] = dfii
            elif stempel[s] != sinyal:
                status[hari] = BAR_HILANG
            elif h4[s] == 0 or h4[s] != h1[s]:  # §4: searah dan tidak netral, tidak harus sama dengan trade
                status[hari] = BIAS
            else:
                status[hari] = SINYAL
                side = 1 if self.selalu_buy else side
                nilai["side"][s] = side
                nilai["sl"][s] = c[s] - side * SL_ATR * atr[s]
                nilai["tp"][s] = c[s] + side * TP_RR * SL_ATR * atr[s]  # acuan; engine menghitung dari entry
                nilai["tp_rr"][s] = TP_RR
                nilai["entry_at"][s] = ms(entry)
                nilai["exit_at"][s] = ms(jam(hari, JAM_TUTUP, LONDON))
        self.status = pd.Series(status, dtype=object)
        return pd.DataFrame(nilai, index=df.index)
