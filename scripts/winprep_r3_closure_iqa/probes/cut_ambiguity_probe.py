"""Independent probe: the durable-boundary loss path with every candidate victim, not glob()'s first.

Run against a candidate checkout that has scripts/winprep_r2_iqa (unchanged audit sources) overlaid:
    python -I cut_ambiguity_probe.py <checkout> <outdir>

For each durable cut of the reference capture (plan_for(2), Provider()), and for every CSV matching the
first committed window, it rebuilds the identical interrupted state in a fresh destination (the ledger
scope binds the destination path, so a copied folder would be refused for that reason alone), deletes
exactly that CSV and resumes with a provider that records, then refuses, any history request. Each victim is labelled:
  COMMITTED  - the snapshot named by the latest committed ledger receipt for that window
  PENDING    - the snapshot named by the registered/published pending intent (not yet committed)
  BOTH       - same file name for both (identical bytes re-published)
  OTHER      - an older committed generation's snapshot
The probe never modifies the audit sources or the implementation.
"""
import json
import shutil
import sqlite3
import sys
from pathlib import Path

checkout = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(checkout))

import pytest  # noqa: E402
from scripts import mt5_history_export as mt  # noqa: E402
from scripts.winprep_r2_iqa import test_independent_r2 as t  # noqa: E402


def ledger(root):
    database = mt.commitment_path(root)
    if not database.exists():
        return [], None
    db = sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)
    try:
        try:
            history = db.execute("SELECT generation, window, receipt FROM history ORDER BY generation").fetchall()
            pending = db.execute("SELECT window, digest FROM pending").fetchone()
        except sqlite3.OperationalError:
            return [], None
        return history, pending
    finally:
        db.close()


def label(root, window, victim):
    history, pending = ledger(root)
    receipts = [json.loads(r) for _, w, r in history if w == window]
    latest = receipts[-1].get("file") if receipts else None
    older = {r.get("file") for r in receipts[:-1]}
    pend_file = None
    if pending and pending[0] == window:
        for suffix in (".pending", ".pending.part"):
            p = mt.checkpoint(root, window).with_suffix(suffix)
            if p.is_file():
                pend_file = mt.read_json(p).get("file")
                break
    names = []
    if victim.name == latest:
        names.append("COMMITTED")
    if victim.name == pend_file:
        names.append("PENDING")
    if not names and victim.name in older:
        names.append("OTHER")
    stage = mt.raw_path(root, window).with_suffix(".csv.part")
    staged = stage.is_file() and mt.sha256(stage) == mt.sha256(victim)
    return "+".join(names) or "UNKNOWN", pending, staged


def main():
    out.mkdir(parents=True, exist_ok=True)
    work = out / "work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        events = t.total_events(work, patch)
    rows = []
    for fail_at in range(1, events + 1):
        base = work / f"base-{fail_at}"
        base.mkdir()
        with pytest.MonkeyPatch.context() as patch:
            root, plan, _, _ = t.interrupted(base, patch, "s", fail_at)
        committed = t.committed_windows(root)
        if not committed:
            continue
        first = committed[0][0]
        candidates = sorted((root / "raw").glob(first + ".*.csv"))
        glob_first = next((root / "raw").glob(first + ".*.csv")).name
        names = [c.name for c in candidates]
        for index, name in enumerate(names):
            # Rebuild the identical interrupted state in a fresh destination: the ledger scope binds the
            # destination path, so copying a folder would itself be refused. The mocked provider is
            # deterministic, so the same cut yields the same file names.
            fresh = work / f"trial-{fail_at}-{index}"
            fresh.mkdir()
            with pytest.MonkeyPatch.context() as patch:
                trial, plan, _, _ = t.interrupted(fresh, patch, "s", fail_at)
            assert sorted(p.name for p in (trial / "raw").glob(first + ".*.csv")) == names
            victim = trial / "raw" / name
            kind, pending, staged = label(trial, first, victim)
            victim.unlink()
            before = t.state(trial)
            calls = []

            def recorder(request, _timeout, _calls=calls):
                _calls.append(request["start"])
                raise RuntimeError("history request reached after evidence loss")

            outcome = "?"
            try:
                mt.acquire(trial, plan, {}, 60, 2, True, {}, runner=recorder)
                outcome = "ACCEPTED_NO_CALL"
            except ValueError as error:
                outcome = f"REFUSED: {error}"
            except RuntimeError:
                outcome = "HISTORY_CALLBACK_REACHED"
            unchanged = t.state(trial) == before
            restored = victim.exists()
            rows.append({"cut": fail_at, "window": first, "candidates": len(candidates),
                         "victim": name[:40], "glob_first": name == glob_first,
                         "kind": kind, "pending_intent": bool(pending), "victim_bytes_in_staging": staged,
                         "outcome": outcome, "calls": calls, "state_unchanged": unchanged,
                         "victim_restored": restored})
    (out / "cut_probe.json").write_text(json.dumps({"events": events, "rows": rows}, indent=1))
    multi = [r for r in rows if r["candidates"] > 1]
    print(f"events={events} loss_rows={len(rows)} multi_candidate_rows={len(multi)}")
    for r in rows:
        if r["candidates"] > 1 or not r["outcome"].startswith("REFUSED"):
            print(r["cut"], r["kind"], "glob_first" if r["glob_first"] else "-", "intent" if r["pending_intent"] else "no-intent",
                  "in_staging" if r["victim_bytes_in_staging"] else "-", r["outcome"][:80], "restored" if r["victim_restored"] else "",
                  "unchanged" if r["state_unchanged"] else "CHANGED")


main()
