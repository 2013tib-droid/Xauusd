"""Kelayakan modal per profil akun (Standard / Micro) — ARITMETIKA SPEC, bukan backtest.

    python3 -m xauusd.smallcap.kelayakan \\
        --profile configs/smallcap_profiles/xm_ultra_low_standard_gold_i.reported.json \\
        --profile configs/smallcap_profiles/xm_micro_goldmicro.template.json \\
        --equity 100 --stop 12 --stop 21 --round-trip-cost 0.30 --price 3750

Untuk tiap profil, tiap base rate preregistrasi (0,5/1/2/3/5/7%) dan tiap jarak stop, alat ini
menghitung lot yang muat di anggaran (dibulatkan KE BAWAH ke lot_step, sama dengan simulator),
apakah lot minimum tercapai (TRADING_PLAN §3.2), modal minimum (`spec.required_equity`), modal
terkecil di tangga amandemen 01 yang lolos, dan margin lot itu di harga --price.

Profil boleh tidak lengkap. Field yang `null` berarti BELUM DIKETAHUI: hitungan yang
membutuhkannya ditandai TIDAK DAPAT DIHITUNG, tidak pernah diisi tebakan. Status
`qualified` profil tidak diubah alat ini, dan keluarannya tidak mengotorisasi apa pun.
"""

import argparse
from fractions import Fraction
import json
import math
import os
from types import SimpleNamespace

from . import BASE_RATES
from .spec import required_equity

LABEL = "ARITMETIKA SPEC — bukan backtest, bukan bukti edge, bukan izin trading"
# Tangga modal cadangan yang dibekukan di amandemen 01 (USD).
CAPITAL_LADDER = (100, 250, 500, 1000, 2000)
SIZING_FIELDS = ("contract_size", "min_lot", "lot_step")


def _num(v):
    return v is not None and not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)


def load_profile(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    name = raw.get("_profile") or os.path.splitext(os.path.basename(path))[0]
    return name, raw


def missing(raw, fields):
    return [k for k in fields if not _num(raw.get(k))]


def lots_at(raw, equity, rate, stop, rtc, *, nights=0):
    """Lot yang muat di anggaran: floor(anggaran / (risiko per lot x step)) x step (seperti simulate)."""
    def f(value):
        return Fraction(str(value))

    cs, step = f(raw["contract_size"]), f(raw["lot_step"])
    comm = raw.get("commission_per_lot_side")
    per_lot = (f(stop) + f(rtc)) * cs + (2 * f(comm) if _num(comm) else 0)
    if nights:
        financing = raw.get("financing_per_lot_night")
        if not _num(financing):
            raise ValueError("financing_per_lot_night belum diketahui")
        per_lot += nights * f(max(0, financing))
    n = f(equity) * f(rate) // (per_lot * step)
    if _num(raw.get("max_lot")):
        n = min(n, f(raw["max_lot"]) // step)
    return float(n * step), float(per_lot)


def evaluate_profile(name, raw, equity, stops, rtc, price=None, *, nights=0):
    out = {"profile": name, "source": raw.get("source", ""), "qualified": raw.get("qualified") is True,
           "symbol": raw.get("_symbol"), "account_currency": raw.get("_account_currency")}
    if type(nights) is not int or nights < 0:
        raise ValueError("nights harus bilangan bulat >= 0")
    gaps = missing(raw, SIZING_FIELDS + (("financing_per_lot_night",) if nights else ()))
    out["unknown_fields"] = [k for k in ("contract_size", "min_lot", "lot_step", "max_lot", "leverage",
                                         "stop_out_level", "commission_per_lot_side", "slippage",
                                         "financing_per_lot_night") if not _num(raw.get(k))]
    if gaps:
        out["status"] = "TIDAK DAPAT DIHITUNG"
        out["reason"] = "field sizing belum diketahui: " + ", ".join(gaps)
        return out
    if raw["min_lot"] < raw["lot_step"] - 1e-12 or abs(raw["min_lot"] / raw["lot_step"]
                                                         - round(raw["min_lot"] / raw["lot_step"])) > 1e-9:
        out["status"] = "TIDAK DAPAT DIHITUNG"
        out["reason"] = "min_lot bukan kelipatan lot_step"
        return out
    out["status"] = "DIHITUNG"
    if out["account_currency"] not in (None, "USD"):
        out["warning"] = f"mata uang akun {out['account_currency']}: semua angka di sini dalam USD; konversi belum diverifikasi"
    comm = raw.get("commission_per_lot_side")
    cost_oz = rtc + (2 * comm / raw["contract_size"] if _num(comm) else 0.0)
    if nights:
        cost_oz += nights * max(0, raw["financing_per_lot_night"]) / raw["contract_size"]
    spec = SimpleNamespace(min_lot=raw["min_lot"], contract_size=raw["contract_size"])
    lev = raw.get("leverage")
    rows = []
    for stop in stops:
        for rate in BASE_RATES:
            lot, per_lot = lots_at(raw, equity, rate, stop, rtc, nights=nights)
            fits = lot >= raw["min_lot"]
            need = required_equity(spec, stop, cost_oz, rate)
            row = {"stop_usd_per_oz": stop, "rate": rate, "lots": lot if fits else 0.0,
                   "min_lot_fits": fits, "required_equity_usd": need,
                   "smallest_ladder_rung": next((c for c in CAPITAL_LADDER if c >= need), None),
                   "planned_risk_pct": (lot * per_lot / equity * 100) if fits else None}
            if not fits:
                row["skip"] = "MIN_LOT"
            if price is None or not _num(lev):
                row["margin"] = "TIDAK DAPAT DIHITUNG (" + ("--price tidak diberikan" if price is None
                                                             else "leverage belum diketahui") + ")"
            elif fits:
                m = lot * raw["contract_size"] * price / lev
                row["margin"] = {"usd": m, "fits_equity": m <= equity,
                                 "margin_level_pct_at_entry": equity / m * 100 if m > 0 else None}
            else:
                row["margin"] = "TIDAK RELEVAN (lot minimum tidak muat)"
            rows.append(row)
    out["rows"] = rows
    return out


def report(profiles, equity, stops, rtc, price=None, *, nights=0):
    return {"label": LABEL, "equity_usd": equity, "stops_usd_per_oz": list(stops),
            "round_trip_cost_usd_per_oz_assumed": rtc, "price_for_margin": price,
            "capital_ladder_usd": list(CAPITAL_LADDER), "carry_nights_assumed": nights,
            "profiles": [evaluate_profile(n, r, equity, stops, rtc, price, nights=nights) for n, r in profiles]}


def to_text(rep):
    L = [f"KELAYAKAN MODAL — {rep['label']}",
         f"Modal USD {rep['equity_usd']:g}; biaya pulang-pergi diasumsikan {rep['round_trip_cost_usd_per_oz_assumed']:g} "
         f"USD/oz; asumsi rollover {rep['carry_nights_assumed']}; harga margin {rep['price_for_margin'] if rep['price_for_margin'] is not None else '-'}.", ""]
    for p in rep["profiles"]:
        L.append(f"## {p['profile']}  (qualified={p['qualified']}; sumber: {p['source'] or '-'})")
        if p["unknown_fields"]:
            L.append(f"   Belum diketahui: {', '.join(p['unknown_fields'])}")
        if p["status"] != "DIHITUNG":
            L += [f"   {p['status']}: {p['reason']}", ""]
            continue
        if "warning" in p:
            L.append(f"   PERINGATAN: {p['warning']}")
        L.append("   SL     Risiko  Lot      Min-lot  Modal minimum  Tangga  Margin")
        for r in p["rows"]:
            m = r["margin"]
            mtxt = m if isinstance(m, str) else f"{m['usd']:.2f}{'' if m['fits_equity'] else ' > modal'}"
            if not r["min_lot_fits"]:
                mtxt = "-"
            L.append(f"   {r['stop_usd_per_oz']:<6g} {r['rate']*100:>5g}%  {r['lots']:<8g} "
                     f"{'muat' if r['min_lot_fits'] else 'SKIP':<8} {r['required_equity_usd']:>13.2f}  "
                     f"{(r['smallest_ladder_rung'] or '> 2000')!s:>6}  {mtxt}")
        L.append("")
    L.append("Bukan backtest. Lot minimum yang tidak muat berarti setup dilewati (TRADING_PLAN §3.2), "
             "risiko tidak pernah dibesarkan. Risiko 5–7% hanya skenario riset.")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", action="append", required=True, help="JSON spec/profil; boleh diulang")
    ap.add_argument("--equity", type=float, default=100.0)
    ap.add_argument("--stop", type=float, action="append", help="jarak stop USD/oz; default 12 dan 21 (§3.2)")
    ap.add_argument("--round-trip-cost", type=float, default=0.30,
                    help="asumsi spread+slippage pulang-pergi USD/oz (default tabel preregistrasi)")
    ap.add_argument("--price", type=float, help="harga emas untuk hitung margin (opsional)")
    ap.add_argument("--nights", type=int, default=0, help="allowance unit rollover (default 0 untuk matriks dasar)")
    ap.add_argument("--json", help="tulis laporan JSON ke path ini")
    a = ap.parse_args(argv)
    for name, v in (("--equity", a.equity), ("--round-trip-cost", a.round_trip_cost)):
        if not math.isfinite(v) or v < 0 or (name == "--equity" and v == 0):
            ap.error(f"{name} harus angka berhingga positif")
    if a.nights < 0:
        ap.error("--nights harus >= 0")
    stops = a.stop or [12.0, 21.0]
    if any(not math.isfinite(s) or s <= 0 for s in stops) or (a.price is not None and not (math.isfinite(a.price)
                                                                                           and a.price > 0)):
        ap.error("--stop dan --price harus angka berhingga > 0")
    rep = report([load_profile(p) for p in a.profile], a.equity, stops, a.round_trip_cost, a.price, nights=a.nights)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    print(to_text(rep))
    return rep


if __name__ == "__main__":
    main()
