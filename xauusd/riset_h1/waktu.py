"""Jam-jam H1 (rencana §2.1 dan §2.3). Semua batas dihitung dari jam, bukan dari jumlah bar."""

from __future__ import annotations

from datetime import date

import pandas as pd

LONDON = "Europe/London"
NEW_YORK = "America/New_York"
WIB = "Asia/Jakarta"

BAR = pd.Timedelta(minutes=15)
BAR_AWAL = "14:00"      # bar pertama dorongan, London
BAR_SINYAL = "15:00"    # bar lelang, London; tutup 15.15
BAR_ENTRY = "15:15"     # London
TUTUP_T6 = "16:45"      # London, hanya H1-T6
TUTUP_WIB = "23:45"     # WIB, H1 dan H1-T6
HARI_TRADING = (0, 1, 2, 3)  # Senin–Kamis


def jam(tanggal: date, pukul: str, zona: str) -> pd.Timestamp:
    """Tanggal + jam dinding di `zona` -> UTC. Jam yang ambigu atau tidak ada (DST) ditolak pandas."""
    return pd.Timestamp(f"{tanggal.isoformat()} {pukul}").tz_localize(zona).tz_convert("UTC")


def ms(stamp: pd.Timestamp) -> int:
    return stamp.value // 1_000_000  # `value` selalu nanodetik, apa pun satuan stempelnya
