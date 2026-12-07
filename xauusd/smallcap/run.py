"""Evaluasi 12 akun RQ-01 + bootstrap + stress, dengan gerbang kualifikasi.

    python3 -m xauusd.smallcap.run --synthetic --paths 2000 --out reports/smallcap_synthetic
    python3 -m xauusd.smallcap.run --units units.csv --spec spec.json --out <dir>

Tanpa --synthetic, spec broker DAN manifest unit harus berstatus qualified; kalau tidak,
perintah ini menolak berjalan. Selama Phase 04 belum diotorisasi, hanya mode sintetis
yang dapat dipakai, dan outputnya berlabel SYNTHETIC.
"""

import argparse
import json
import os

import numpy as np

from . import BASE_RATES, BLOCK, INITIAL_EQUITY, MIN_CLOSED_TRADES, PATHS, POLICIES, SEED
from .bootstrap import block_indices, pct, probability
from .simulate import SKIP_REASONS, simulate
from .spec import BrokerSpec, stress_set
from .units import load_csv, to_arrays, validate_stream

SYNTHETIC_LABEL = "SYNTHETIC — mekanika saja, BUKAN bukti edge/profitabilitas"

# Spesifikasi ilustratif = asumsi tabel preregistrasi (100 oz/lot, 0,01 lot, biaya
# pulang-pergi 0,30 USD/oz). BELUM diverifikasi terhadap akun XM owner.
ILLUSTRATIVE_SPEC = BrokerSpec(
    contract_size=100, min_lot=0.01, lot_step=0.01, max_lot=50, leverage=500,
    stop_out_level=20, commission_per_lot_side=0.0, slippage=0.05,
    source="ILLUSTRATIVE — belum diverifikasi broker", qualified=False,
)


def chronological(arr, spec, rate, policy, stress, initial_equity=INITIAL_EQUITY):
    n = len(arr["side"])
    r = simulate(arr, np.arange(n)[None, :], spec, rate, policy, stress, initial_equity)
    executed = int(r["executed"][0])
    executed_idx = np.flatnonzero(r["lots"][0] > 0)
    planned = r["planned_pct"][0][~np.isnan(r["planned_pct"][0])]
    loss = r["loss_pct"][0][~np.isnan(r["loss_pct"][0])]
    lots = r["lots"][0][r["lots"][0] > 0]
    out = {
        "opportunities": n, "executed": executed,
        "skips": {k: int(v[0]) for k, v in r["skips"].items()},
        "skip_rates": {k: int(v[0]) / n for k, v in r["skips"].items()},
        "closed_trades": executed, "censored": bool(r["censored"][0]),
        "stop_out": bool(r["stop_out"][0]), "ruin": bool(r["ruin"][0]),
        "hit_50pct_loss": bool(r["hit50"][0]),
        "terminal_equity": float(r["terminal"][0]),
        "max_drawdown_mtm": float(r["max_dd"][0]),
        "longest_losing_streak": int(r["max_streak"][0]),
        "deployed_lots": float(lots.sum()),
    }
    if executed < MIN_CLOSED_TRADES:
        out["status"] = "NOT EVALUABLE"
        out["reason"] = f"closed trades {executed} < floor {MIN_CLOSED_TRADES}"
        return out, executed_idx
    out.update({
        "status": "EVALUATED",
        "win_rate": int(r["wins"][0]) / executed,
        "expectancy_usd": float(r["pnl_sum"][0]) / executed,
        "planned_risk_pct": {"median": float(np.median(planned)), "max": float(planned.max())},
        "realized_loss_pct": ({"median": float(np.median(loss)), "max": float(loss.max())}
                              if loss.size else None),
    })
    return out, executed_idx


def monte_carlo(arr, spec, rate, policy, idx, initial_equity=INITIAL_EQUITY):
    res = {}
    for stress in stress_set():
        r = simulate(arr, idx, spec, rate, policy, stress, initial_equity)
        res[stress.name] = {
            "paths": int(idx.shape[0]),
            "censored_paths": int(r["censored"].sum()),
            "p_hit_50pct_loss": probability(r["hit50"], r["censored"]),
            "p_ruin": probability(r["ruin"], r["censored"]),
            "p_end_above_initial": probability(r["terminal"] > initial_equity, r["censored"]),
            "terminal_equity": pct(r["terminal"]),
            "max_drawdown_mtm": pct(r["max_dd"]),
            "longest_losing_streak": pct(r["max_streak"]),
            "skip_rate_min_lot": float(r["skips"]["MIN_LOT"].mean() / idx.shape[1]),
        }
    return res


def evaluate(units, spec, *, paths=PATHS, synthetic=False, units_qualified=False,
             initial_equity=INITIAL_EQUITY):
    if not synthetic and not (spec.qualified and units_qualified):
        raise PermissionError(
            "Spec broker dan aliran unit belum qualified. Phase 04 belum diotorisasi; "
            "gunakan --synthetic untuk uji mekanika.")
    validate_stream(units)
    arr = to_arrays(units)
    stops = np.abs(arr["entry_mid"] - arr["stop"])
    report = {
        "label": SYNTHETIC_LABEL if synthetic else "QUALIFIED INPUT",
        "spec": spec.to_dict(), "initial_equity": initial_equity, "seed": SEED, "block": BLOCK, "paths": paths,
        "stop_distance_usd_per_oz": {"min": float(stops.min()), **pct(stops), "max": float(stops.max())},
        "arms": [],
    }
    for rate in BASE_RATES:
        for policy in POLICIES:
            chrono, executed_idx = chronological(arr, spec, rate, policy, stress_set()[0], initial_equity)
            arm = {"base_rate": rate, "policy": policy, "chronological": chrono}
            if chrono["status"] == "EVALUATED":
                # Blok diambil dari trade OOS yang dieksekusi arm ini; jalur dipangkas ke
                # jumlah trade tertutupnya. Indeks yang sama dipakai semua skenario stress
                # (common random draws). Sizing, pembulatan, skip, biaya, stop-out diulang.
                local = block_indices(arr["segment"][executed_idx], paths, BLOCK, SEED)
                arm["bootstrap"] = monte_carlo(arr, spec, rate, policy, executed_idx[local], initial_equity)
                arm["bootstrap_note"] = ("risiko urutan bersyarat: peluang yang tidak dieksekusi "
                                         "di urutan asli tidak bisa direkonstruksi bootstrap ini")
            report["arms"].append(arm)
    return report


def to_markdown(rep):
    L = [f"# Simulasi akun USD {rep['initial_equity']:g} (RQ-01)\n", f"**{rep['label']}**\n",
         f"Seed PCG64 {rep['seed']}, blok {rep['block']}, {rep['paths']} jalur. "
         f"Spec: {rep['spec']['source'] or '-'} (qualified={rep['spec']['qualified']}).\n",
         "| Risiko | Kebijakan | Status | Eksekusi | Skip MIN_LOT | Win rate | Ekuitas akhir | MaxDD MTM | "
         f"P(≤ 50%) | P(ruin) | P(> ${rep['initial_equity']:g}) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for a in rep["arms"]:
        c = a["chronological"]
        b = a.get("bootstrap", {}).get("base")
        f = lambda x: f"{x['p']:.3f} [{x['bound_low']:.3f}–{x['bound_high']:.3f}]"
        L.append(f"| {a['base_rate']*100:g}% | {a['policy']} | {c['status']} | {c['executed']}/{c['opportunities']} | "
                 f"{c['skips']['MIN_LOT']} | {(f"{c['win_rate']:.3f}" if 'win_rate' in c else '—')} | {c['terminal_equity']:.2f} | "
                 f"{c['max_drawdown_mtm']*100:.1f}% | " + (f"{f(b['p_hit_50pct_loss'])} | {f(b['p_ruin'])} | "
                 f"{f(b['p_end_above_initial'])} |" if b else "— | — | — |"))
    L.append("\nKolom probabilitas: estimasi bootstrap [batas bawah–atas dengan jalur censored]. "
             "Arm NOT EVALUABLE tidak diberi metrik inferensial.")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--units")
    ap.add_argument("--units-qualified", action="store_true",
                    help="hanya dengan manifest kualifikasi data independen")
    ap.add_argument("--spec")
    ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--paths", type=int, default=PATHS)
    ap.add_argument("--initial-equity", type=float, default=INITIAL_EQUITY,
                    help="modal awal USD (amandemen 01: tangga modal)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    spec = BrokerSpec.load(a.spec) if a.spec else ILLUSTRATIVE_SPEC
    if a.units:
        units = load_csv(a.units)
    elif a.synthetic:
        from .synthetic import make_units
        units = make_units()
    else:
        ap.error("--units wajib kecuali --synthetic")
    rep = evaluate(units, spec, paths=a.paths, synthetic=a.synthetic, units_qualified=a.units_qualified,
                   initial_equity=a.initial_equity)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "smallcap.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1, default=float)
    with open(os.path.join(a.out, "smallcap.md"), "w", encoding="utf-8") as f:
        f.write(to_markdown(rep))
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
