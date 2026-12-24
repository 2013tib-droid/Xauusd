"""CLI backtest.

Contoh:
    python -m xauusd.run --data data/XAUUSD_M15.csv --strategy all
    python -m xauusd.run --synthetic --strategy trend --equity 1000 --risk 1.0
    python -m xauusd.run --data data/XAUUSD_M15.csv --source-tz Europe/Athens \
        --strategy smc --sessions asia,london --export hasil.csv
    # backtest diagnostik: hanya jendela development, holdout tidak tersentuh
    python -m xauusd.run --data data/XAUUSD_M15.csv --source-tz Europe/Athens --strategy all --until 2023-01-01
"""

from __future__ import annotations

import argparse
import sys

from . import metrics
from .data import load_csv, synthetic
from .engine import Backtest, Config
from .konsol import amankan
from .strategies import REGISTRY

# Jendela beku protokol Phase 03C (docs/PHASE_03C_VALIDATION_PROTOCOL.md). Backtest di CLI ini
# bukan validasi Phase 04, tetapi melihat hasil di jendela validasi/holdout tetap mengontaminasinya.
DEVELOPMENT_END = "2023-01-01"
HOLDOUT_START = "2025-01-01"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m xauusd.run",
        description="Backtest strategi XAUUSD M5/M15 sesuai docs/TRADING_PLAN.md",
    )
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--data", help="CSV bid OHLC M5/M15 hasil export MT5 (lihat docs/DATA.md)")
    src.add_argument(
        "--synthetic",
        action="store_true",
        help="pakai data sintetis untuk menguji engine (BUKAN untuk mengambil keputusan trading)",
    )

    p.add_argument("--source-tz", default="UTC", help="zona waktu stempel di CSV, mis. Europe/Athens atau NY+7 (lihat saran xauusd.cekdata)")
    p.add_argument(
        "--until",
        help=f"buang bar sejak tanggal ini (UTC, YYYY-MM-DD, eksklusif). Backtest diagnostik: "
             f"--until {DEVELOPMENT_END} (jendela development Phase 04)",
    )
    p.add_argument("--bars", type=int, default=8000, help="jumlah bar sintetis")
    p.add_argument("--seed", type=int, default=7, help="seed data sintetis")

    p.add_argument(
        "--strategy",
        default="all",
        help="breakout | trend | smc | all (boleh dipisah koma)",
    )
    p.add_argument("--equity", type=float, default=1000.0)
    p.add_argument("--risk", type=float, default=1.0, help="persen risiko per trade")
    p.add_argument("--spread", type=float, default=0.25, help="spread dalam dollar")
    p.add_argument("--commission", type=float, default=7.0, help="komisi per lot round-turn")
    p.add_argument("--timeframe", type=int, choices=[5, 15], default=15, help="menit per bar CSV")
    p.add_argument("--slippage", type=float, default=0, help="slippage market/stop dalam USD per oz")
    p.add_argument("--leverage", type=float, help="rasio leverage, mis. 100 untuk 100:1")
    p.add_argument("--stop-out-pct", type=float, help="persen equity terhadap used margin")
    p.add_argument("--financing", type=float, default=0.0,
                   help="biaya swap USD per 1,00 lot per malam, didebit di kedua arah (0 = tanpa swap)")
    p.add_argument("--rollover-hour-utc", type=int, default=21,
                   help="jam rollover broker dalam UTC untuk menghitung malam swap")
    p.add_argument("--min-lot", type=float, default=0.01)
    p.add_argument("--lot-step", type=float, default=0.01)
    p.add_argument("--max-lot", type=float, default=100)
    p.add_argument(
        "--undersized",
        choices=["skip", "min"],
        default="skip",
        help="saat lot < min_lot: lewati trade, atau paksa pakai min_lot (risiko > target)",
    )
    p.add_argument("--sessions", default="asia,london,ny")
    p.add_argument("--no-partial", action="store_true", help="matikan partial close di +1R")
    p.add_argument("--no-trail", action="store_true", help="matikan trailing stop")
    p.add_argument("--export", help="tulis daftar trade ke CSV")
    p.add_argument(
        "--summary-json",
        help="tulis ringkasan + verdict TRADING_PLAN §8 tahap 1 per strategi ke JSON "
        "(acuan untuk python -m xauusd.forward)",
    )
    return p


def _peringatan_jendela(akhir) -> None:
    import pandas as pd

    if akhir >= pd.Timestamp(HOLDOUT_START, tz="UTC"):
        print(
            f"\n⚠️  Data mencakup HOLDOUT TERKUNCI Phase 04 (sejak {HOLDOUT_START}).\n"
            "    Melihat hasil di periode ini membuka holdout sebelum Phase 04. Catat sebagai\n"
            "    kontaminasi, dan jangan pakai hasilnya untuk memilih strategi atau mengubah\n"
            f"    parameter. Backtest diagnostik: tambahkan --until {DEVELOPMENT_END}."
        )
    elif akhir >= pd.Timestamp(DEVELOPMENT_END, tz="UTC"):
        print(
            f"\n⚠️  Data mencakup jendela validasi bergulir Phase 04 ({DEVELOPMENT_END} → {HOLDOUT_START}).\n"
            "    Hasil di periode ini bukan bukti out-of-sample lagi setelah dilihat. Backtest\n"
            f"    diagnostik: tambahkan --until {DEVELOPMENT_END}."
        )


def main(argv=None) -> int:
    amankan()
    args = build_parser().parse_args(argv)

    if args.synthetic:
        if args.timeframe != 15:
            build_parser().error("--synthetic menyediakan fixture M15")
        df = synthetic(bars=args.bars, seed=args.seed)
        print(
            "\n⚠️  DATA SINTETIS — hasil di bawah hanya membuktikan engine berjalan.\n"
            "    Tidak ada nilai prediktif. Ganti dengan data riil (docs/DATA.md)\n"
            "    sebelum mengambil keputusan trading apa pun."
        )
    else:
        df = load_csv(args.data, source_tz=args.source_tz)

    if args.until:
        import pandas as pd

        try:
            batas = pd.Timestamp(args.until, tz="UTC")
        except ValueError:
            build_parser().error(f"--until bukan tanggal: {args.until!r}")
        df = df[df.index < batas]
        if df.empty:
            build_parser().error(f"tidak ada bar sebelum --until {args.until}")

    print(f"\nData: {len(df)} bar M{args.timeframe} | {df.index[0]} → {df.index[-1]} (UTC)")
    if not args.synthetic:
        _peringatan_jendela(df.index[-1])

    names = list(REGISTRY) if args.strategy == "all" else args.strategy.split(",")
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        print(f"Strategi tidak dikenal: {unknown}. Pilihan: {list(REGISTRY)}", file=sys.stderr)
        return 2

    cfg = Config(
        initial_equity=args.equity,
        risk_pct=args.risk,
        spread=args.spread,
        commission_per_lot=args.commission,
        min_lot=args.min_lot,
        lot_step=args.lot_step,
        max_lot=args.max_lot,
        timeframe_minutes=args.timeframe,
        slippage=args.slippage,
        leverage=args.leverage,
        stop_out_pct=args.stop_out_pct,
        financing_per_lot_night=args.financing,
        rollover_hour_utc=args.rollover_hour_utc,
        undersized_policy=args.undersized,
        sessions=tuple(s.strip() for s in args.sessions.split(",")),
        partial_at_r=None if args.no_partial else 1.0,
        trail_at_r=None if args.no_trail else 2.0,
    )

    try:
        cfg.validate()
    except ValueError as exc:
        build_parser().error(str(exc))

    all_trades = []
    ringkasan = {}
    for name in names:
        bt = Backtest(df, REGISTRY[name](), cfg).run()
        trades = bt.trades_frame()
        summary = metrics.summarise(trades, bt.equity_curve, cfg.initial_equity, cfg.timeframe_minutes)
        print(metrics.format_report(f"Strategi: {name}", summary, trades))
        lolos, alasan = metrics.passes(summary)
        ringkasan[name] = {
            "summary": summary,
            "tahap1_lolos": lolos,
            "tahap1_alasan": alasan,
            "skipped_gap": int(bt.skipped_gap),
            "skipped_rr": int(bt.skipped_rr),
            "skipped_undersized": int(bt.skipped_undersized),
            "carry_overrun": int(trades["carry_overrun"].sum()) if not trades.empty else 0,
        }
        if ringkasan[name]["carry_overrun"]:
            print(
                f"\n  ⚠️  {ringkasan[name]['carry_overrun']} trade menginap melewati allowance swap "
                "yang dianggarkan saat entry\n"
                "      (celah data/akhir pekan memperpanjang tahan). Kerugiannya bisa > risiko rencana."
            )

        if bt.skipped_gap:
            print(
                f"\n  ⚠️  {bt.skipped_gap} setup dilewati karena gap: open bar entry lebih jauh dari "
                f"{cfg.max_entry_gap_atr:g} × ATR(14)\n"
                "      dari close bar sinyal (asumsi eksekusi backtester, bukan pasal TRADING_PLAN)."
            )
        if bt.skipped_rr:
            print(
                f"\n  ⚠️  {bt.skipped_rr} setup dilewati karena RR di harga entry, sesudah spread dan slippage,\n"
                "      di bawah minimum, atau SL sudah terlewati saat open."
            )
        if bt.skipped_undersized:
            print(
                f"\n  ⚠️  {bt.skipped_undersized} setup dilewati karena lot hasil hitungan "
                f"< {cfg.min_lot} lot.\n"
                "      Modal terlalu kecil untuk stop loss selebar itu — lihat TRADING_PLAN §3.2."
            )
        if bt.partial_blocked:
            print(
                f"\n  ⚠️  {bt.partial_blocked} kali partial close di +1R tidak bisa dieksekusi: "
                f"posisi sudah di ukuran lot minimum.\n"
                "      Di 0.01 lot, 'tutup separuh' itu mustahil — yang tersisa hanya\n"
                "      geser SL ke break even. Lihat TRADING_PLAN §3.2."
            )
        if not trades.empty:
            trades = trades.assign(strategy=name)
            all_trades.append(trades)

    if args.export and all_trades:
        import pandas as pd

        pd.concat(all_trades).to_csv(args.export, index=False)
        print(f"\nDaftar trade ditulis ke {args.export}")

    if args.summary_json:
        _tulis_ringkasan(args, cfg, df, ringkasan)
        print(f"\nRingkasan JSON ditulis ke {args.summary_json}")

    return 0


def _jendela(akhir) -> str:
    import pandas as pd

    if akhir >= pd.Timestamp(HOLDOUT_START, tz="UTC"):
        return "HOLDOUT_TERSENTUH"
    if akhir >= pd.Timestamp(DEVELOPMENT_END, tz="UTC"):
        return "VALIDASI_TERSENTUH"
    return "DEVELOPMENT"


def _tulis_ringkasan(args, cfg, df, ringkasan) -> None:
    """Keluaran terbaca mesin. Data pasar tidak ikut ditulis, hanya sidik jari dan rentangnya."""
    import dataclasses
    import hashlib
    import json
    from pathlib import Path

    sumber = {"synthetic": bool(args.synthetic), "source_tz": args.source_tz, "until": args.until}
    if args.synthetic:
        sumber.update(bars=args.bars, seed=args.seed)
    else:
        sumber.update(
            file=Path(args.data).name,
            sha256=hashlib.sha256(Path(args.data).read_bytes()).hexdigest(),
        )
    isi = {
        "format": "xauusd.run/summary/v1",
        "data": {
            **sumber,
            "bars": int(len(df)),
            "start_utc": df.index[0].isoformat(),
            "end_utc": df.index[-1].isoformat(),
            "jendela": "SINTETIS" if args.synthetic else _jendela(df.index[-1]),
        },
        "config": {k: (list(v) if isinstance(v, tuple) else v) for k, v in dataclasses.asdict(cfg).items()},
        "kriteria_tahap1": {
            "profit_factor_min": metrics.PASS_PROFIT_FACTOR,
            "max_drawdown_pct_max": metrics.PASS_MAX_DD_PCT,
            "expectancy_r_min": metrics.PASS_EXPECTANCY_R,
            "trade_min": metrics.IDEAL_SAMPLE,
        },
        "strategi": ringkasan,
    }
    Path(args.summary_json).write_text(
        json.dumps(isi, indent=1, ensure_ascii=False, allow_nan=True, default=float) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    raise SystemExit(main())
