"""CLI briefing: kondisi XAUUSD sekarang, bukan backtest.

Contoh:
    python -m xauusd.now --data data/XAUUSD_M15.csv --source-tz Europe/Athens \\
        --macro DXY=99.30:-0.25 --macro US10Y=4.12:1.8 --macro US20Y=4.61:1.4 \\
        --news data/news.json --out briefing.html

Bagian makro diisi manual dari TradingView — lihat docs/BRIEFING.md.
"""

from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

import pandas as pd

from . import brief_html
from .brief import CONTRACT_PRESETS, build, contract_spec, drop_forming_bar, load_news
from .data import load_csv
from .konsol import amankan
from .macro import parse_macro
from .strategies import REGISTRY


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m xauusd.now",
        description="Briefing pra-entry XAUUSD M15 sesuai docs/TRADING_PLAN.md",
    )
    p.add_argument("--data", required=True, help="CSV M15 terbaru dari MT5 (lihat docs/DATA.md)")
    p.add_argument("--source-tz", default="UTC", help="zona waktu stempel CSV, mis. Europe/Athens atau NY+7 (lihat saran xauusd.cekdata)")
    p.add_argument(
        "--macro",
        action="append",
        default=[],
        metavar="SIMBOL=harga:persen",
        help="boleh diulang, mis. --macro DXY=99.30:-0.25 --macro US10Y=4.12:1.8",
    )
    p.add_argument("--news", help="berkas JSON kalender + judul berita (docs/BRIEFING.md)")
    p.add_argument("--strategy", default="all", help="breakout | trend | smc | all (pisah koma)")
    p.add_argument("--equity", type=float, default=1000.0)
    p.add_argument("--risk", type=float, default=1.0, help="persen risiko per trade")
    p.add_argument(
        "--account-type",
        choices=list(CONTRACT_PRESETS),
        default="standard",
        help="preset kontrak: standard (1 lot = 100 oz) atau cent (1 lot = 100 cent-oz "
        "= 1 oz dalam USD, ILUSTRASI — cek spesifikasi broker)",
    )
    p.add_argument(
        "--contract-size",
        type=float,
        help="oz per 1,00 lot, dinilai dalam USD (menimpa preset --account-type)",
    )
    p.add_argument("--min-lot", type=float, help="lot minimum broker (menimpa preset)")
    p.add_argument("--lot-step", type=float, help="kelipatan lot broker (menimpa preset)")
    p.add_argument(
        "--commission",
        type=float,
        help="komisi round-turn USD per 1,00 lot (default: $7 per 100 oz, diskalakan "
        "ke --contract-size)",
    )
    p.add_argument("--spread", type=float,
                   help="spread USD/oz untuk perkiraan entry BUY (ask), RR dan risiko "
                   "(default 0.25; isi dari MT5)")
    p.add_argument("--undersized", choices=["skip", "min"], default="skip")
    p.add_argument("--out", default="briefing.html", help="berkas HTML yang ditulis")
    p.add_argument("--json", help="tulis juga briefing mentah sebagai JSON")
    p.add_argument("--open", action="store_true", help="buka hasilnya di browser")
    p.add_argument(
        "--keep-forming-bar",
        action="store_true",
        help="jangan buang bar M15 yang belum close (tidak disarankan)",
    )
    p.add_argument("--now", help="override waktu sekarang (ISO, UTC) — untuk pengujian")
    return p


def main(argv=None) -> int:
    amankan()
    args = build_parser().parse_args(argv)

    now = (
        pd.Timestamp(args.now, tz="UTC")
        if args.now
        else pd.Timestamp.utcnow().tz_localize("UTC")
    )

    names = list(REGISTRY) if args.strategy == "all" else args.strategy.split(",")
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        print(f"Strategi tidak dikenal: {unknown}. Pilihan: {list(REGISTRY)}", file=sys.stderr)
        return 2

    df = load_csv(args.data, source_tz=args.source_tz)
    if not args.keep_forming_bar:
        before = len(df)
        df = drop_forming_bar(df, now=now)
        if len(df) < before:
            print("Bar M15 terakhir belum close — dibuang dari analisis.")

    if df.empty:
        print("Tidak ada bar yang sudah close di berkas ini.", file=sys.stderr)
        return 1

    try:
        readings = [parse_macro(spec) for spec in args.macro]
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    try:
        contract = contract_spec(
            args.account_type,
            contract_size=args.contract_size,
            min_lot=args.min_lot,
            lot_step=args.lot_step,
            commission_per_lot=args.commission,
            spread=args.spread,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    brief = build(
        df,
        macro_readings=readings,
        news=load_news(args.news),
        equity=args.equity,
        risk_pct=args.risk,
        contract=contract,
        undersized=args.undersized,
        strategies=names,
        now=now,
    )

    out = Path(args.out)
    out.write_text(brief_html.render(brief), encoding="utf-8")

    # Ringkasan singkat di terminal, supaya tidak perlu buka HTML kalau jawabannya "tidak ada".
    print(f"\nBar terakhir: {brief.bar_time_wib:%d %b %Y %H:%M} WIB | sesi {brief.session} "
          f"| harga {brief.price:,.2f}")
    print(f"Akun {contract.account_type}: {contract.contract_size:g} oz/lot, "
          f"min lot {contract.min_lot:g}, step {contract.lot_step:g}")
    if brief.setups:
        for s in brief.setups:
            status = "" if s.rr_ok else "  [LEWATI — RR kurang atau SL tidak sah, §5]"
            status += (
                ""
                if s.affordable
                else f"  [TIDAK TERJANGKAU — butuh {s.lot_raw:.4f} lot < min {s.min_lot:g}; "
                f"di min lot risiko {s.min_lot_risk_pct:.2f}%]"
            )
            print(
                f"  {s.side_label:4} {s.strategy:9} entry {s.entry_ref:,.2f} "
                f"SL {s.sl:,.2f} TP {s.tp:,.2f} RR {s.rr:.2f} {s.lot:g} lot{status}"
            )
            for rule in s.entry_rules:
                print(f"       - {rule}")
    else:
        print("  Tidak ada setup di bar terakhir.")

    for w in brief.warnings:
        print(f"  ⚠️  {w}")

    print(f"\nBriefing ditulis ke {out.resolve()}")

    if args.json:
        Path(args.json).write_text(brief.to_json(), encoding="utf-8")
        print(f"JSON ditulis ke {args.json}")

    if args.open:
        webbrowser.open(out.resolve().as_uri())

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
