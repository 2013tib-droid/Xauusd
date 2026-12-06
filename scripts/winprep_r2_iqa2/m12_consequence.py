"""M12 consequence probe (IQA2-01): what the local gap check alone prevents.

Usage, from the root of a candidate checkout that contains scripts/winprep_r2_iqa2/:
    python scripts/winprep_r2_iqa2/m12_consequence.py
Copies the checkout to a temporary directory twice: once unmodified and once with the
M12 mutant applied (the verify_chain earlier-gap raise removed, exact pattern below).
Both copies then run the same scenario: a Pilot interrupted after window 1, then a forged
unregistered TIMEOUT pending for the never-attempted window 4, then two resumes with a
recording provider. Synthetic data only; no provider, broker or network.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

GAP = ("            if gap:\n                raise ValueError(\"Snapshot chain is missing an earlier checkpoint\")\n",
       "            pass\n")
SCENARIO = r'''
import sys, tempfile
from pathlib import Path
from datetime import timedelta
sys.path.insert(0, "scripts/winprep_r2_iqa2")
import test_iqa2_mt5 as t
mt = t.mt
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d); root = tmp / "pilot"; root.mkdir()
    plan = t.pilot_plan(root, tmp)
    t.run(root, plan, t.StopAfter(2), False)
    last = t.keys(plan)[-1]
    lower = t.START + timedelta(minutes=t.CHUNK * (t.WINDOWS - 1))
    forged = {"kind": "m1", "start": lower.isoformat(), "end": (lower + timedelta(minutes=t.CHUNK)).isoformat(),
              "missing_ratio": None, "plan_sha256": mt.plan_digest(plan), "status": "TIMEOUT",
              "attempts": [{"read_status": "TIMEOUT", "status": "TIMEOUT", "history_sync": "UNKNOWN"}]}
    t.write_pending(root, last, forged)
    print("ledger generations before resume:", len(t.ledger_rows(root)[1]))
    for i in range(2):
        rec = t.Recorder()
        try:
            s = t.run(root, plan, rec, True); print("resume", i, "outcome", s["outcome"], "provider calls", len(rec.calls))
        except Exception as e:
            print("resume", i, "refused:", e, "| provider calls", len(rec.calls))
        print("  ledger generations:", len(t.ledger_rows(root)[1]), "last window:", t.ledger_rows(root)[1][-1][1])
    try:
        mt.verify_chain(root, plan); print("verify_chain: accepted")
    except Exception as e:
        print("verify_chain: refused:", e)
'''


def main():
    source = Path.cwd()
    for label, mutate in (("candidate (unmodified)", False), ("M12 mutant (earlier-gap raise removed)", True)):
        with tempfile.TemporaryDirectory() as scratch:
            copy = Path(scratch) / "c"
            shutil.copytree(source, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            if mutate:
                target = copy / "scripts" / "mt5_history_export.py"
                text = target.read_text(encoding="utf-8")
                assert text.count(GAP[0]) == 1, "pattern not found exactly once"
                target.write_text(text.replace(*GAP), encoding="utf-8")
            print("==", label, flush=True)
            subprocess.run([sys.executable, "-c", SCENARIO], cwd=copy, check=True,
                           env={**__import__("os").environ, "PYTHONPATH": str(copy)})


if __name__ == "__main__":
    main()
