"""IQA probe: enumerate every glob candidate victim at every durable cut (R2 suite helpers, R3 code).

Run from an R3 (3eb7bd9) checkout with scripts/winprep_r2_iqa from 8a35baf overlaid and this file copied
into scripts/winprep_r2_iqa/:  PROBE_OUT=out.jsonl python -m pytest -q scripts/winprep_r2_iqa/cut_victims_probe.py
"""
import json, os
import pytest
from scripts.winprep_r2_iqa import test_independent_r2 as t

OUT = os.environ["PROBE_OUT"]

def test_enumerate(tmp_path, monkeypatch):
    events = t.total_events(tmp_path, monkeypatch)
    rows = []
    for fail_at in range(1, events + 1):
        root, plan, provider, _ = t.interrupted(tmp_path, monkeypatch, f"enum-{fail_at}", fail_at)
        committed = t.committed_windows(root)
        if not committed:
            continue
        first = committed[0][0]
        names = sorted(p.name for p in (root / "raw").glob(first + ".*.csv"))
        default = next((root / "raw").glob(first + ".*.csv")).name
        for i, name in enumerate(names):
            r, plan2, _, _ = t.interrupted(tmp_path, monkeypatch, f"v-{fail_at}-{i}", fail_at)
            (r / "raw" / name).unlink()
            before = t.state(r)
            calls = []
            def provider_spy(*a, **k):
                calls.append(1)
                raise RuntimeError("PROVIDER_CALLED")
            outcome = "ok"
            try:
                t.mt.acquire(r, plan2, {}, 60, 2, True, {}, runner=provider_spy)
            except ValueError as e:
                outcome = "refused:" + str(e)[:80]
            except RuntimeError as e:
                outcome = "provider_called"
            rows.append({"cut": fail_at, "victim": name, "is_default_glob": name == default,
                         "n_candidates": len(names), "outcome": outcome,
                         "state_unchanged": t.state(r) == before, "provider_calls": len(calls)})
    with open(OUT, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
