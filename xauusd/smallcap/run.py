"""Evaluasi 12 akun RQ-01 + bootstrap + stress, dengan gerbang kualifikasi.

    python3 -m xauusd.smallcap.run --synthetic --paths 2000 --out reports/smallcap_synthetic
    python3 -m xauusd.smallcap.run --units units.csv --spec spec.json --manifest manifest.json --out <dir>

Mode sintetis memakai generator bawaan dan menolak --units. Jalur non-sintetis
memerlukan gerbang Phase 04 terbuka dan verifikasi independen. Manifest mengikat
hash unit dan spec, tetapi tidak membuktikan otorisasi. CLI menolak input
non-sintetis sebelum membaca berkas selama verifikasi itu belum tersedia.
"""

import argparse
import json
import os

import numpy as np

from xauusd.research.phase03c.protocol import Blocked, qualification_gate

from . import BASE_RATES, BLOCK, INITIAL_EQUITY, MIN_CLOSED_TRADES, PATHS, POLICIES, SEED
from .bootstrap import block_indices, pct, probability
from .qualification import load_manifest, verify_manifest
from .simulate import SKIP_REASONS, check_initial_equity, simulate
from .spec import BrokerSpec, stress_set
from .synthetic import verify_synthetic
from .units import UPSTREAM_SKIPS, load_csv, to_arrays, validate_stream

SYNTHETIC_LABEL = "SYNTHETIC — mekanika saja, BUKAN bukti edge/profitabilitas"

# Spesifikasi ilustratif = asumsi tabel preregistrasi (100 oz/lot, 0,01 lot, biaya
# pulang-pergi 0,30 USD/oz). BELUM diverifikasi terhadap akun XM owner.
ILLUSTRATIVE_SPEC = BrokerSpec(
    contract_size=100, min_lot=0.01, lot_step=0.01, max_lot=50, leverage=500,
    stop_out_level=20, commission_per_lot_side=0.0, slippage=0.05,
    source="ILLUSTRATIVE — belum diverifikasi broker", qualified=False,
)


def _account_skips(r):
    return {k: int(v[0]) for k, v in r["skips"].items()}


def chronological(arr, spec, rate, policy, stress, initial_equity=INITIAL_EQUITY):
    """Satu akun baru di urutan asli `arr` (satu sampel evaluasi: satu fold, atau seluruh aliran
    untuk simulasi kontinuitas). Unit skip hulu masuk penyebut tetapi tidak pernah dieksekusi."""
    n = len(arr["side"])
    exe = np.flatnonzero(~arr["upstream_skip"])
    r = simulate(arr, exe[None, :], spec, rate, policy, stress, initial_equity)
    executed = int(r["executed"][0])
    executed_idx = exe[r["lots"][0] > 0]
    planned = r["planned_pct"][0][~np.isnan(r["planned_pct"][0])]
    loss = r["loss_pct"][0][~np.isnan(r["loss_pct"][0])]
    lots = r["lots"][0][r["lots"][0] > 0]
    upstream = {k: int(np.sum(arr["skip_reason"] == k)) for k in UPSTREAM_SKIPS}
    skips = _account_skips(r)
    out = {
        "opportunities": n, "executed": executed,
        "skips": skips,
        "upstream_skips": upstream,
        # Penyebut = semua peluang sinyal sah, termasuk yang di-skip di hulu (preregistrasi).
        "skip_rates": {k: v / n for k, v in {**upstream, **skips}.items()},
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
    gains, losses = float(r["gross_profit"][0]), float(r["gross_loss"][0])
    out.update({
        "status": "EVALUATED",
        "profit_factor": gains / losses if losses else None,
        "profit_factor_status": "DEFINED" if losses else ("UNBOUNDED" if gains else "UNDEFINED"),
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
        closed = r["executed"]
        under = int(np.sum(closed < MIN_CLOSED_TRADES))
        res[stress.name] = {
            "paths": int(idx.shape[0]),
            # Jalur dipangkas ke jumlah draw, lalu sizing/skip diulang, sehingga trade
            # tertutup per jalur bisa < floor. Distribusinya dilaporkan, bukan disembunyikan.
            "closed_trades_per_path": {"min": int(closed.min()), **pct(closed), "max": int(closed.max())},
            "floor_closed_trades": MIN_CLOSED_TRADES,
            "paths_under_floor": under,
            "share_paths_under_floor": under / int(idx.shape[0]),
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


SAMPLE_KEYS = ("chronological", "chronological_stress", "bootstrap", "bootstrap_note")
SCORING_NOTE = ("Angka penilaian = arms[*].fold_scoring: akun baru (modal awal, HWM, status ruin, streak) di awal "
                "tiap fold, floor 30 trade per fold, bootstrap per fold. Agregasi probabilitas lintas fold BELUM "
                "ditetapkan preregistrasi dan tidak dihitung (keputusan owner).")
CONTINUITY_NOTE = ("arms[*].chronological, chronological_stress dan bootstrap adalah simulasi KONTINUITAS: ekuitas "
                   "dibawa melintasi fold, tanpa trade di celah embargo antar-jendela. Laporan terpisah; TIDAK "
                   "dipakai untuk seleksi, DSR/PBO, atau konfirmasi holdout.")


def _slice(arr, mask):
    return {k: v[mask] for k, v in arr.items()}


def _sample(arr, spec, rate, policy, stresses, paths, initial_equity):
    """Satu sampel evaluasi dengan satu akun baru: kronologis, stress kronologis, bootstrap."""
    chrono, executed_idx = chronological(arr, spec, rate, policy, stresses[0], initial_equity)
    arm = {"chronological": chrono,
           # Preregistrasi: aliran kronologis ikut di-stress. Angka ini deskriptif, jadi
           # juga diberikan untuk sampel NOT EVALUABLE (status per stress dilaporkan).
           "chronological_stress": {st.name: chronological(arr, spec, rate, policy, st, initial_equity)[0]
                                            for st in stresses[1:]}}
    if chrono["status"] == "EVALUATED":
        # Blok diambil dari trade OOS yang dieksekusi akun ini; jalur dipangkas ke jumlah trade
        # tertutupnya. Indeks yang sama dipakai semua skenario stress (common random draws).
        # Sizing, pembulatan, skip, biaya, stop-out diulang.
        local = block_indices(arr["segment"][executed_idx], paths, BLOCK, SEED)
        arm["bootstrap"] = monte_carlo(arr, spec, rate, policy, executed_idx[local], initial_equity)
        arm["bootstrap_note"] = ("risiko urutan bersyarat: peluang yang tidak dieksekusi "
                                 "di urutan asli tidak bisa direkonstruksi bootstrap ini")
    return arm


def _fold_summary(per_fold):
    """Ringkasan DESKRIPTIF lintas fold (jumlah, bukan inferensi)."""
    c = [f["chronological"] for f in per_fold]
    return {
        "folds": len(c),
        "folds_evaluated": sum(x["status"] == "EVALUATED" for x in c),
        "folds_not_evaluable": sum(x["status"] != "EVALUATED" for x in c),
        "opportunities": sum(x["opportunities"] for x in c),
        "executed": sum(x["executed"] for x in c),
        "skips": {k: sum(x["skips"][k] for x in c) for k in c[0]["skips"]},
        "upstream_skips": {k: sum(x["upstream_skips"][k] for x in c) for k in UPSTREAM_SKIPS},
        "folds_stop_out": sum(x["stop_out"] for x in c),
        "folds_hit_50pct_loss": sum(x["hit_50pct_loss"] for x in c),
        "cross_fold_probability": "TIDAK DIHITUNG — aturan agregasi belum ditetapkan (keputusan owner)",
    }


def _require_historical_qualification():
    try:
        qualification_gate("historical")
    except Blocked as exc:
        raise PermissionError(f"Phase 04 BLOCKED: {exc}") from exc
    raise PermissionError("Phase 04 BLOCKED: verifikasi independen untuk manifest dan otorisasi belum tersedia")


def evaluate(units, spec, *, paths=PATHS, synthetic=False, units_qualified=False, manifest=None,
             initial_equity=INITIAL_EQUITY):
    check_initial_equity(initial_equity)
    if synthetic:
        # Label SYNTHETIC hanya untuk aliran yang terbukti berasal dari generator bawaan.
        provenance = {"synthetic": verify_synthetic(units)}
    else:
        problems = spec.qualification_problems()
        if not units_qualified:
            problems.append("aliran unit tidak dinyatakan qualified")
        if problems:
            raise PermissionError(
                "Input belum qualified (" + "; ".join(problems) + "). Phase 04 belum diotorisasi; "
                "gunakan --synthetic untuk uji mekanika.")
        provenance = {"qualification": verify_manifest(manifest, units, spec)}
        _require_historical_qualification()
        if spec.financing_per_lot_night > 0 and any(
            not u.skip_reason and u.carry_nights is None for u in units
        ):
            raise PermissionError("carry_nights wajib ditetapkan sebelum entry bila financing berbiaya")
    validate_stream(units)
    arr = to_arrays(units)
    stops = np.abs(arr["entry_mid"] - arr["stop"])
    stops = stops[np.isfinite(stops)]  # unit skip hulu tanpa harga sinyal tidak punya jarak stop
    report = {
        "label": SYNTHETIC_LABEL if synthetic else "QUALIFIED INPUT",
        **provenance,
        "spec": spec.to_dict(), "initial_equity": initial_equity, "seed": SEED, "block": BLOCK, "paths": paths,
        "stop_distance_usd_per_oz": ({"n": int(stops.size), "min": float(stops.min()), **pct(stops),
                                      "max": float(stops.max())} if stops.size else {"n": 0}),
        "bootstrap_trim": ("tafsiran v1.1: jalur dipangkas ke jumlah trade tertutup kronologis (= jumlah draw); "
                           "sizing/skip diulang sehingga jalur bisa < floor. Probabilitas dihitung atas semua "
                           "jalur; jumlah dan pangsa jalur < floor dilaporkan per stress. Diputuskan owner "
                           "9 Desember 2026: v1.1 dipertahankan."),
        "scoring": SCORING_NOTE,
        "continuity": CONTINUITY_NOTE,
        "upstream_skip_order": ("satu alasan per peluang = alasan pertama yang dikeluarkan protokol Phase 04 "
                                "(urutan RiskGate/eksekusi 03C); di akun: skip hulu -> RUINED -> MIN_LOT -> MARGIN"),
        "censored_units": ("unit censored=True tetap dieksekusi dengan harga yang diberikan dan jalurnya ditandai "
                           "censored (batas probabilitas menghitungnya kena dan tidak); tidak diubah jadi skip"),
        "risk_model": (
            "Risiko stop mencakup biaya carry positif sesuai allowance. Fixture sintetis tanpa allowance "
            "memakai nights yang ditentukan skenario. Kredit swap tidak menambah anggaran. "
            "Rollover di luar allowance ditandai censored. Gap, biaya tak diketahui, dan eksekusi "
            "di luar model dapat menghasilkan kerugian di atas anggaran."
        ),
        "arms": [],
    }
    stresses = stress_set()
    folds = [int(f) for f in np.unique(arr["fold"])]
    report["folds"] = folds
    for rate in BASE_RATES:
        for policy in POLICIES:
            # Kunci tingkat atas arm = simulasi KONTINUITAS (ekuitas dibawa lintas fold). Angka
            # penilaian ada di fold_scoring: akun baru per fold (MED-A).
            arm = {"base_rate": rate, "policy": policy, "simulation": "continuity",
                   **_sample(arr, spec, rate, policy, stresses, paths, initial_equity)}
            if len(folds) == 1:
                # Satu fold: akun baru di awal fold = akun kontinuitas; hasilnya identik.
                per_fold = [{"fold": folds[0], **{k: arm[k] for k in SAMPLE_KEYS if k in arm}}]
            else:
                per_fold = [{"fold": f, **_sample(_slice(arr, arr["fold"] == f), spec, rate, policy, stresses,
                                                   paths, initial_equity)} for f in folds]
            arm["fold_scoring"] = per_fold
            arm["fold_summary"] = _fold_summary(per_fold)
            report["arms"].append(arm)
    return report


def _prob(x):
    return f"{x['p']:.3f} [{x['bound_low']:.3f}–{x['bound_high']:.3f}]"


def _upstream_cell(c):
    return " / ".join(str(c["upstream_skips"][k]) for k in UPSTREAM_SKIPS)


def to_markdown(rep):
    L = [f"# Simulasi akun USD {rep['initial_equity']:g} (RQ-01)\n", f"**{rep['label']}**\n",
         f"Seed PCG64 {rep['seed']}, blok {rep['block']}, {rep['paths']} jalur. "
         f"Spec: {rep['spec']['source'] or '-'} (qualified={rep['spec']['qualified']}).\n"]
    if "synthetic" in rep:
        sp = rep["synthetic"]
        L.append(f"Asal: `{sp['generator']}` {sp['params']}, sha256 unit `{sp['units_sha256'][:16]}…`.\n")
    if "qualification" in rep:
        q = rep["qualification"]
        L.append(f"Manifest: peninjau {q['reviewer']} ({q['reviewed_at']}), otorisasi {q['phase04_authorization']}, "
                 f"unit `{q['units_sha256'][:16]}…`, spec `{q['spec_sha256'][:16]}…`.\n")
    up = "/".join(UPSTREAM_SKIPS)

    # --- skor per fold (angka penilaian) ---
    L += [f"## Skor per fold (akun baru per fold — angka penilaian)\n",
          f"Fold: {rep['folds']}. {rep['scoring']}\n",
          f"| Fold | Risiko | Kebijakan | Status | Eksekusi | Skip hulu {up} | Skip MIN_LOT | Win rate | "
          f"Ekuitas akhir | MaxDD MTM | Jalur < {MIN_CLOSED_TRADES} trade | P(≤ 50%) | P(ruin) | "
          f"P(> ${rep['initial_equity']:g}) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for a in rep["arms"]:
        for f in a["fold_scoring"]:
            c = f["chronological"]
            b = f.get("bootstrap", {}).get("base")
            L.append(f"| {f['fold']} | {a['base_rate']*100:g}% | {a['policy']} | {c['status']} | "
                     f"{c['executed']}/{c['opportunities']} | {_upstream_cell(c)} | {c['skips']['MIN_LOT']} | "
                     f"{(f"{c['win_rate']:.3f}" if 'win_rate' in c else '—')} | {c['terminal_equity']:.2f}"
                     f"{' (cens)' if c['censored'] else ''} | {c['max_drawdown_mtm']*100:.1f}% | "
                     + (f"{b['share_paths_under_floor']*100:.1f}% | {_prob(b['p_hit_50pct_loss'])} | "
                        f"{_prob(b['p_ruin'])} | {_prob(b['p_end_above_initial'])} |" if b else "— | — | — | — |"))
    L.append("\nKolom probabilitas: estimasi bootstrap [batas bawah–atas dengan jalur censored]. "
             "Fold NOT EVALUABLE tidak diberi metrik inferensial. Probabilitas lintas fold tidak dihitung.\n")

    # --- simulasi kontinuitas ---
    L += ["## Simulasi kontinuitas (`continuity`)\n",
          f"{rep['continuity']}\n",
          f"| Risiko | Kebijakan | Status | Eksekusi | Skip hulu {up} | Skip MIN_LOT | Win rate | Ekuitas akhir | "
          f"MaxDD MTM | Jalur < {MIN_CLOSED_TRADES} trade | P(≤ 50%) | P(ruin) | P(> ${rep['initial_equity']:g}) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for a in rep["arms"]:
        c = a["chronological"]
        b = a.get("bootstrap", {}).get("base")
        L.append(f"| {a['base_rate']*100:g}% | {a['policy']} | {c['status']} | {c['executed']}/{c['opportunities']} | "
                 f"{_upstream_cell(c)} | {c['skips']['MIN_LOT']} | "
                 f"{(f"{c['win_rate']:.3f}" if 'win_rate' in c else '—')} | {c['terminal_equity']:.2f}"
                 f"{' (cens)' if c['censored'] else ''} | {c['max_drawdown_mtm']*100:.1f}% | "
                 + (f"{b['share_paths_under_floor']*100:.1f}% | {_prob(b['p_hit_50pct_loss'])} | "
                    f"{_prob(b['p_ruin'])} | {_prob(b['p_end_above_initial'])} |" if b else "— | — | — | — |"))
    L.append("\nKolom jalur < floor: pangsa jalur bootstrap base dengan trade tertutup di bawah floor; probabilitas "
             "dihitung atas semua jalur (lihat `bootstrap_trim`).\n")
    names = list(rep["arms"][0]["chronological_stress"]) if rep["arms"] else []
    L += ["## Stress kronologis (deskriptif, `continuity`)\n",
          "Eksekusi / skip MIN_LOT / skip MARGIN / ekuitas akhir / stop-out per skenario, pada urutan asli. "
          "`cens` = lintasan tidak terselesaikan (ekuitas akhir tidak pasti).\n",
          "| Risiko | Kebijakan | " + " | ".join(names) + " |", "|---|---|" + "---|" * len(names)]
    for a in rep["arms"]:
        cells = []
        for n in names:
            c = a["chronological_stress"][n]
            cells.append(f"{c['executed']} / {c['skips']['MIN_LOT']} / {c['skips']['MARGIN']} / "
                         f"{c['terminal_equity']:.2f}{' / SO' if c['stop_out'] else ''}"
                         f"{' / cens' if c['censored'] else ''}")
        L.append(f"| {a['base_rate']*100:g}% | {a['policy']} | " + " | ".join(cells) + " |")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--units", help="CSV unit; hanya untuk jalur qualified, ditolak bersama --synthetic")
    ap.add_argument("--manifest", help="manifest kualifikasi JSON (wajib tanpa --synthetic)")
    ap.add_argument("--spec")
    ap.add_argument("--synthetic", action="store_true", help="generator sintetis bawaan saja")
    ap.add_argument("--paths", type=int, default=PATHS)
    ap.add_argument("--initial-equity", type=float, default=INITIAL_EQUITY,
                    help="modal awal USD (amandemen 01: tangga modal)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.synthetic:
        if a.units or a.manifest:
            ap.error("--synthetic tidak menerima --units/--manifest: label SYNTHETIC hanya untuk "
                     "aliran dari generator bawaan, bukan file data")
        from .synthetic import make_units
        units, manifest = make_units(), None
    else:
        if not a.units or not a.manifest or not a.spec:
            ap.error("tanpa --synthetic, --units, --spec dan --manifest wajib")
        _require_historical_qualification()
        units, manifest = load_csv(a.units), load_manifest(a.manifest)
    spec = BrokerSpec.load(a.spec) if a.spec else ILLUSTRATIVE_SPEC
    rep = evaluate(units, spec, paths=a.paths, synthetic=a.synthetic, units_qualified=manifest is not None,
                   manifest=manifest, initial_equity=a.initial_equity)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "smallcap.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1, default=float)
    with open(os.path.join(a.out, "smallcap.md"), "w", encoding="utf-8") as f:
        f.write(to_markdown(rep))
    print(to_markdown(rep))


if __name__ == "__main__":
    main()
