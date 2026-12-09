"""Export MT5 tiruan untuk menguji alur data tanpa data riil.

Meniru berkas yang keluar dari Symbols → Bars → Export Bars di MT5:
header ``<DATE> <TIME> ...`` dipisah tab, baris CRLF, opsional UTF-16 ber-BOM.
Jam server meniru broker konvensi "NY close" (kebanyakan broker forex, termasuk
yang menyebut dirinya GMT+2/GMT+3): jam server = jam New York + 7. Akibatnya
server pindah DST di tanggal AS, bukan tanggal Eropa.

Jadwal pasar yang ditiru (mengikuti CME): jeda harian 17:00–18:00 New York,
tutup Jumat 17:00, buka Minggu 18:00, libur 25 Desember dan 1 Januari.

Harga di sini acak. Hasil backtest di atas data ini TIDAK punya arti apa pun —
gunanya hanya membuktikan alur loader → cek data → backtest berjalan.

Pemakaian langsung:
    python3 tests/mt5_palsu.py keluaran.csv [--sejak 2023-01-02] [--sampai 2026-12-04] [--utf16]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

NY = "America/New_York"
HEADER = "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>"


def jadwal_bar(sejak: str, sampai: str) -> pd.DatetimeIndex:
    """Stempel pembukaan bar M15 (UTC) yang jatuh di jam pasar buka."""
    idx = pd.date_range(sejak, sampai, freq="15min", tz="UTC", inclusive="left")
    ny = idx.tz_convert(NY)
    jam = ny.hour + ny.minute / 60
    hari = ny.day_of_week  # Senin = 0

    jeda_harian = (jam >= 17) & (jam < 18)
    tutup = (hari == 5) | ((hari == 4) & (jam >= 17)) | ((hari == 6) & (jam < 18))
    # Libur: hari perdagangan yang dimulai 18:00 malam sebelumnya ikut tutup.
    hari_dagang = (ny + pd.Timedelta(hours=6)).strftime("%m-%d")
    libur = np.isin(hari_dagang, ["12-25", "01-01"])
    return idx[~(jeda_harian | tutup | libur)]


def bangkitkan(
    sejak: str = "2023-01-02",
    sampai: str = "2026-12-04",
    seed: int = 11,
    harga_awal: float = 1830.0,
) -> pd.DataFrame:
    """DataFrame ber-index UTC dengan kolom OHLC, tickvol, dan spread (point)."""
    rng = np.random.default_rng(seed)
    idx = jadwal_bar(sejak, sampai)
    n = len(idx)
    wib = idx.tz_convert("Asia/Jakarta")
    jam = (wib.hour + wib.minute / 60).to_numpy()

    # Asia sepi, London dan New York ramai; puncak di jam rilis data AS (cek jam puncak).
    vol = np.full(n, 0.45)
    vol[(jam >= 7) & (jam < 12)] = 0.60
    vol[(jam >= 14) & (jam < 18)] = 1.50
    vol[(jam >= 19.5) & (jam < 23)] = 1.70
    cluster = pd.Series(np.abs(rng.normal(1.0, 0.35, n))).ewm(span=40).mean().to_numpy()
    skala = vol * cluster * (1 + np.arange(n) / n)  # emas makin mahal, range ikut melebar

    drift = np.repeat(rng.normal(0.012, 0.04, n // 1300 + 1), 1300)[:n]
    close = harga_awal + np.cumsum(rng.normal(drift, skala))
    open_ = np.concatenate([[harga_awal], close[:-1]])
    high = np.maximum(open_, close) + np.abs(rng.normal(0, skala * 0.7))
    low = np.minimum(open_, close) - np.abs(rng.normal(0, skala * 0.7))

    spread = rng.integers(15, 30, n)
    ny = idx.tz_convert(NY)
    rollover = (ny.hour == 18) & (ny.minute < 30)
    spread[rollover] += 40

    return pd.DataFrame(
        {
            "open": open_.round(2),
            "high": high.round(2),
            "low": low.round(2),
            "close": close.round(2),
            "tickvol": rng.integers(200, 4000, n),
            "spread": spread,
        },
        index=idx,
    )


def jam_server(idx_utc: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Jam server konvensi NY close: jam New York + 7 jam, tanpa zona."""
    return idx_utc.tz_convert(NY).tz_localize(None) + pd.Timedelta(hours=7)


def teks_mt5(df: pd.DataFrame) -> str:
    server = jam_server(df.index)
    baris = [HEADER]
    tanggal = server.strftime("%Y.%m.%d")
    waktu = server.strftime("%H:%M:%S")
    for d, t, o, h, lo, c, tv, sp in zip(
        tanggal, waktu, df.open, df.high, df.low, df.close, df.tickvol, df.spread
    ):
        baris.append(f"{d}\t{t}\t{o:.2f}\t{h:.2f}\t{lo:.2f}\t{c:.2f}\t{tv}\t0\t{sp}")
    return "\r\n".join(baris) + "\r\n"


def tulis(path: str | Path, df: pd.DataFrame, utf16: bool = True) -> Path:
    path = Path(path)
    teks = teks_mt5(df)
    if utf16:
        path.write_bytes(teks.encode("utf-16"))  # LE dengan BOM, seperti MT5
    else:
        path.write_text(teks, encoding="utf-8", newline="")
    return path


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("keluaran")
    p.add_argument("--sejak", default="2023-01-02")
    p.add_argument("--sampai", default="2026-12-04")
    p.add_argument("--utf16", action="store_true")
    a = p.parse_args()
    out = tulis(a.keluaran, bangkitkan(a.sejak, a.sampai), utf16=a.utf16)
    print(f"Ditulis {out}")
