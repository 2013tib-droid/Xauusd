"""Read-only MT5 snapshot (12 Dec 2026). Aborts unless the Python trade API is disabled.
No symbol_select, no copy_ticks/copy_rates, no order_send/order_check. Account number is never printed."""
import json, sys
from datetime import datetime, timezone
import MetaTrader5 as mt5

PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"
out = {"captured_utc_local_clock": datetime.now(timezone.utc).isoformat(timespec="seconds"),
       "note": "Laptop clock ~3750 s behind server time at capture; quote times are server-side."}
if not mt5.initialize(path=PATH):
    print(json.dumps({"initialize": False, "error": mt5.last_error()})); sys.exit(2)
try:
    term = mt5.terminal_info()
    out["terminal"] = {"build": term.build, "connected": term.connected, "trade_allowed": term.trade_allowed,
                       "tradeapi_disabled": term.tradeapi_disabled}
    if term.trade_allowed or not term.tradeapi_disabled:
        out["ABORT"] = "Trading not disabled; snapshot aborted before any symbol call"
        print(json.dumps(out, indent=1)); sys.exit(3)
    acc = mt5.account_info()
    out["account"] = {"server": acc.server, "trade_mode": acc.trade_mode, "currency": acc.currency,
                      "leverage": acc.leverage, "margin_mode": acc.margin_mode, "margin_so_mode": acc.margin_so_mode,
                      "margin_so_call": acc.margin_so_call, "margin_so_so": acc.margin_so_so,
                      "trade_allowed": acc.trade_allowed, "trade_expert": acc.trade_expert}
    names = [s.name for s in (mt5.symbols_get() or [])]
    out["symbols_total"] = len(names)
    out["gold_like_symbols"] = sorted(n for n in names if "GOLD" in n.upper() or "XAU" in n.upper())
    out["goldmicro_present"] = any(n.upper().startswith("GOLDMICRO") or n.upper() == "GOLDM" for n in names)
    keep = ("name", "description", "path", "currency_base", "currency_profit", "currency_margin", "digits", "point",
            "trade_contract_size", "volume_min", "volume_max", "volume_step", "volume_limit", "trade_tick_size",
            "trade_tick_value", "trade_tick_value_profit", "trade_tick_value_loss", "trade_calc_mode", "trade_mode",
            "trade_stops_level", "trade_freeze_level", "spread", "spread_float", "swap_mode", "swap_long",
            "swap_short", "swap_rollover3days", "margin_initial", "margin_maintenance", "margin_hedged",
            "trade_exemode", "filling_mode", "order_mode", "expiration_mode", "visible", "select")
    out["specs"] = {}
    for name in out["gold_like_symbols"]:
        if not (name.upper().startswith("GOLD")):
            continue
        info = mt5.symbol_info(name)
        if info is None:
            out["specs"][name] = None; continue
        d = {k: getattr(info, k) for k in keep if hasattr(info, k)}
        tick = mt5.symbol_info_tick(name) if info.select else None
        d["tick"] = None if tick is None else {"time_server": tick.time, "bid": tick.bid, "ask": tick.ask,
                                                "spread_usd_per_oz": round(tick.ask - tick.bid, 2)}
        price = tick.ask if tick else None
        if price:
            d["margin_0_01_lot"] = {"buy": mt5.order_calc_margin(mt5.ORDER_TYPE_BUY, name, 0.01, tick.ask),
                                    "sell": mt5.order_calc_margin(mt5.ORDER_TYPE_SELL, name, 0.01, tick.bid)}
        out["specs"][name] = d
    out["api_not_available"] = ["trading session hours (no SymbolInfoSessionTrade in Python API)",
                                "commission", "slippage policy"]
    term2 = mt5.terminal_info()
    out["terminal_after"] = {"trade_allowed": term2.trade_allowed, "tradeapi_disabled": term2.tradeapi_disabled}
    print(json.dumps(out, indent=1, default=str))
finally:
    mt5.shutdown()
