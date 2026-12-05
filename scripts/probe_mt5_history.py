"""Read XM/MT5 history through an already open Windows terminal."""

import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from statistics import quantiles
from pathlib import Path
import sys

WINDOWS = (
    "2020-03-09", "2021-11-08", "2022-12-27", "2023-03-13",
    "2024-11-04", "2025-03-10", "2026-03-09", "2026-11-30",
)
TARGET_START = datetime(2020, 1, 1, tzinfo=timezone.utc)
TARGET_END = datetime(2026, 12, 1, tzinfo=timezone.utc)
SPEC = (
    "description", "currency_base", "currency_profit", "chart_mode",
    "trade_calc_mode", "trade_contract_size", "digits", "point",
    "trade_tick_size", "trade_tick_value", "trade_tick_value_profit",
    "trade_tick_value_loss", "spread", "spread_float", "trade_mode",
)


def timestamp(value):
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Use an ISO 8601 UTC timestamp") from exc
    if result.utcoffset() != timedelta(0) or result.microsecond or result.second:
        raise argparse.ArgumentTypeError("Use a UTC timestamp aligned to a minute")
    return result


def capture(rows, scale, start, end, path):
    if not len(rows):
        return {"status": "EMPTY", "row_count": 0, "missing_ratio": None}
    field = "time_msc" if scale == 1000 else "time"
    ticks = rows[field]
    lower = int(start.timestamp()) * scale
    upper = int(end.timestamp()) * scale
    observed = rows[(ticks >= lower) & (ticks < upper)]
    if not len(observed):
        return {"status": "OUTSIDE_WINDOW", "row_count": 0,
                "returned_rows": len(rows), "missing_ratio": None}
    times = observed[field]
    minutes = sorted({int(value) // (60 * scale) for value in times})
    with path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(observed.dtype.names)
        writer.writerows(tuple(row) for row in observed)
    with path.open("rb") as handle:
        checksum = hashlib.file_digest(handle, "sha256").hexdigest()
    result = {
        "status": "OBSERVED",
        "file": path.name,
        "sha256": checksum,
        "bytes": path.stat().st_size,
        "row_count": len(observed),
        "returned_rows": len(rows),
        "unique_observed_minutes": len(minutes),
        "first_epoch": int(min(times)),
        "last_epoch": int(max(times)),
        "epoch_unit": "milliseconds" if scale == 1000 else "seconds",
        "timestamp_regressions": int((times[1:] < times[:-1]).sum()),
        "observed_interior_gaps_ge_5m": sum(
            right - left > 5 for left, right in zip(minutes, minutes[1:])
        ),
        "missing_ratio": None,
    }
    if scale == 1000:
        paired = []
        invalid = negative = 0
        for bid, ask in zip(observed["bid"], observed["ask"]):
            if not (math.isfinite(bid) and math.isfinite(ask) and bid > 0 and ask > 0):
                invalid += 1
            elif ask < bid:
                negative += 1
            else:
                paired.append(float(ask - bid))
        result["invalid_quote_rows"] = invalid
        result["negative_spread_rows"] = negative
        result["spread_summary_valid_pairs"] = None
        if paired:
            percentiles = quantiles(paired, n=100, method="inclusive") if len(paired) > 1 else paired * 99
            result["spread_summary_valid_pairs"] = {
                "count": len(paired), "price_units": "ask minus bid",
                "p50": percentiles[49], "p95": percentiles[94], "p99": percentiles[98],
            }
    else:
        o, h, low, c = (observed[field] for field in ("open", "high", "low", "close"))
        result["invalid_ohlc_rows"] = int(
            (~((0 < low) & (low <= o) & (low <= c) & (h >= o) & (h >= c) & (h < math.inf))).sum()
        )
        result["off_minute_rows"] = int((times % 60 != 0).sum())
    return result


def probe(mt5, args, windows, out):
    from scripts.mt5_history_export import authorize_history

    for start, end in windows:
        authorize_history("Pilot", getattr(args, "approval", None), start, end, allowed_days=WINDOWS)
    if not mt5.initialize(str(args.terminal), timeout=30_000):
        raise RuntimeError(f"MT5 initialization failed, code {mt5.last_error()[0]}")
    try:
        account = mt5.account_info()
        terminal = mt5.terminal_info()
        if not account or not terminal or not terminal.connected:
            raise RuntimeError("Open the terminal and confirm the existing connection")
        if account.server != args.server:
            raise RuntimeError("Connected server differs from --server")
        symbol = mt5.symbol_info(args.symbol)
        if not symbol or not symbol.visible or symbol.custom:
            raise RuntimeError("Select the exact broker instrument in Market Watch first")
        mode = {0: "DEMO", 1: "CONTEST", 2: "REAL"}.get(account.trade_mode, "UNKNOWN")
        if mode != "DEMO":
            raise RuntimeError("Use an authorized demo session")
        meta = {
            "provider": "XM/MT5",
            "server": account.server,
            "company": account.company,
            "account_trade_mode": mode,
            "account_product_label_user_supplied": args.account_type,
            "symbol": symbol.name,
            "symbol_spec": {field: getattr(symbol, field, None) for field in SPEC},
            "terminal_version": mt5.version(),
            "python_api_version": mt5.__version__,
            "terminal_max_bars": terminal.maxbars,
            "retrieved_utc": datetime.now(timezone.utc).isoformat(),
            "timestamp_basis": "UTC documented by MetaQuotes, XM offset unverified",
            "expected_active_minutes": None,
            "windows": [],
        }
        for start, end in windows:
            entry = {"start_utc": start.isoformat(), "end_exclusive_utc": end.isoformat()}
            for kind in args.kind:
                current = mt5.account_info()
                if not current or (current.server, current.login) != (account.server, account.login):
                    raise RuntimeError("Active session changed during the probe")
                if kind == "tick":
                    rows = mt5.copy_ticks_range(args.symbol, start, end, mt5.COPY_TICKS_ALL)
                    scale = 1000
                else:
                    rows = mt5.copy_rates_range(args.symbol, mt5.TIMEFRAME_M1, start, end)
                    scale = 1
                if rows is None:
                    entry[kind] = {"status": "ERROR", "code": mt5.last_error()[0],
                                   "row_count": None, "missing_ratio": None}
                else:
                    filename = f"{start:%Y%m%dT%H%MZ}_{kind}.csv"
                    entry[kind] = capture(rows, scale, start, end, out / filename)
            meta["windows"].append(entry)
    finally:
        mt5.shutdown()
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approval", required=True)
    parser.add_argument("--terminal", required=True, type=Path)
    parser.add_argument("--server", required=True)
    parser.add_argument("--symbol", required=True)
    parser.add_argument("--account-type", help="Optional product label, such as Standard")
    parser.add_argument("--output", required=True, type=Path, help="New private directory")
    parser.add_argument("--kind", nargs="+", choices=("tick", "m1"), default=["tick", "m1"])
    parser.add_argument("--start", type=timestamp)
    parser.add_argument("--end", type=timestamp)
    args = parser.parse_args()
    if (args.start is None) != (args.end is None):
        parser.error("Supply both --start and --end")
    if len(set(args.kind)) != len(args.kind):
        parser.error("Each requested data kind must be unique")
    if args.start:
        if not TARGET_START <= args.start < args.end <= TARGET_END:
            parser.error("Range is outside the phase target")
        windows = [(args.start, args.end)]
    else:
        starts = [timestamp(day + "T14:00:00Z") for day in WINDOWS]
        windows = [(start, start + timedelta(hours=1)) for start in starts]
    from scripts.mt5_history_export import authorize_history

    try:
        for start, end in windows:
            authorize_history("Pilot", args.approval, start, end, allowed_days=WINDOWS)
    except ValueError as error:
        parser.error(str(error))
    if sys.platform != "win32":
        parser.error("Run this probe on Windows with an already connected XM MT5 terminal")
    if not args.terminal.is_file():
        parser.error("Provide the path to the XM terminal executable")
    out = args.output.resolve()
    if any((parent / ".git").exists() for parent in (out, *out.parents)):
        parser.error("Output must be outside any Git checkout")
    import MetaTrader5 as mt5

    out.mkdir(mode=0o700, exist_ok=False)
    try:
        meta = probe(mt5, args, windows, out)
    except RuntimeError as exc:
        parser.exit(2, str(exc) + "\n")
    (out / "metadata.json").write_text(
        json.dumps(meta, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"Saved private evidence to {out}")
    return int(any(entry[kind]["status"] != "OBSERVED"
                   for entry in meta["windows"] for kind in args.kind))


if __name__ == "__main__":
    raise SystemExit(main())
