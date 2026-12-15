"""Probe MT5 read-only 14 Des 2026 (N4). Berbasis reports/owner_evidence_20261212_native/mt5/mt5_snapshot_readonly.py.

Batal sebelum panggilan simbol bila trading tidak terkunci. Tanpa symbol_select, copy_ticks, copy_rates,
order_send atau order_check. Nomor akun, nama dan email tidak pernah dicetak. order_calc_margin adalah
hitungan lokal terminal, bukan order.
"""
import json
import sys
import time
from datetime import datetime, timezone

import MetaTrader5 as mt5

PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"
out = {"captured_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
       "clock_note": "jam laptop disinkron NTP 14 Des 14:09 UTC; offset stripchart <= 3 ms"}
if not mt5.initialize(path=PATH, timeout=60000):
    print(json.dumps({"initialize": False, "error": mt5.last_error()}))
    sys.exit(2)
try:
    term = mt5.terminal_info()
    out["terminal"] = {"build": term.build, "connected": term.connected, "trade_allowed": term.trade_allowed,
                       "tradeapi_disabled": term.tradeapi_disabled, "ping_last_us": getattr(term, "ping_last", None)}
    out["mt5_package"] = mt5.__version__
    if term.trade_allowed or not term.tradeapi_disabled:
        out["ABORT"] = "Trading tidak terkunci; probe dibatalkan sebelum panggilan simbol"
        print(json.dumps(out, indent=1))
        sys.exit(3)
    acc = mt5.account_info()
    out["account"] = {"server": acc.server, "trade_mode": acc.trade_mode,
                      "trade_mode_name": {0: "DEMO", 1: "CONTEST", 2: "REAL"}.get(acc.trade_mode, "?"),
                      "currency": acc.currency, "leverage": acc.leverage, "margin_mode": acc.margin_mode,
                      "margin_so_mode": acc.margin_so_mode, "margin_so_call": acc.margin_so_call,
                      "margin_so_so": acc.margin_so_so, "trade_allowed": acc.trade_allowed,
                      "trade_expert": acc.trade_expert, "limit_orders": acc.limit_orders}
    if acc.trade_mode != 0:
        out["ABORT"] = "Akun bukan DEMO; probe dibatalkan"
        print(json.dumps(out, indent=1))
        sys.exit(4)
    names = [s.name for s in (mt5.symbols_get() or [])]
    out["symbols_total"] = len(names)
    gold = sorted(n for n in names if "GOLD" in n.upper() or "XAU" in n.upper())
    out["gold_like_symbols"] = gold
    out["micro_like_present"] = sorted(n for n in gold if "MICRO" in n.upper() or n.upper().endswith("M")
                                       or n.upper().endswith("M#"))
    keep = ("name", "description", "path", "currency_base", "currency_profit", "currency_margin", "digits",
            "point", "trade_contract_size", "volume_min", "volume_max", "volume_step", "volume_limit",
            "trade_tick_size", "trade_tick_value", "trade_tick_value_profit", "trade_tick_value_loss",
            "trade_calc_mode", "trade_mode", "trade_stops_level", "trade_freeze_level", "spread", "spread_float",
            "swap_mode", "swap_long", "swap_short", "swap_rollover3days", "margin_initial", "margin_maintenance",
            "margin_hedged", "trade_exemode", "filling_mode", "order_mode", "visible", "select")
    out["specs"] = {}
    for name in gold:
        info = mt5.symbol_info(name)
        if info is None:
            out["specs"][name] = None
            continue
        d = {k: getattr(info, k) for k in keep if hasattr(info, k)}
        if info.select:
            samples = []
            for _ in range(10):
                tick = mt5.symbol_info_tick(name)
                now = time.time()
                if tick is not None and tick.bid > 0:
                    samples.append({"server_epoch": tick.time, "utc_epoch": round(now, 3),
                                    "bid": tick.bid, "ask": tick.ask, "spread_usd_oz": round(tick.ask - tick.bid, 2)})
                time.sleep(1.0)
            d["tick_samples"] = samples
            if samples:
                last = samples[-1]
                lag = last["server_epoch"] - last["utc_epoch"]
                d["server_minus_utc_s"] = round(lag, 1)
                d["server_utc_offset_h_rounded"] = round(lag / 3600)
                d["tick_age_s_if_offset_rounded"] = round(abs(lag - round(lag / 3600) * 3600), 1)
                d["margin_0_01_lot"] = {
                    "buy": mt5.order_calc_margin(mt5.ORDER_TYPE_BUY, name, 0.01, last["ask"]),
                    "sell": mt5.order_calc_margin(mt5.ORDER_TYPE_SELL, name, 0.01, last["bid"])}
                d["profit_1usd_move_0_01_lot"] = mt5.order_calc_profit(
                    mt5.ORDER_TYPE_BUY, name, 0.01, last["ask"], last["ask"] + 1.0)
        out["specs"][name] = d
    out["api_not_available"] = ["jam sesi trading (tidak ada SymbolInfoSessionTrade di API Python)",
                                "komisi (tidak ada di symbol_info; butuh bukti broker/deal)", "kebijakan slippage"]
    term2 = mt5.terminal_info()
    out["terminal_after"] = {"trade_allowed": term2.trade_allowed, "tradeapi_disabled": term2.tradeapi_disabled}
    print(json.dumps(out, indent=1, default=str))
finally:
    mt5.shutdown()
