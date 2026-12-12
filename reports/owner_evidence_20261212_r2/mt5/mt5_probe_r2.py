"""Read-only MT5 probe, round 2 (12 Dec 2026). ONE terminal launch, no login arguments (terminal uses
its saved account), no retry loop beyond passive polling of the existing connection.

Never calls: symbol_select, copy_ticks_*, copy_rates_*, order_send, order_check, positions/orders history.
Aborts before any symbol call unless the Python trade API is disabled AND AutoTrading is off.
Account number, name and e-mail are never printed. order_calc_margin is pure arithmetic (no order)."""
import json, sys, time
from datetime import datetime, timezone
import MetaTrader5 as mt5

PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"
out = {"captured_local_clock_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
       "note": "Laptop clock ~3750 s behind real time; quote times are server-side.",
       "package_version": mt5.__version__}
t0 = time.monotonic()
ok = mt5.initialize(path=PATH, timeout=120000)
out["initialize"] = {"ok": bool(ok), "seconds": round(time.monotonic() - t0, 1), "last_error": mt5.last_error()}
if not ok:
    print(json.dumps(out, indent=1, default=str)); sys.exit(2)
try:
    # Passive wait for the terminal's own connection (no extra login call), max 90 s.
    polls = []
    for i in range(19):
        term = mt5.terminal_info()
        polls.append({"t": round(time.monotonic() - t0, 1), "connected": term.connected, "ping_ms": round(term.ping_last / 1000, 1)})
        if term.connected:
            break
        time.sleep(5)
    out["connection_polls"] = polls
    term = mt5.terminal_info()
    out["terminal"] = {"build": term.build, "connected": term.connected, "trade_allowed": term.trade_allowed,
                       "tradeapi_disabled": term.tradeapi_disabled, "community_account": term.community_account,
                       "community_connection": term.community_connection, "dlls_allowed": term.dlls_allowed,
                       "ping_last_ms": round(term.ping_last / 1000, 1), "retransmission": term.retransmission}
    if term.trade_allowed or not term.tradeapi_disabled:
        out["ABORT"] = "AutoTrading on or Python trade API enabled; aborted before any symbol call"
        print(json.dumps(out, indent=1, default=str)); sys.exit(3)
    if not term.connected:
        out["STOP"] = "Terminal not connected to trade server after 90 s; no symbol calls"
        print(json.dumps(out, indent=1, default=str)); sys.exit(4)
    acc = mt5.account_info()
    out["account"] = None if acc is None else {
        "server": acc.server, "company": acc.company, "trade_mode": acc.trade_mode,
        "trade_mode_label": {0: "DEMO", 1: "CONTEST", 2: "REAL"}.get(acc.trade_mode), "currency": acc.currency,
        "leverage": acc.leverage, "margin_mode": acc.margin_mode, "margin_so_mode": acc.margin_so_mode,
        "margin_so_call": acc.margin_so_call, "margin_so_so": acc.margin_so_so, "limit_orders": acc.limit_orders,
        "trade_allowed": acc.trade_allowed, "trade_expert": acc.trade_expert, "fifo_close": acc.fifo_close}
    syms = mt5.symbols_get() or []
    out["symbols_total"] = len(syms)
    gold = [s for s in syms if any(k in s.name.upper() for k in ("GOLD", "XAU"))]
    out["gold_like"] = sorted(({"name": s.name, "path": s.path, "visible_in_market_watch": s.visible,
                                "contract": s.trade_contract_size, "vol_min": s.volume_min} for s in gold),
                              key=lambda d: d["name"])
    out["micro_like"] = sorted(s.name for s in syms if "MICRO" in s.name.upper() or s.name.upper().endswith("#")
                               or s.name.upper().endswith(".M"))
    out["goldmicro_present"] = any(s.name.upper().startswith("GOLDMICRO") for s in syms)
    out["symbol_groups"] = sorted({s.path.split("\\")[0] for s in syms})
    keep = ("name", "description", "path", "currency_base", "currency_profit", "currency_margin", "digits", "point",
            "trade_contract_size", "volume_min", "volume_max", "volume_step", "volume_limit", "trade_tick_size",
            "trade_tick_value", "trade_tick_value_profit", "trade_tick_value_loss", "trade_calc_mode", "trade_mode",
            "trade_stops_level", "trade_freeze_level", "spread", "spread_float", "swap_mode", "swap_long",
            "swap_short", "swap_rollover3days", "margin_initial", "margin_maintenance", "margin_hedged",
            "trade_exemode", "filling_mode", "order_mode", "expiration_mode", "visible", "select")
    out["specs"] = {}
    for s in gold:
        if not s.name.upper().startswith("GOLD"):
            continue
        d = {k: getattr(s, k) for k in keep if hasattr(s, k)}
        tick = mt5.symbol_info_tick(s.name) if s.select else None
        d["tick"] = None if tick is None else {"time_server": tick.time, "bid": tick.bid, "ask": tick.ask,
                                                "spread_usd_per_oz": round(tick.ask - tick.bid, 2)}
        if tick:
            d["margin_0_01_lot"] = {"buy": mt5.order_calc_margin(mt5.ORDER_TYPE_BUY, s.name, 0.01, tick.ask),
                                    "sell": mt5.order_calc_margin(mt5.ORDER_TYPE_SELL, s.name, 0.01, tick.bid)}
        out["specs"][s.name] = d
    out["api_not_available"] = ["session hours", "commission", "slippage policy", "account type name (Standard/Micro/Ultra Low)"]
    term2 = mt5.terminal_info()
    out["terminal_after"] = {"trade_allowed": term2.trade_allowed, "tradeapi_disabled": term2.tradeapi_disabled}
    print(json.dumps(out, indent=1, default=str))
finally:
    mt5.shutdown()
