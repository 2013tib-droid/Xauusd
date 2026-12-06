"""Focused replay of the single callback-reaching cut: label the event, recover with a live mock, verify surfaces.

    python -I cut44_focus.py <checkout-with-winprep_r2_iqa> <cut> <workdir>   # R3: 44, R2: 38
"""
import json
import sys
import tempfile
from pathlib import Path
checkout, cut = Path(sys.argv[1]).resolve(), int(sys.argv[2])
sys.path.insert(0, str(checkout))
import pytest
from scripts.winprep_r2_iqa import test_independent_r2 as t
mt = t.mt
inv = t.inv


work = Path(tempfile.mkdtemp(dir=sys.argv[3]))
# The audit's durable_counter raises KeyboardInterrupt(label); the label names the interrupted event.
with pytest.MonkeyPatch.context() as patch:
    t.durable_counter(patch, cut)
    root = work / "s"; root.mkdir(); plan = t.plan_for(2)
    try:
        mt.acquire(root, plan, {}, 60, 2, False, {}, runner=t.Provider())
        print("no interrupt")
    except KeyboardInterrupt as e:
        print("cut", cut, "interrupted at event:", e)
first = t.committed_windows(root)[0][0]
with mt.commitment(root, plan) as db:
    intent = db.execute("SELECT window, digest FROM pending").fetchone()
pend = mt.read_json(mt.checkpoint(root, intent[0]).with_suffix(".pending"))
stage = mt.raw_path(root, intent[0]).with_suffix(".csv.part")
link = root / "raw" / pend["file"]
print("intent window:", intent[0], "== first committed window:", intent[0] == first)
print("pending attempt n =", len(pend["attempts"]), "status", pend["status"])
print("published link exists:", link.exists(), "staging exists:", stage.exists(),
      "same inode:", link.stat().st_ino == stage.stat().st_ino, "staging sha == registered entry sha:", mt.sha256(stage) == pend["sha256"])
committed_file = mt.read_json(mt.checkpoint(root, first))["file"]
print("committed receipt file != pending file:", committed_file != pend["file"])
link.unlink()
provider = t.Provider()
report = mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
print("resume with live mock: calls", provider.calls, "statuses", report.get("statuses"))
print("restored link present:", link.exists(), "sha ok:", link.exists() and mt.sha256(link) == pend["sha256"])
mt.verify_chain(root, plan); inv.inventory(root, "mt5")
with mt.commitment(root, plan) as db:
    files = [json.loads(r[0]).get("file") for r in db.execute("SELECT receipt FROM history ORDER BY generation")]
print("pending attempt committed into ledger:", pend["file"] in files)
print("verify_chain + inventory accepted after recovery")
