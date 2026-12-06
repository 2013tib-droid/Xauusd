import hashlib, json, os, sqlite3
from scripts.winprep_r2_iqa import test_independent_r2 as t

def test_restore(tmp_path, monkeypatch):
    root, plan, _, _ = t.interrupted(tmp_path, monkeypatch, "c44", 44)
    raw = root / "raw"
    victim = next(p for p in raw.glob("*0e81ae1b*.csv"))
    original = hashlib.sha256(victim.read_bytes()).hexdigest()
    committed = hashlib.sha256(next(raw.glob("*3c3af073*.csv")).read_bytes()).hexdigest()
    victim.unlink()
    calls = []
    def spy(*a, **k):
        calls.append({"restored_exists": victim.exists(),
                      "restored_sha": hashlib.sha256(victim.read_bytes()).hexdigest() if victim.exists() else None,
                      "pending_rows": sqlite3.connect(t.mt.commitment_path(root)).execute("SELECT count(*) FROM pending").fetchone()[0],
                      "generations": sqlite3.connect(t.mt.commitment_path(root)).execute("SELECT count(*) FROM history").fetchone()[0],
                      "args": [str(x)[:60] for x in a]})
        raise RuntimeError("stop")
    try:
        t.mt.acquire(root, plan, {}, 60, 2, True, {}, runner=spy)
    except RuntimeError:
        pass
    out = {"victim_original_sha": original, "committed_snapshot_sha": committed,
           "committed_snapshot_still_present": hashlib.sha256(next(raw.glob("*3c3af073*.csv")).read_bytes()).hexdigest() == committed,
           "calls": calls}
    json.dump(out, open(os.environ["PROBE_OUT"], "w"), indent=1)
