"""Tes loader CSV terhadap format export MT5 yang sebenarnya (docs/DATA.md)."""

from __future__ import annotations

import pandas as pd

from xauusd.data import load_csv

MT5_EXPORT = (
    "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>\r\n"
    "2026.01.02\t03:00:00\t4012.35\t4014.80\t4011.90\t4013.55\t842\t0\t21\r\n"
    "2026.01.02\t03:15:00\t4013.55\t4015.10\t4012.00\t4014.20\t903\t0\t20\r\n"
)


def test_mt5_export_with_tickvol_and_vol_loads(tmp_path):
    # Header MT5 selalu memuat <TICKVOL> dan <VOL>. Dulu keduanya dipetakan ke
    # "volume" sekaligus dan pemuatan crash dengan TypeError.
    path = tmp_path / "XAUUSD_M15.csv"
    path.write_text(MT5_EXPORT, encoding="utf-8", newline="")

    df = load_csv(path, source_tz="Etc/GMT-3")

    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert len(df) == 2
    # Jam server UTC+3 → 03:00 server = 00:00 UTC.
    assert df.index[0] == pd.Timestamp("2026-01-02 00:00", tz="UTC")
    # Kolom pertama yang cocok menang (<TICKVOL>), sama dengan web/js/data.js.
    assert df["volume"].tolist() == [842, 903]
    assert df["close"].iloc[1] == 4014.20
