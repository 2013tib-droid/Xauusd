"""Summarize DC-IQA-01 paired trials: python summarize.py <dc-dir> > summary.json"""
import json, sys
from pathlib import Path


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 3)


root = Path(sys.argv[1])
out = {}
for cond in ("L", "I"):
    d = root / cond
    if not (d / "trials.jsonl").exists():
        continue
    trials = [json.loads(x) for x in (d / "trials.jsonl").read_text().splitlines() if x.strip()]
    lat = [json.loads(x) for x in (d / "latencies.jsonl").read_text().splitlines() if x.strip()] \
        if (d / "latencies.jsonl").exists() else []
    for arm in ("B", "C"):
        t = [x for x in trials if x["arm"] == arm]
        ms = [v for x in lat if x.get("arm") == arm for v in x["latencies_ms"]]
        out[f"{cond}-{arm}"] = dict(
            trials=len(t), failed_sessions=sum(x["session_failed"] for x in t),
            nonzero_rc=sum(x["rc"] != 0 for x in t), misses=sum(x["misses"] for x in t),
            miss_elapsed_ms=[m for x in t for m in x["miss_elapsed_ms"]],
            recovery_calls=sum(x["recovery_ok"] for x in t) + sum(x["misses"] for x in t),
            ok_calls_timed=len(ms), p50_ms=pct(ms, .5), p99_ms=pct(ms, .99),
            max_ms=round(max(ms), 3) if ms else None,
            worst_margin_ms=round(150 - max(ms), 3) if ms else None)
print(json.dumps(out, indent=2))
