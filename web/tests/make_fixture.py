"""Bangkitkan fixture paritas: satu CSV M15 + hasil backtest versi Python.

Berkas yang dihasilkan dipakai `parity.mjs` untuk membuktikan port JavaScript
menghasilkan angka yang sama dengan engine Python — sampai ke tiap trade, bukan
cuma ringkasannya.

    python3 web/tests/make_fixture.py

Jalankan ulang setiap kali engine, strategi, atau indikator Python berubah.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from xauusd import metrics  # noqa: E402
from xauusd.data import load_csv, synthetic  # noqa: E402
from xauusd.diagnostik import COST_SCENARIOS, scenario_config  # noqa: E402
from xauusd.engine import Backtest, Config  # noqa: E402
from xauusd.indicators import atr  # noqa: E402
from xauusd.riset_h1.jalankan import konfigurasi  # noqa: E402
from xauusd.riset_h1.kalender import Kalender  # noqa: E402
from xauusd.riset_h1.strategi import STRATEGI  # noqa: E402
from xauusd.strategies import REGISTRY  # noqa: E402

HERE = Path(__file__).resolve().parent
# Di-gzip: 30.000 bar jadi ~250 KB alih-alih ~2 MB, dan pandas maupun Node
# sama-sama bisa membacanya langsung.
CSV_PATH = HERE / "fixture.csv.gz"
EXPECTED_PATH = HERE / "expected.json"

BARS = 30000  # ~10 bulan data M15
SEED = 7

# Tiga konfigurasi, dipilih supaya jalur kode yang berbeda ikut kena:
# undersized="min" membuat hampir semua setup jadi trade (manajemen posisi
# teruji), dan modal besar tanpa trailing menguji cabang partial + TP penuh.
CONFIGS = {
    "default": {},
    "min_lot_no_partial": {
        "undersized_policy": "min",
        "partial_at_r": None,
        "risk_pct": 0.5,
        "spread": 0.4,
    },
    "big_account_no_trail": {
        "initial_equity": 50000.0,
        "risk_pct": 2.0,
        "trail_at_r": None,
        "commission_per_lot": 0.0,
        "sessions": ("london", "ny"),
        "time_stop_bars": 24,
    },
    # Swap debit 74,75 USD/lot/malam (profil GOLD konservatif) dengan time stop 12 jam,
    # supaya allowance swap di sizing, debit swap per fill dan carry_overrun ikut teruji.
    "overnight_financing": {
        "initial_equity": 10000.0,
        "time_stop_bars": 48,
        "financing_per_lot_night": 74.75,
        "rollover_hour_utc": 21,
    },
}

# Data `synthetic` tidak punya gap (open = close bar sebelumnya), jadi batas gap entry tidak
# pernah teruji di sana. Kasus "gap" memakai CSV yang sama, lalu level harga digeser permanen
# di awal bar tertentu. Langkahnya (sen) disimpan di expected.json, dan parity.mjs menerapkan
# langkah yang sama, sehingga tidak perlu berkas data kedua.
GAP_SEED = 20261224
GAP_EVERY = 2        # kira-kira separuh bar dibuka dengan gap
GAP_ATR = 0.35       # simpangan baku gap dalam ATR(14): sebagian di bawah batas 0,3, sebagian di atas
GAP_CONFIGS = {
    "gap_default": {},
    # Biaya skenario `biaya_stress` di xauusd.diagnostik.
    "gap_stress": {"initial_equity": 10000.0, "spread": 0.375, "commission_per_lot": 10.5, "slippage": 0.1},
}

H1_DROP_SEED = 20261225
H1_DROP_RATE = 0.03
H1_SIGNAL_FIELDS = ["side", "sl", "tp", "tp_rr", "entry_at", "exit_at"]

TRADE_FIELDS = [
    "side",
    "entry",
    "exit",
    "sl",
    "tp",
    "risk_dist",
    "lot",
    "risk_usd",
    "pnl",
    "gross_pnl",
    "commission",
    "financing",
    "carry_overrun",
    "equity_after",
    "r",
    "bars_held",
    "exit_reason",
    "session",
]


def gap_steps(df) -> list[int]:
    """Langkah level per bar, dalam sen. Deterministik."""
    rng = np.random.default_rng(GAP_SEED)
    size = rng.normal(0, GAP_ATR, len(df)) * atr(df, 14).shift(1).fillna(0).to_numpy()
    steps = np.rint(np.where(rng.integers(0, GAP_EVERY, len(df)) == 0, size, 0) * 100).astype(int)
    steps[0] = 0
    return steps.tolist()


def apply_gaps(df, steps):
    """Geser OHLC sejak tiap langkah. Cermin `applyGaps` di parity.mjs (aritmetika sen bulat)."""
    out = df.copy()
    shift = np.cumsum(steps)
    for col in ("open", "high", "low", "close"):
        out[col] = (np.rint(out[col].to_numpy() * 100) + shift) / 100
    return out


def run_case(df, strategy, cfg: Config) -> tuple[Backtest, dict]:
    bt = Backtest(df, strategy, cfg).run()
    trades = bt.trades_frame()
    summary = metrics.summarise(trades, bt.equity_curve, cfg.initial_equity, cfg.timeframe_minutes)
    verdict, _ = metrics.passes(summary)
    sample = set(range(0, len(df), 97)) | {len(df) - 1}
    for trade in bt.trades:
        sample.add(df.index.get_loc(trade.entry_time))
        sample.update(df.index.get_loc(fill["time"]) for fill in trade.fills)
    return bt, {
        # Stabilkan serialisasi fixture; verdict di atas memakai ringkasan mentah.
        "summary": {key: round(value, 8) if isinstance(value, float) else value
                    for key, value in summary.items()},
        "passes": verdict,
        "skipped_gap": bt.skipped_gap,
        "skipped_rr": bt.skipped_rr,
        "skipped_undersized": bt.skipped_undersized,
        "partial_blocked": bt.partial_blocked,
        "curves": [[i, round(float(bt.balance_curve.iat[i]), 8),
                    round(float(bt.equity_curve.iat[i]), 8)] for i in sorted(sample)],
        "trades": (
            []
            if trades.empty
            else [
                {
                    "entry_time": t["entry_time"].isoformat(),
                    "exit_time": t["exit_time"].isoformat(),
                    **{f: t[f] for f in TRADE_FIELDS},
                    "fills": [{**fill, "time": fill["time"].isoformat()} for fill in t["fills"]],
                }
                for _, t in trades.iterrows()
            ]
        ),
    }


def h1_cases(df) -> dict:
    """Riset H1: sinyalnya dibuat Python, JS hanya menjalankan engine-nya.

    Aturan sinyal H1 sengaja tidak di-port: strateginya belum diuji, jadi tidak boleh ada di situs.
    Yang harus sama di kedua sisi adalah aturan jam di engine (`entry_at`, `exit_at`). Sebagian bar
    dihapus supaya bar entry dan bar tutup yang hilang ikut teruji."""
    rng = np.random.default_rng(H1_DROP_SEED)
    drop = np.flatnonzero(rng.random(len(df)) < H1_DROP_RATE)
    df = df.drop(df.index[drop])
    kalender = Kalender(date(2026, 1, 1), date(2027, 1, 1), {}, [])
    out = {"drop": drop.tolist(), "cases": {}}
    for skenario, biaya in COST_SCENARIOS.items():
        for name, cls in STRATEGI.items():
            bt, case = run_case(df, cls(kalender, df.index[0]), scenario_config(konfigurasi(), biaya))
            sig = bt.signals.reset_index(drop=True)
            sig = sig[sig["side"] != 0]
            case["signals"] = [[int(i), *map(float, row)] for i, row in
                               zip(sig.index, sig[H1_SIGNAL_FIELDS].to_numpy())]
            case["skipped_entry_time"] = bt.skipped_entry_time
            case["tutup_terlambat"] = [t.tutup_terlambat for t in bt.trades]
            out["cases"][f"{skenario}/{name}"] = case
    return out


def main() -> int:
    df = synthetic(bars=BARS, seed=SEED)
    out = df.reset_index().rename(columns={"index": "ts"})
    out["DATE"] = out["ts"].dt.strftime("%Y.%m.%d")
    out["TIME"] = out["ts"].dt.strftime("%H:%M")
    out = out[["DATE", "TIME", "open", "high", "low", "close", "volume"]]
    out.columns = ["DATE", "TIME", "OPEN", "HIGH", "LOW", "CLOSE", "TICKVOL"]
    # Dua desimal, seperti kuotasi gold sungguhan. Efek sampingnya disengaja:
    # harga jadi sering seri persis, jadi cabang "range candle = 0" ikut teruji.
    #
    # mtime=0 membuat keluarannya byte-identik tiap kali dibangkitkan. Tanpa itu,
    # header gzip menyimpan waktu pembuatan dan berkas ini akan tampak berubah di
    # setiap run — cek "fixture masih mutakhir" di CI jadi selalu merah.
    out.to_csv(
        CSV_PATH,
        index=False,
        float_format="%.2f",
        compression={"method": "gzip", "mtime": 0},
    )

    # Baca ulang dari CSV supaya sisi Python dan JS mulai dari angka yang persis
    # sama (float_format memotong presisi — kalau tidak dibaca ulang, selisihnya
    # akan muncul sebagai "beda hasil" yang menyesatkan).
    df = load_csv(CSV_PATH, source_tz="UTC")

    steps = gap_steps(df)
    gapped = apply_gaps(df, steps)
    expected = {"bars": int(len(df)), "gap_steps": steps, "cases": {}}
    runs = [(name, over, df) for name, over in CONFIGS.items()]
    runs += [(name, over, gapped) for name, over in GAP_CONFIGS.items()]
    for cfg_name, overrides, bars in runs:
        for strat_name, strat_cls in REGISTRY.items():
            expected["cases"][f"{cfg_name}/{strat_name}"] = run_case(bars, strat_cls(), Config(**overrides))[1]
    expected["h1"] = h1_cases(gapped)

    # Kompak, bukan indent: berkas ini dibangkitkan mesin dan tidak dibaca manusia.
    EXPECTED_PATH.write_text(
        json.dumps(expected, separators=(",", ":"), default=str) + "\n"
    )

    total = sum(len(c["trades"]) for c in [*expected["cases"].values(), *expected["h1"]["cases"].values()])
    print(f"fixture.csv  : {len(df)} bar M15")
    print(f"expected.json: {len(expected['cases']) + len(expected['h1']['cases'])} kasus, {total} trade")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
