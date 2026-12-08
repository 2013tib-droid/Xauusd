"""Legacy MT5 history entry point, retained for explicit refusal."""

import argparse
from datetime import datetime, timedelta, timezone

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


def probe(mt5, args, windows, out):
    raise ValueError("Legacy historical acquisition is disabled. Use the authorized Windows launcher.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.error("Legacy historical acquisition is disabled. Use 01_xm_probe.ps1 or 02_xm_acquire.ps1.")


if __name__ == "__main__":
    raise SystemExit(main())
