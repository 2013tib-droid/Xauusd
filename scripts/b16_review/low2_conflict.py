"""Konflik LOW-2 (`max_lot < min_lot` harus ditolak) vs fuzz P1: mana yang benar?

Skrip ini menerapkan perbaikan LOW-2 hipotetis pada SALINAN paket di direktori sementara (xauusd/
di repo tidak disentuh), lalu menjalankan:
  - probe QA LOW-2  (scripts/smallcap_qa/test_p1_minlot_floor.py::test_spec_rejects_max_lot_below_min_lot)
  - fuzz QA P1 asli (scripts/smallcap_qa/test_p1_minlot_floor.py::test_lots_are_floor_of_budget_and_never_exceed_it)
  - fuzz pengganti  (scripts/b16_review/test_b16_reporting.py::test_p1_fuzz_valid_specs_only)
di checkout asli dan di salinan yang diperbaiki.

    python3 scripts/b16_review/low2_conflict.py [--candidate <checkout>]
"""
import argparse
from pathlib import Path
import os
import subprocess
import sys
import tempfile

from run_mutants import HERE, load_mutation_probe

FIX = ("LOW-2 fix", "spec.py", "        if not 0 <= self.stop_out_level < 100:\n",
       "        if self.max_lot < self.min_lot:\n            raise ValueError(\"max_lot < min_lot\")\n"
       "        if not 0 <= self.stop_out_level < 100:\n")

TESTS = {
    "probe QA LOW-2": "scripts/smallcap_qa/test_p1_minlot_floor.py::test_spec_rejects_max_lot_below_min_lot",
    "fuzz QA P1 asli": "scripts/smallcap_qa/test_p1_minlot_floor.py::test_lots_are_floor_of_budget_and_never_exceed_it",
    "fuzz P1 pengganti (B16)": "scripts/b16_review/test_b16_reporting.py::test_p1_fuzz_valid_specs_only",
}


def run(root, candidate, test):
    path = (HERE.parents[1] if "b16_review" in test else candidate) / test.split("::")[0]
    env = {**os.environ, "SMALLCAP_QA_ROOT": str(root), "PYTHONPATH": str(root)}
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-W", "ignore",
                        f"{path}::{test.split('::')[1]}"], cwd=root, env=env, capture_output=True, text=True)
    return "PASS" if p.returncode == 0 else "FAIL"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", default=str(HERE.parents[1]))
    candidate = Path(ap.parse_args().candidate).resolve()
    mp = load_mutation_probe(candidate)
    print("| Probe | 933cce5 apa adanya | dengan perbaikan LOW-2 |\n|---|---|---|")
    with tempfile.TemporaryDirectory() as t:
        base = mp.build(Path(t) / "base")
        fixed = mp.build(Path(t) / "fix", FIX)
        for name, test in TESTS.items():
            print(f"| {name} | {run(base, candidate, test)} | {run(fixed, candidate, test)} |")


if __name__ == "__main__":
    main()
