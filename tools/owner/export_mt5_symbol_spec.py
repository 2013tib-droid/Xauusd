"""Ekspor spesifikasi simbol emas dan aturan margin dari terminal MT5 — BACA SAJA.

Dijalankan owner di laptop Windows dengan MT5 XM demo yang sudah login:

    py -3.12 tools\\owner\\export_mt5_symbol_spec.py --out "$env:USERPROFILE\\xauusd_evidence"
    py -3.12 tools\\owner\\export_mt5_symbol_spec.py --out ... --symbol "GOLD.i#" --symbol GOLDmicro
    py -3.12 tools\\owner\\export_mt5_symbol_spec.py --out ... --all   # semua simbol emas yang terlihat

Tanpa --symbol, nama simbol dicari di daftar kandidat lalu di mt5.symbols_get("*GOLD*"/"*XAU*"),
karena XM memberi sufiks per jenis akun (mis. "GOLD.i#" di Ultra Low, "GOLDmicro" di Micro).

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

CANDIDATES = ("GOLD", "XAUUSD", "GOLD.", "XAUUSD.", "GOLD.i#", "GOLDmicro", "GOLDm", "GOLDm#", "XAUUSDm")
PATTERNS = ("*GOLD*", "*XAU*")
# Toleransi relatif cek konsistensi (margin terminal vs model simulator, tick value vs kontrak).
REL_TOL = 0.01
SYMBOL_FIELDS = (
    "name", "description", "currency_base", "currency_profit", "currency_margin", "digits", "point",
    "trade_contract_size", "volume_min", "volume_step", "volume_max", "volume_limit",
    "trade_tick_size", "trade_tick_value", "trade_calc_mode", "trade_mode", "trade_stops_level",
    "trade_freeze_level", "spread", "spread_float", "swap_mode", "swap_long", "swap_short",
    "swap_rollover3days", "margin_initial", "margin_maintenance", "margin_hedged",
    "trade_tick_value_profit", "trade_tick_value_loss",
)
ACCOUNT_FIELDS = ("currency", "leverage", "margin_so_mode", "margin_so_call", "margin_so_so",
                  "trade_mode", "limit_orders")


def pick(obj, names):
    return {n: getattr(obj, n) for n in names if hasattr(obj, n)}


def discover_symbols(mt5):
    """Nama simbol emas yang terlihat di terminal (kandidat dulu, lalu pola), tanpa duplikat."""
    found = []
    for n in CANDIDATES:
        mt5.symbol_select(n, True)
        if mt5.symbol_info(n) is not None and n not in found:
            found.append(n)
    getter = getattr(mt5, "symbols_get", None)
    if getter is not None:
        for pat in PATTERNS:
            for info in getter(group=pat) or ():
                if info.name not in found:
                    found.append(info.name)
    return found


def _rel_diff(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1e-12)


def consistency_checks(evidence):
    """Cek konsistensi export terhadap asumsi simulator (USD, margin = lot x kontrak x harga / leverage).

    Hasilnya daftar kode; kosong = tidak ada yang bertentangan. Cek yang datanya tidak ada
    dilaporkan sebagai *_UNCHECKED, bukan dianggap lolos.
    """
    s, a = evidence["symbol"], evidence["account_rules"]
    out = []
    cur = a.get("currency")
    if cur != "USD":
        # Akun cent (USC) atau mata uang lain: P&L, ekuitas, komisi dan swap terminal bukan USD.
        out.append(f"ACCOUNT_CURRENCY_NOT_USD:{cur}")
    if s.get("currency_profit") not in (None, "USD"):
        out.append(f"PROFIT_CURRENCY_NOT_USD:{s.get('currency_profit')}")
    cs, tick, tv = s.get("trade_contract_size"), s.get("trade_tick_size"), s.get("trade_tick_value")
    if cs and tick and tv is not None:
        expect = cs * tick  # nilai satu tick untuk 1 lot dalam mata uang profit (USD/oz)
        if _rel_diff(tv, expect) > REL_TOL:
            out.append(f"TICK_VALUE_MISMATCH:terminal={tv},kontrak_x_tick={expect:g}")
    else:
        out.append("TICK_VALUE_UNCHECKED")
    vmin, step = s.get("volume_min"), s.get("volume_step")
    if vmin and step:
        k = vmin / step
        if abs(k - round(k)) > 1e-9:
            out.append(f"MIN_LOT_NOT_MULTIPLE_OF_STEP:{vmin}/{step}")
    q, m, lev = evidence.get("quote_at_export"), evidence.get("margin_for_min_lot") or {}, a.get("leverage")
    if q and cs and vmin and lev and m.get("buy") is not None and m.get("sell") is not None:
        for side, px in (("buy", q["ask"]), ("sell", q["bid"])):
            model = vmin * cs * px / lev
            if _rel_diff(m[side], model) > REL_TOL:
                out.append(f"MARGIN_MODEL_MISMATCH:{side}:terminal={m[side]},model={model:.4f}")
    else:
        out.append("MARGIN_MODEL_UNCHECKED")
    if a.get("margin_so_mode") != 0:
        out.append(f"STOP_OUT_NOT_PERCENT:mode={a.get('margin_so_mode')}")
    return out


def export(mt5, symbol=None):
    if not mt5.initialize():
        raise SystemExit(f"MT5_INIT_FAILED {mt5.last_error()}")
    try:
        acct = mt5.account_info()
        if acct is None:
            raise SystemExit("MT5_NOT_LOGGED_IN")
        names = [symbol] if symbol else (discover_symbols(mt5) or list(CANDIDATES))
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
        ev = {
            "exported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "terminal_build": getattr(mt5.terminal_info(), "build", None) if mt5.terminal_info() else None,
            "symbol": pick(info, SYMBOL_FIELDS),
            "account_rules": account,
            "quote_at_export": ({"bid": tick.bid, "ask": tick.ask, "time": tick.time} if tick else None),
            "margin_for_min_lot": margin,
            "note": "Read-only export. Commission and financing must be confirmed from broker documents.",
        }
        ev["checks"] = consistency_checks(ev)
        return ev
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
        "_symbol": s["name"],
        "_account_currency": a.get("currency"),
        # Simulator menghitung dalam USD. Kode cek yang tidak kosong harus diselesaikan peninjau
        # (mis. akun USC: bagi nilai terminal dengan 100) sebelum spec boleh qualified.
        "_checks": list(evidence.get("checks", consistency_checks(evidence))),
    }


def safe_name(symbol):
    """Nama simbol aman untuk nama berkas Windows ('GOLD.i#' -> 'GOLD.i_')."""
    return "".join(c if c.isalnum() or c in ".-" else "_" for c in symbol)


def write_outputs(out, ev, suffix=""):
    os.makedirs(out, exist_ok=True)
    for name, payload in ((f"mt5_symbol_spec{suffix}.json", ev), (f"smallcap_spec{suffix}.draft.json", draft_spec(ev))):
        path = os.path.join(out, name)
        data = json.dumps(payload, indent=1, sort_keys=True, default=str).encode()
        with open(path, "wb") as f:
            f.write(data)
        print(f"{name} sha256={hashlib.sha256(data).hexdigest()}")
    checks = ",".join(ev["checks"]) or "OK"
    print(f"SPEC_EXPORTED symbol={ev['symbol']['name']} mode={ev['account_rules']['trade_mode_label']} checks={checks}")


def main(argv=None, mt5=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--symbol", action="append", help="boleh diulang; default: cari otomatis")
    ap.add_argument("--all", action="store_true", help="ekspor setiap simbol emas yang terlihat")
    a = ap.parse_args(argv)
    if mt5 is None:
        import MetaTrader5 as mt5  # hanya tersedia di Windows
    if a.all:
        if not mt5.initialize():
            raise SystemExit(f"MT5_INIT_FAILED {mt5.last_error()}")
        try:
            symbols = discover_symbols(mt5)
        finally:
            mt5.shutdown()
        if not symbols:
            raise SystemExit("SYMBOL_NOT_FOUND " + ",".join(CANDIDATES + PATTERNS))
    else:
        symbols = a.symbol or [None]
    multi = len(symbols) > 1 or a.all  # --all: nama berkas selalu bersufiks simbol
    for sym in symbols:
        ev = export(mt5, sym)
        write_outputs(a.out, ev, "_" + safe_name(ev["symbol"]["name"]) if multi else "")


if __name__ == "__main__":
    sys.exit(main())
