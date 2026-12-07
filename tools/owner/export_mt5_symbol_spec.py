"""Ekspor spesifikasi simbol emas dan aturan margin dari terminal MT5 — BACA SAJA.

Dijalankan owner di laptop Windows dengan MT5 XM demo yang sudah login:

    py -3.12 tools\\owner\\export_mt5_symbol_spec.py --out "$env:USERPROFILE\\xauusd_evidence"

Skrip ini tidak pernah memanggil order_send/order_check, tidak membaca kredensial, dan
TIDAK menulis login, nama, email, atau server akun. Yang ditulis hanya parameter instrumen
dan aturan margin yang dibutuhkan simulator RQ-01, ditambah kalkulasi margin 0,01 lot
dari terminal (order_calc_margin: hitungan lokal, bukan order).

Hasil: mt5_symbol_spec.json + SHA-256-nya. Spec ini tetap qualified=false sampai owner
menambahkan bukti biaya (komisi, swap) dan peninjau independen menerimanya.
"""

import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone

CANDIDATES = ("GOLD", "XAUUSD", "GOLD.", "XAUUSD.", "GOLDm", "XAUUSDm")
SYMBOL_FIELDS = (
    "name", "description", "currency_base", "currency_profit", "currency_margin", "digits", "point",
    "trade_contract_size", "volume_min", "volume_step", "volume_max", "volume_limit",
    "trade_tick_size", "trade_tick_value", "trade_calc_mode", "trade_mode", "trade_stops_level",
    "trade_freeze_level", "spread", "spread_float", "swap_mode", "swap_long", "swap_short",
    "swap_rollover3days", "margin_initial", "margin_maintenance", "margin_hedged",
)
ACCOUNT_FIELDS = ("currency", "leverage", "margin_so_mode", "margin_so_call", "margin_so_so",
                  "trade_mode", "limit_orders")


def pick(obj, names):
    return {n: getattr(obj, n) for n in names if hasattr(obj, n)}


def export(mt5, symbol=None):
    if not mt5.initialize():
        raise SystemExit(f"MT5_INIT_FAILED {mt5.last_error()}")
    try:
        acct = mt5.account_info()
        if acct is None:
            raise SystemExit("MT5_NOT_LOGGED_IN")
        names = [symbol] if symbol else list(CANDIDATES)
        info = None
        for n in names:
            mt5.symbol_select(n, True)
            info = mt5.symbol_info(n)
            if info is not None:
                break
        if info is None:
            raise SystemExit("SYMBOL_NOT_FOUND " + ",".join(names))
        tick = mt5.symbol_info_tick(info.name)
        margin = {}
        if tick is not None:
            for side, kind, price in (("buy", mt5.ORDER_TYPE_BUY, tick.ask), ("sell", mt5.ORDER_TYPE_SELL, tick.bid)):
                margin[side] = mt5.order_calc_margin(kind, info.name, info.volume_min, price)
        account = pick(acct, ACCOUNT_FIELDS)
        account["trade_mode_label"] = {0: "DEMO", 1: "CONTEST", 2: "REAL"}.get(account.get("trade_mode"), "UNKNOWN")
        return {
            "exported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "terminal_build": getattr(mt5.terminal_info(), "build", None) if mt5.terminal_info() else None,
            "symbol": pick(info, SYMBOL_FIELDS),
            "account_rules": account,
            "quote_at_export": ({"bid": tick.bid, "ask": tick.ask, "time": tick.time} if tick else None),
            "margin_for_min_lot": margin,
            "note": "Read-only export. Commission and financing must be confirmed from broker documents.",
        }
    finally:
        mt5.shutdown()


def draft_spec(evidence):
    """Draf BrokerSpec untuk simulator; selalu qualified=false."""
    s, a = evidence["symbol"], evidence["account_rules"]
    return {
        "contract_size": s["trade_contract_size"], "min_lot": s["volume_min"], "lot_step": s["volume_step"],
        "max_lot": s["volume_max"], "leverage": a["leverage"],
        "stop_out_level": a["margin_so_so"] if a.get("margin_so_mode") == 0 else None,
        "commission_per_lot_side": None, "slippage": None, "financing_per_lot_night": None,
        "effective_date": evidence["exported_at_utc"][:10],
        "source": f"MT5 export {s['name']} ({a['trade_mode_label']})", "qualified": False,
        "_note": "Isi komisi/slippage/financing dari dokumen broker. None = belum diketahui; simulator menolak None.",
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--symbol")
    a = ap.parse_args(argv)
    import MetaTrader5 as mt5  # hanya tersedia di Windows
    ev = export(mt5, a.symbol)
    os.makedirs(a.out, exist_ok=True)
    for name, payload in (("mt5_symbol_spec.json", ev), ("smallcap_spec.draft.json", draft_spec(ev))):
        path = os.path.join(a.out, name)
        data = json.dumps(payload, indent=1, sort_keys=True, default=str).encode()
        with open(path, "wb") as f:
            f.write(data)
        print(f"{name} sha256={hashlib.sha256(data).hexdigest()}")
    print(f"SPEC_EXPORTED symbol={ev['symbol']['name']} mode={ev['account_rules']['trade_mode_label']}")


if __name__ == "__main__":
    sys.exit(main())
