"""Mutan simulator terhadap probe peninjau B16.

Memakai daftar mutan, `build` dan `failures` dari scripts/smallcap_qa/mutation_probe.py APA ADANYA
(berkas itu tidak diubah), lalu menjalankan probe di folder ini sebagai suite target. Ditambah
mutan R01..R09 milik peninjau untuk perilaku yang tidak dicakup M/N.

    python3 scripts/b16_review/run_mutants.py [--candidate <checkout>] [--only M12,N04]

Mutan "dibunuh" kalau ada probe yang gagal baru dibanding baseline. Probe temuan baru (test_NEW_*)
yang gagal di baseline tidak dihitung sebagai pembunuh.
"""
import argparse
import importlib.util
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent

R_MUTANTS = [
    ("R01 cek reviewer_independent dibuang", "qualification.py",
     "if manifest.get(\"reviewer_independent\") is not True:", "if False:"),
    ("R02 cek effective_date spec dibuang", "spec.py",
     "            date.fromisoformat(self.effective_date)\n", "            pass\n"),
    ("R03 long memakai margin di mark (kurang konservatif)", "simulate.py",
     "margin_mark = lots * cs * np.maximum(arr[\"entry_mid\"][u], adv_px) / lev",
     "margin_mark = lots * cs * np.where(side == 1, adv_px, np.maximum(arr[\"entry_mid\"][u], adv_px)) / lev"),
    ("R04 batas DD 10% eksklusif", "simulate.py", "np.where(dd < 0.10, 1.0,", "np.where(dd <= 0.10, 1.0,"),
    ("R05 censoring karena stress spread dibuang", "simulate.py",
     "unresolved = (side * (trigger - stop) <= 0) & ~arr[\"is_stop\"][u]", "unresolved = np.zeros(P, bool)"),
    ("R06 hit 50% di mark terburuk dibuang", "simulate.py",
     "        hit50 |= go & (worst <= initial_equity * 0.5)\n", ""),
    ("R07 stress kronologis memakai base", "run.py",
     "chronological(arr, spec, rate, policy, st, initial_equity)[0]",
     "chronological(arr, spec, rate, policy, stresses[0], initial_equity)[0]"),
    ("R08 label tertukar", "run.py", "\"label\": SYNTHETIC_LABEL if synthetic else \"QUALIFIED INPUT\"",
     "\"label\": \"QUALIFIED INPUT\" if synthetic else SYNTHETIC_LABEL"),
    ("R09 digest unit mengabaikan exit_mid", "units.py", "for v in (getattr(u, k) for k in FIELDS)",
     "for v in (getattr(u, k) for k in FIELDS if k != \"exit_mid\")"),
]


def load_mutation_probe(candidate):
    path = candidate / "scripts" / "smallcap_qa" / "mutation_probe.py"
    spec = importlib.util.spec_from_file_location("mutation_probe", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.REPO = candidate  # salin xauusd/ dari checkout yang ditinjau
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=str(HERE.parents[1]))
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    mp = load_mutation_probe(Path(a.candidate).resolve())
    mutants = mp.MUTANTS + R_MUTANTS
    if a.only:
        keep = {x.strip() for x in a.only.split(",")}
        mutants = [m for m in mutants if m[0].split()[0] in keep]
    with tempfile.TemporaryDirectory() as t:
        root = mp.build(Path(t) / "base")
        base = mp.norm(mp.failures(root, HERE))
    print(f"baseline: probe B16 gagal {len(base)} (temuan baru): {sorted(base)}")
    print("| Mutan | Probe B16 |\n|---|---|")
    killed = 0
    for m in mutants:
        with tempfile.TemporaryDirectory() as t:
            root = mp.build(Path(t) / "m", m)
            f = mp.norm(mp.failures(root, HERE)) - base
        killed += bool(f)
        print(f"| {m[0]} | {'DIBUNUH (%d)' % len(f) if f else 'lolos'} |", flush=True)
    print(f"\nDibunuh probe B16: {killed}/{len(mutants)}")
    sys.exit(0)


if __name__ == "__main__":
    main()
