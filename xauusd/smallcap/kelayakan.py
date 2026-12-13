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

Q22-F1 (v1.54): komisi/slippage yang `null` dulu diam-diam dianggap nol. Sekarang setiap baris
membawa `cost_basis` (LENGKAP atau BATAS_BAWAH) dan `verdict` fail-closed:

  TOLAK_MIN_LOT    lot minimum tidak muat bahkan pada biaya batas bawah — pasti, karena biaya
                   yang belum diketahui tidak negatif dan hanya memperbesar risiko per lot.
  TOLAK_MARGIN     margin lot minimum melebihi modal.
  TOLAK_STOP_OUT   setelah rugi sebesar SL, margin level <= stop_out_level: broker melikuidasi
                   posisi sebelum (atau tepat saat) SL tercapai, jadi rencana risiko tidak sah.
  BERSYARAT        lolos semua cek yang bisa dihitung, tetapi ada biaya/field yang belum
                   diketahui. `max_commission_per_side_for_min_lot` menyebut batas komisi yang
                   masih muat. Bukan "layak".
  LAYAK_ARITMETIKA semua input diketahui dan semua cek lolos. Tetap bukan kualifikasi spec,
                   bukan bukti edge, bukan izin trading.

`breakeven_win_rate` (dengan --rr, default 1,5 sesuai TRADING_PLAN §5) adalah win rate minimum
agar ekspektasi per trade >= 0 sesudah biaya yang diketahui. Target win rate owner tidak
menggantikan gate acceptance Phase 03C (Q23-F1); angka ini hanya aritmetika.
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


COST_FIELDS = ("commission_per_lot_side", "slippage")
VERDICTS = ("TOLAK_MIN_LOT", "TOLAK_MARGIN", "TOLAK_STOP_OUT", "BERSYARAT", "LAYAK_ARITMETIKA")


def _margin_check(raw, lot, loss, equity, price, leverage):
    """Margin lot `lot` dan margin level sesudah rugi `loss`; None bila tidak bisa dihitung."""
    m = lot * raw["contract_size"] * price / leverage
    after = equity - loss
    out = {"usd": m, "fits_equity": m <= equity,
           "margin_level_pct_at_entry": equity / m * 100 if m > 0 else None,
           "margin_level_pct_at_sl": after / m * 100 if m > 0 else None}
    so = raw.get("stop_out_level")
    if _num(so):
        out["stop_out_before_sl"] = out["margin_level_pct_at_sl"] is not None and out["margin_level_pct_at_sl"] <= so
    else:
        out["stop_out_before_sl"] = None
    return out


def breakeven_win_rate(stop, rr, per_lot_loss, cs, rtc, comm):
    """Win rate impas p* = loss / (win + loss) per lot, sesudah biaya yang diketahui.

    Win = rr x stop x cs - biaya pulang-pergi; loss = per_lot_loss (stop + biaya). None bila
    trade menang pun tidak menutup biaya (tidak ada win rate yang impas)."""
    win = Fraction(str(rr)) * Fraction(str(stop)) * Fraction(str(cs)) - Fraction(str(rtc)) * Fraction(str(cs))
    if _num(comm):
        win -= 2 * Fraction(str(comm))
    loss = Fraction(str(per_lot_loss))
    if win <= 0:
        return None
    return float(loss / (win + loss))


def evaluate_profile(name, raw, equity, stops, rtc, price=None, *, nights=0, rr=1.5):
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
    unknown_costs = missing(raw, COST_FIELDS)
    out["cost_basis"] = "BATAS_BAWAH" if unknown_costs else "LENGKAP"
    if unknown_costs:
        out["cost_basis_note"] = ("biaya belum diketahui (" + ", ".join(unknown_costs) + "): risiko per lot, "
                                  "modal minimum dan win rate impas di sini adalah BATAS BAWAH; baris yang "
                                  "lolos hanya BERSYARAT")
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
            row["cost_basis"] = out["cost_basis"]
            row["breakeven_win_rate"] = breakeven_win_rate(stop, rr, per_lot, raw["contract_size"], rtc,
                                                           raw.get("commission_per_lot_side"))
            pending = list(unknown_costs)
            if not fits:
                row["skip"] = "MIN_LOT"
            else:
                # Komisi per sisi maksimum (total, termasuk yang sudah diketahui) yang masih
                # membuat LOT MINIMUM muat di anggaran.
                budget = Fraction(str(equity)) * Fraction(str(rate))
                head = (budget / Fraction(str(raw["min_lot"])) - (Fraction(str(stop)) + Fraction(str(rtc)))
                        * Fraction(str(raw["contract_size"]))
                        - (nights * Fraction(str(max(0, raw["financing_per_lot_night"]))) if nights else 0)) / 2
                row["max_commission_per_side_for_min_lot"] = float(head)
            if price is None or not _num(lev):
                row["margin"] = "TIDAK DAPAT DIHITUNG (" + ("--price tidak diberikan" if price is None
                                                             else "leverage belum diketahui") + ")"
                if fits:
                    pending.append("margin")
            elif fits:
                row["margin"] = _margin_check(raw, lot, lot * per_lot, equity, price, lev)
                stress = _margin_check(raw, lot, lot * per_lot, equity, price, lev * 0.5)
                row["margin"]["stop_out_before_sl_leverage_x0.5"] = stress["stop_out_before_sl"]
                if row["margin"]["stop_out_before_sl"] is None:
                    pending.append("stop_out_level")
            else:
                row["margin"] = "TIDAK RELEVAN (lot minimum tidak muat)"
            if not fits:
                row["verdict"] = "TOLAK_MIN_LOT"
            elif isinstance(row["margin"], dict) and not row["margin"]["fits_equity"]:
                row["verdict"] = "TOLAK_MARGIN"
            elif isinstance(row["margin"], dict) and row["margin"]["stop_out_before_sl"]:
                row["verdict"] = "TOLAK_STOP_OUT"
            elif pending:
                row["verdict"] = "BERSYARAT"
                row["pending"] = pending
            else:
                row["verdict"] = "LAYAK_ARITMETIKA"
            rows.append(row)
    out["rows"] = rows
    # Jarak stop terjauh yang masih muat dengan lot minimum, per rate. Informasi saja: TRADING_PLAN
    # melarang memperpendek stop demi ukuran posisi; stop ditentukan struktur pasar, bukan modal.
    out["max_stop_usd_per_oz_at_min_lot"] = {
        str(rate): float(Fraction(str(equity)) * Fraction(str(rate))
                         / (Fraction(str(raw["min_lot"])) * Fraction(str(raw["contract_size"])))
                         - Fraction(str(cost_oz)))
        for rate in BASE_RATES}
    out["verdict_counts"] = {v: sum(r["verdict"] == v for r in rows) for v in VERDICTS}
    return out


def report(profiles, equity, stops, rtc, price=None, *, nights=0, rr=1.5):
    return {"label": LABEL, "equity_usd": equity, "stops_usd_per_oz": list(stops),
            "round_trip_cost_usd_per_oz_assumed": rtc, "price_for_margin": price,
            "capital_ladder_usd": list(CAPITAL_LADDER), "carry_nights_assumed": nights, "rr": rr,
            "profiles": [evaluate_profile(n, r, equity, stops, rtc, price, nights=nights, rr=rr)
                         for n, r in profiles]}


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
        if p.get("cost_basis") == "BATAS_BAWAH":
            L.append(f"   BIAYA: {p['cost_basis_note']}")
        L.append(f"   SL     Risiko  Lot      Min-lot  Modal minimum  Tangga  Margin      WR impas@{rep['rr']:g}R  Verdict")
        for r in p["rows"]:
            m = r["margin"]
            mtxt = m if isinstance(m, str) else f"{m['usd']:.2f}{'' if m['fits_equity'] else ' > modal'}"
            if not r["min_lot_fits"]:
                mtxt = "-"
            wr = r["breakeven_win_rate"]
            wtxt = "-" if wr is None else f"{wr*100:.1f}%" + ("+" if r["cost_basis"] == "BATAS_BAWAH" else "")
            L.append(f"   {r['stop_usd_per_oz']:<6g} {r['rate']*100:>5g}%  {r['lots']:<8g} "
                     f"{'muat' if r['min_lot_fits'] else 'SKIP':<8} {r['required_equity_usd']:>13.2f}"
                     f"{'+' if r['cost_basis'] == 'BATAS_BAWAH' else ' '} "
                     f"{(r['smallest_ladder_rung'] or '> 2000')!s:>6}  {mtxt:<10}  {wtxt:>12}  {r['verdict']}")
        ms = p["max_stop_usd_per_oz_at_min_lot"]
        L.append("   SL terjauh yang muat dengan lot minimum (USD/oz"
                 + (", batas atas karena biaya belum lengkap" if p.get("cost_basis") == "BATAS_BAWAH" else "")
                 + "): " + ", ".join(f"{float(k)*100:g}% " + (f"{v:.2f}" if v > 0 else "tidak ada")
                                    for k, v in ms.items())
                 + " — informasi, BUKAN anjuran memperpendek stop.")
        L.append("")
    L.append("Bukan backtest. Lot minimum yang tidak muat berarti setup dilewati (TRADING_PLAN §3.2), "
             "risiko tidak pernah dibesarkan. Risiko 5–7% hanya skenario riset.")
    L.append("'+' = batas bawah (biaya belum diketahui). WR impas = win rate minimum agar ekspektasi >= 0 "
             "pada RR itu; win rate tinggi bukan bukti edge.")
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
    ap.add_argument("--rr", type=float, default=1.5, help="reward:risk untuk win rate impas (default 1,5, §5)")
    ap.add_argument("--json", help="tulis laporan JSON ke path ini")
    a = ap.parse_args(argv)
    for name, v in (("--equity", a.equity), ("--round-trip-cost", a.round_trip_cost)):
        if not math.isfinite(v) or v < 0 or (name == "--equity" and v == 0):
            ap.error(f"{name} harus angka berhingga positif")
    if a.nights < 0:
        ap.error("--nights harus >= 0")
    if not math.isfinite(a.rr) or a.rr <= 0:
        ap.error("--rr harus angka berhingga > 0")
    stops = a.stop or [12.0, 21.0]
    if any(not math.isfinite(s) or s <= 0 for s in stops) or (a.price is not None and not (math.isfinite(a.price)
                                                                                           and a.price > 0)):
        ap.error("--stop dan --price harus angka berhingga > 0")
    rep = report([load_profile(p) for p in a.profile], a.equity, stops, a.round_trip_cost, a.price,
                 nights=a.nights, rr=a.rr)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=1)
    print(to_text(rep))
    return rep


if __name__ == "__main__":
    main()
