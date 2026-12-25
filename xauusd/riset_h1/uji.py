"""Satu percobaan H1 atau H1-T6 pada satu tahap: konfigurasi terkunci dan ringkasan §4.1."""

from __future__ import annotations

from dataclasses import asdict

import pandas as pd

from .. import metrics
from ..diagnostik import COST_SCENARIOS, per_year, scenario_config
from ..engine import Backtest, Config
from .kalender import LONDON, Kalender
from .penjaga import Ditolak, periksa_bar
from .strategi import STRATEGI, H1

PENENTU = "biaya_stress"  # satu-satunya skenario yang dinilai (§4.1)
LELANG_BARU = pd.Timestamp("2015-03-20", tz=LONDON)


def konfigurasi(skenario: str) -> Config:
    """Risiko 0,5% dan akun $10.000 (§5). Sisanya sama dengan #217, ditulis lengkap supaya terkunci."""
    dasar = Config(
        initial_equity=10_000.0, risk_pct=0.5, spread=0.25, commission_per_lot=7.0, slippage=0.0,
        min_lot=0.01, lot_step=0.01, max_lot=100.0, undersized_policy="skip",
        partial_at_r=1.0, partial_fraction=0.5, breakeven_at_r=1.0, trail_at_r=2.0, trail_atr_mult=2.0,
        time_stop_bars=12, daily_loss_limit_r=2.0, weekly_loss_limit_r=4.0,
        drawdown_derisk_pct=10.0, drawdown_derisk_factor=0.5, max_entry_gap_atr=0.3, timeframe_minutes=15)
    return scenario_config(dasar, COST_SCENARIOS[skenario])


def tandai_terlambat(trades: pd.DataFrame, strategi: type[H1]) -> pd.DataFrame:
    """Kolom `tutup_terlambat`: posisi baru ditutup sesudah jam tutupnya karena bar pada jam itu hilang."""
    batas = [strategi.jam_tutup(t.tz_convert(LONDON).date()) for t in trades["entry_time"]]
    return trades.assign(tutup_terlambat=[bool(k > b) for k, b in zip(trades["exit_time"], batas)])


def _bagian(trades: pd.DataFrame) -> dict:
    """Keterangan saja, bukan kriteria. Memakai rumus yang sama dengan ringkasan per tahun."""
    if trades.empty:
        return {"trades": 0}
    return next(iter(per_year(trades.assign(entry_time=trades["entry_time"].iloc[0])).values()))


def jalankan(df: pd.DataFrame, nama: str, nama_tahap: str, kalender: Kalender) -> tuple[dict, dict]:
    """Kembalikan (hasil, trade per skenario). Data di luar tahap ditolak sebelum apa pun dihitung."""
    if nama not in STRATEGI:
        raise Ditolak(f"strategi tidak dikenal: {nama!r}. Pilihan: {', '.join(STRATEGI)}")
    tahap = periksa_bar(df.index, nama_tahap)
    kalender.periksa_cakupan(tahap)

    hasil, semua_trade = {}, {}
    for skenario in COST_SCENARIOS:
        cfg = konfigurasi(skenario)
        strategi = STRATEGI[nama](kalender, tahap)
        bt = Backtest(df, strategi, cfg).run()
        trades = tandai_terlambat(bt.trades_frame(), STRATEGI[nama])
        ringkasan = metrics.summarise(trades, bt.equity_curve, cfg.initial_equity, cfg.timeframe_minutes)
        lolos, alasan = metrics.passes(ringkasan)
        # `metrics` menyarankan memperpanjang data; di riset ini periode tidak diperpanjang (§2.6).
        alasan = [f"jumlah trade {ringkasan['trades']} < {metrics.IDEAL_SAMPLE}" if x.startswith("sampel") else x
                  for x in alasan]
        sinyal = int((bt.signals["side"] != 0).sum())
        lewat = {"bar_entry_hilang": bt.skipped_entry_time, "gap": bt.skipped_gap,
                 "rr_atau_sl_terlewati": bt.skipped_rr, "lot_minimum": bt.skipped_undersized}
        # Yang tersisa: rem rugi mingguan, atau bar sinyal adalah bar terakhir data.
        lewat["rem_risiko_atau_akhir_data"] = sinyal - len(trades) - sum(lewat.values())
        hasil[skenario] = {
            "config": {k: v for k, v in asdict(cfg).items() if k != "news_blackout"},
            "summary": ringkasan,
            "trading_plan_s8": {"lolos": lolos, "alasan": alasan},
            "hari": {k: int(v) for k, v in sorted(strategi.hari["status"].value_counts().items())},
            "sinyal": sinyal, "sinyal_dilewati": lewat,
            "partial_terhalang_lot": bt.partial_blocked,
            "tutup_terlambat": int(trades["tutup_terlambat"].sum()),
            "keterangan": {
                "per_tahun": per_year(trades),
                "buy": _bagian(trades[trades["side"] == 1]), "sell": _bagian(trades[trades["side"] == -1]),
                "sebelum_20_mar_2015": _bagian(trades[trades["entry_time"] < LELANG_BARU]),
                "sejak_20_mar_2015": _bagian(trades[trades["entry_time"] >= LELANG_BARU]),
            },
        }
        semua_trade[skenario] = trades
    return hasil, semua_trade
