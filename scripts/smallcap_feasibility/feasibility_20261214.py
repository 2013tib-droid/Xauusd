"""PAKET-4-20261214 — matriks kelayakan modal kecil per produk broker (ARITMETIKA SPEC).

    python3 scripts/smallcap_feasibility/feasibility_20261214.py            # tulis keluaran
    python3 scripts/smallcap_feasibility/feasibility_20261214.py --check    # bandingkan dgn berkas ter-commit

Skrip riset offline. Tidak menyentuh MT5, tidak membaca data harga, tidak menjalankan backtest,
tidak membaca holdout, dan tidak mengubah sizing produksi. Sizing dihitung dengan fungsi yang
sudah ada: `xauusd.smallcap.kelayakan` (lots_at, _margin_check, breakeven_win_rate),
`xauusd.smallcap.spec.required_equity`, lalu dicek silang dengan `xauusd.engine.size_position`
(sumber kebenaran sizing produksi) dan `kelayakan.evaluate_profile` untuk base rate preregistrasi.

Input: reports/small_capital_feasibility_20261214/broker_evidence.json. Field `null` tetap
BELUM DIKETAHUI. Produk berstatus HYPOTHESIS dihitung dengan angka lead yang BELUM terverifikasi
dan diberi label HIPOTESIS di setiap baris. Hasil apa pun di sini bukan bukti profitabilitas.
"""

import argparse
import csv
import hashlib
import io
import json
import os
import sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from xauusd.engine import size_position  # noqa: E402
from xauusd.smallcap import BASE_RATES  # noqa: E402
from xauusd.smallcap import kelayakan as K  # noqa: E402
from xauusd.smallcap.spec import required_equity  # noqa: E402

OUT_DIR = os.path.join(ROOT, "reports", "small_capital_feasibility_20261214")
EVIDENCE = os.path.join(OUT_DIR, "broker_evidence.json")
LABEL = "PAKET-4-20261214 · ARITMETIKA SPEC — bukan backtest, bukan bukti edge, bukan izin trading"

CAPITALS = (100, 200, 300, 500, 1000)
STOPS = (5, 10, 12, 15, 21, 30)
# Baseline = semua rate yang sudah ditetapkan dokumen: 0,25% (TRADING_PLAN §8 tahap live awal),
# 0,5% (§3.4 sesudah DD 10% dan arm preregistrasi), 1% (§3.1 dan preregistrasi), 2/3/5/7%
# (arm preregistrasi; 5–7% skenario riset saja, bukan izin live).
BASELINE_RATES = (0.0025,) + tuple(BASE_RATES)
RATE_SOURCE = {0.0025: "TRADING_PLAN §8", 0.005: "TRADING_PLAN §3.4 + prereg", 0.01: "TRADING_PLAN §3.1 + prereg",
               0.02: "prereg", 0.03: "prereg", 0.05: "prereg (riset)", 0.07: "prereg (riset)"}
# Pengali drawdown kebijakan adaptive (preregistrasi): menghasilkan rate efektif, bukan rate baru.
ADAPTIVE_MULT = (1.0, 0.75, 0.5)
# Harga untuk margin dan komisi berbasis notional: ask pada ekspor MT5 owner 11 Des 2026 (S1).
PRICE = 3718.10
PRICE_STRESS = 5000.0
RR = 1.5  # TRADING_PLAN §5

# Skenario biaya pulang-pergi spread+slippage (USD/oz). Komisi berasal dari bukti produk bila ada;
# komisi yang tidak diketahui TIDAK diisi (baris menjadi BATAS_BAWAH / BERSYARAT).
COST_SCENARIOS = {
    "K0_TERAMATI": {"spread": None, "slip_per_fill": 0.0, "comm_mult": 1.0,
                       "label": "spread teramati produk (0 bila tak diketahui = batas bawah), slippage 0"},
    "K1_PREREG": {"spread": 0.30, "slip_per_fill": 0.0, "comm_mult": 1.0,
                  "label": "asumsi tabel preregistrasi 0,30 USD/oz pulang-pergi (BASELINE)"},
    "K2_ASUMSI": {"spread": 0.55, "slip_per_fill": 0.10, "comm_mult": 1.0,
                  "label": "ASUMSI: spread 0,55 (satu kutipan XM 11 Des) + slippage 0,10/fill"},
    "K3_STRESS": {"spread": 0.55 * 1.5, "slip_per_fill": 0.10 * 2, "comm_mult": 1.5,
                  "label": "ASUMSI stress gabungan prereg: spread x1,5, slippage x2, komisi x1,5"},
}
BASELINE_COST = "K1_PREREG"
SWAP_XM_USD_PER_OZ_NIGHT = 0.7475  # S1: 74,75 USD/lot/malam / 100 oz; satu-satunya swap yang terbukti


def _v(field):
    return field[0] if isinstance(field, list) else field


def load_evidence(path=EVIDENCE):
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    return json.loads(raw), hashlib.sha256(raw.encode("utf-8")).hexdigest()


def derived_commissions():
    """Rekonstruksi angka komisi DERIVED dari teks resmi Dukascopy (S6, S9)."""
    mt5 = (Fraction("11.5") + 2 * Fraction("0.5")) / 2 / 100_000 * Fraction(str(PRICE)) * 100
    jforex = Fraction("52.5") / 1_000_000 * Fraction(str(PRICE))
    return {"DUKA_BANK_MT5_XAUUSD": round(float(mt5), 2), "DUKA_BANK_JFOREX_XAUUSD": round(float(jforex), 4)}


def compute_profile(p):
    """Profil gaya kelayakan dalam satuan oz USD-ekuivalen, atau None bila tidak dihitung."""
    c = p["compute"]
    if c["mode"] == "NONE":
        return None
    if c["mode"] == "EVIDENCE":
        prof = {"contract_size": _v(p["usd_oz_per_lot"]), "min_lot": _v(p["min_lot"]),
                "lot_step": _v(p["lot_step"]) if _v(p["lot_step"]) is not None else c.get("lot_step_assumed"),
                "max_lot": _v(p["max_lot"]),
                "leverage": _v(p["gold_leverage"]) if isinstance(_v(p["gold_leverage"]), (int, float)) else None,
                "stop_out_level": _v(p["stop_out_pct"]) if isinstance(_v(p["stop_out_pct"]), (int, float)) else None}
    else:
        prof = {"contract_size": c["usd_oz_per_lot"], "min_lot": c["min_lot"], "lot_step": c["lot_step"],
                "max_lot": None, "leverage": c["leverage"], "stop_out_level": c["stop_out_level"]}
    prof.update({"commission_per_lot_side": c.get("commission_per_lot_side"),
                 "slippage": c.get("slippage_usd_per_oz"),
                 "financing_per_lot_night": c.get("financing_per_lot_night"),
                 "_mode": c["mode"], "_spread_observed": _v(p.get("spread_observed_usd_per_oz", [None]))})
    return prof


def _scenario_profile(prof, scen):
    s = COST_SCENARIOS[scen]
    spread = s["spread"] if s["spread"] is not None else (prof["_spread_observed"] or 0.0)
    rtc = spread + 2 * s["slip_per_fill"]
    q = dict(prof)
    if K._num(prof["commission_per_lot_side"]):
        q["commission_per_lot_side"] = prof["commission_per_lot_side"] * s["comm_mult"]
    # Slippage dianggap "diketahui" hanya bila buktinya ada; asumsi skenario tidak mengubah status biaya.
    return q, rtc


def row_for(pid, prof, scen, equity, stop, rate, price=PRICE):
    q, rtc = _scenario_profile(prof, scen)
    cs, min_lot, step = q["contract_size"], q["min_lot"], q["lot_step"]
    comm = q["commission_per_lot_side"]
    lots, per_lot = K.lots_at(q, equity, rate, stop, rtc)
    fits = lots >= min_lot
    cost_oz = rtc + (2 * comm / cs if K._num(comm) else 0.0)
    need = required_equity(type("S", (), {"min_lot": min_lot, "contract_size": cs}), stop, cost_oz, rate)
    budget = equity * rate
    unknown = [k for k in ("commission_per_lot_side", "slippage") if not K._num(q.get(k))]
    pending = list(unknown)
    min_risk = min_lot * per_lot
    row = {
        "product": pid, "mode": prof["_mode"], "cost_scenario": scen, "capital_usd": equity,
        "stop_usd_per_oz": stop, "rate_pct": round(rate * 100, 4), "rate_source": RATE_SOURCE.get(rate, "efektif"),
        "budget_usd": round(budget, 6), "round_trip_cost_usd_per_oz": round(cost_oz, 6),
        "risk_per_lot_usd": round(per_lot, 6), "ideal_lots": round(budget / per_lot, 6),
        "exec_lots": lots if fits else 0.0, "min_lot": min_lot, "min_exposure_oz": round(min_lot * cs, 6),
        "min_lot_risk_usd": round(min_risk, 6), "min_lot_risk_pct": round(min_risk / equity * 100, 4),
        "overrun_x_if_forced": round(min_risk / budget, 4),
        "rounding_unused_budget_pct": round((budget - lots * per_lot) / budget * 100, 4) if fits else None,
        "required_capital_usd": round(need, 4),
        "smallest_ladder_rung": next((c for c in K.CAPITAL_LADDER if c >= need), None),
        "smallest_owner_capital": next((c for c in CAPITALS if c >= need), None),
        "breakeven_wr_pct": None, "margin_min_lot_usd": None, "margin_level_at_sl_pct": None,
        "stop_out_before_sl": None, "cost_basis": "BATAS_BAWAH" if unknown else "LENGKAP",
    }
    be = K.breakeven_win_rate(stop, RR, per_lot, cs, rtc, comm)
    row["breakeven_wr_pct"] = None if be is None else round(be * 100, 3)
    lev = q.get("leverage")
    if K._num(lev):
        m = K._margin_check(q, min_lot, min_risk, equity, price, lev)
        row["margin_min_lot_usd"] = round(m["usd"], 4)
        if fits:
            mm = K._margin_check(q, lots, lots * per_lot, equity, price, lev)
            row["margin_level_at_sl_pct"] = round(mm["margin_level_pct_at_sl"], 2)
            row["stop_out_before_sl"] = mm["stop_out_before_sl"]
            if mm["stop_out_before_sl"] is None:
                pending.append("stop_out_level")
            margin_ok = mm["fits_equity"]
        else:
            margin_ok = True
    else:
        margin_ok = True
        if fits:
            pending.append("margin")
    if not fits:
        verdict = "TOLAK_MIN_LOT"
    elif not margin_ok:
        verdict = "TOLAK_MARGIN"
    elif row["stop_out_before_sl"]:
        verdict = "TOLAK_STOP_OUT"
    elif pending:
        verdict = "BERSYARAT"
    else:
        verdict = "LAYAK_ARITMETIKA"
    if prof["_mode"] == "HYPOTHESIS" and verdict != "TOLAK_MIN_LOT":
        verdict = "HIPOTESIS_" + verdict
    row["verdict"] = verdict
    row["pending"] = ";".join(pending)
    # Cek silang dengan sizing produksi (engine.size_position, kebijakan skip §3.2).
    cost_per_lot = rtc * cs + (2 * comm if K._num(comm) else 0.0)
    e_lot, _ = size_position(equity, stop, rate * 100, min_lot=min_lot, lot_step=step,
                             max_lot=q["max_lot"] if K._num(q["max_lot"]) else 1e9,
                             undersized_policy="skip", cost_per_lot=cost_per_lot, contract_size=cs)
    row["engine_agrees"] = (e_lot > 0) == fits and (not fits or abs(e_lot - lots) <= step * 1e-6 + 1e-12)
    return row


def crosscheck_evaluate_profile(pid, prof, rows):
    """Untuk base rate preregistrasi: verdict/lot harus sama dengan kelayakan.evaluate_profile."""
    bad = 0
    for equity in CAPITALS:
        q, rtc = _scenario_profile(prof, BASELINE_COST)
        rep = K.evaluate_profile(pid, q, equity, STOPS, rtc, PRICE if K._num(q.get("leverage")) else None)
        ref = {(r["stop_usd_per_oz"], r["rate"]): r for r in rep["rows"]}
        for r in rows:
            if r["cost_scenario"] != BASELINE_COST or r["capital_usd"] != equity or r["rate_pct"] == 0.25:
                continue
            e = ref[(r["stop_usd_per_oz"], r["rate_pct"] / 100)]
            mine = r["verdict"].replace("HIPOTESIS_", "")
            if e["verdict"] != mine or abs(e["lots"] - r["exec_lots"]) > 1e-9 \
                    or abs(e["required_equity_usd"] - r["required_capital_usd"]) > 1e-3:
                bad += 1
    return bad


def tier_table():
    """Modal minimum per tingkat exposure minimum (oz USD-ekuivalen) — parametrik, tanpa broker."""
    out = []
    for oz in (0.01, 0.1, 1.0):
        for stop in STOPS:
            for rate in BASELINE_RATES:
                for cost in (0.0, 0.30, 0.55, 0.75, 1.0, 1.5):
                    need = (stop + cost) * oz / rate
                    out.append({"min_exposure_oz": oz, "stop_usd_per_oz": stop, "rate_pct": round(rate * 100, 4),
                                "round_trip_cost_usd_per_oz": cost, "required_capital_usd": round(need, 4)})
    return out


def adaptive_table():
    out = []
    for oz in (0.01, 0.1, 1.0):
        for rate in BASE_RATES:
            for mult in ADAPTIVE_MULT:
                eff = rate * mult
                for stop in (12, 21):
                    out.append({"min_exposure_oz": oz, "base_rate_pct": rate * 100, "dd_multiplier": mult,
                                "effective_rate_pct": round(eff * 100, 4), "stop_usd_per_oz": stop,
                                "required_capital_usd_K1": round((stop + 0.30) * oz / eff, 4)})
    return out


def swap_table(products):
    """Sensitivitas swap: hanya produk dengan bukti swap (XM Standard). Satu malam dan Rabu (3x)."""
    out = []
    for nights in (0, 1, 3):
        for stop in (12, 21):
            for oz, label in ((1.0, "1 oz (XM Standard 0,01 lot)"), (0.01, "0,01 oz (HIPOTESIS skala XM)")):
                cost = 0.30 + nights * SWAP_XM_USD_PER_OZ_NIGHT
                out.append({"nights": nights, "stop_usd_per_oz": stop, "min_exposure": label,
                            "cost_usd_per_oz_incl_swap": round(cost, 4),
                            "required_capital_1pct_usd": round((stop + cost) * oz / 0.01, 4),
                            "required_capital_7pct_usd": round((stop + cost) * oz / 0.07, 4)})
    return out


def breakeven_table():
    """Win rate impas pada RR 1,5 per SL dan biaya pulang-pergi (USD/oz). Aritmetika, bukan target."""
    out = []
    for stop in STOPS:
        for cost in (0.0, 0.30, 0.55, 0.75, 1.0, 1.5):
            be = K.breakeven_win_rate(stop, RR, stop + cost, 1.0, cost, None)
            out.append({"stop_usd_per_oz": stop, "round_trip_cost_usd_per_oz": cost, "rr": RR,
                        "breakeven_wr_pct": None if be is None else round(be * 100, 3)})
    return out


def build():
    ev, digest = load_evidence()
    rows, xchk = [], {}
    for p in ev["products"]:
        prof = compute_profile(p)
        if prof is None:
            continue
        prows = [row_for(p["id"], prof, scen, eq, st, rt)
                 for scen in COST_SCENARIOS for eq in CAPITALS for st in STOPS for rt in BASELINE_RATES]
        rows += prows
        xchk[p["id"]] = {"evaluate_profile_mismatches": crosscheck_evaluate_profile(p["id"], prof, prows),
                         "engine_size_position_mismatches": sum(not r["engine_agrees"] for r in prows)}
    derived = derived_commissions()
    for pid, val in derived.items():
        rec = next(p for p in ev["products"] if p["id"] == pid)
        xchk[pid]["derived_commission_matches_evidence"] = abs(_v(rec["commission_per_lot_side_usd"]) - val) < 1e-6
    summary = {"label": LABEL, "evidence_sha256": digest, "price_for_margin_and_commission": PRICE,
               "capitals_usd": list(CAPITALS), "stops_usd_per_oz": list(STOPS),
               "baseline_rates_pct": [r * 100 for r in BASELINE_RATES], "baseline_cost_scenario": BASELINE_COST,
               "cost_scenarios": {k: v["label"] for k, v in COST_SCENARIOS.items()}, "rr": RR,
               "capital_ladder_amendment01_usd": list(K.CAPITAL_LADDER), "crosscheck": xchk,
               "classification": {p["id"]: p["classification"] for p in ev["products"]},
               "verdict_counts_baseline": {}}
    for p in ev["products"]:
        sel = [r for r in rows if r["product"] == p["id"] and r["cost_scenario"] == BASELINE_COST]
        if not sel:
            continue
        summary["verdict_counts_baseline"][p["id"]] = {
            str(c): {v: sum(1 for r in sel if r["capital_usd"] == c and r["verdict"] == v)
                     for v in sorted({r["verdict"] for r in sel})} for c in CAPITALS}
    return rows, summary, tier_table(), adaptive_table(), swap_table(ev["products"]), breakeven_table()


def _csv(rows):
    buf = io.StringIO()
    keys = [k for k in rows[0] if k != "engine_agrees"]
    w = csv.DictWriter(buf, fieldnames=keys, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in keys})
    return buf.getvalue()


def outputs():
    rows, summary, tiers, adaptive, swap, breakeven = build()
    return {
        "feasibility_matrix.csv": _csv(rows),
        "capital_tiers.csv": _csv(tiers),
        "adaptive_effective_rates.csv": _csv(adaptive),
        "swap_sensitivity.csv": _csv(swap),
        "breakeven_winrate.csv": _csv(breakeven),
        "feasibility_summary.json": json.dumps(summary, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="gagal bila keluaran berbeda dari berkas ter-commit")
    a = ap.parse_args(argv)
    outs = outputs()
    summ = json.loads(outs["feasibility_summary.json"])
    bad = {k: v for k, v in summ["crosscheck"].items()
           if v["evaluate_profile_mismatches"] or v["engine_size_position_mismatches"]
           or v.get("derived_commission_matches_evidence") is False}
    if bad:
        print("CEK SILANG GAGAL:", json.dumps(bad), file=sys.stderr)
        return 2
    if a.check:
        stale = [n for n, body in outs.items()
                 if not os.path.exists(os.path.join(OUT_DIR, n))
                 or open(os.path.join(OUT_DIR, n), encoding="utf-8").read() != body]
        if stale:
            print("KELUARAN KEDALUWARSA:", ", ".join(stale), file=sys.stderr)
            return 1
        print("OK: keluaran sama dengan berkas ter-commit; cek silang 0 selisih")
        return 0
    for n, body in outs.items():
        with open(os.path.join(OUT_DIR, n), "w", encoding="utf-8", newline="") as f:
            f.write(body)
    print(f"{LABEL}\nditulis ke {os.path.relpath(OUT_DIR, ROOT)}: " + ", ".join(outs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
