"""Paired same-host DC-IQA-01 trials (see PROTOCOL.md). Usage:
    python run_paired.py --python <py> --baseline <tree B> --candidate <tree C> --condition L|I --pairs 20 --out <dir>
"""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import random
import re
import subprocess
import time

HERE = Path(__file__).resolve().parent
LAT = re.compile(r"sdk_latency operation=pages recovery=True .* total_ns=(\d+)")
MISS = re.compile(r"sdk_deadline operation=pages recovery=True deadline_ns=(\d+) elapsed_ns=(\d+)")


def trial(py, tree, out, tag):
    log = out / f"{tag}.log"
    env = dict(os.environ, PYTHONPATH=str(tree), PYTHONTZPATH="", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               PYTHONDONTWRITEBYTECODE="1")
    t = time.time()
    p = subprocess.run([py, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(HERE / "trial_case.py"),
                        f"--log-file={log}", "--log-file-level=DEBUG", "--rootdir", str(HERE)],
                       cwd=tree, env=env, capture_output=True, text=True, timeout=300)
    text = log.read_text() if log.exists() else ""
    lat = [int(x) / 1e6 for x in LAT.findall(text)]
    miss = [(int(d) / 1e6, int(e) / 1e6) for d, e in MISS.findall(text)]
    return dict(tag=tag, rc=p.returncode, secs=round(time.time() - t, 1), recovery_ok=len(lat),
                misses=len(miss), miss_elapsed_ms=[e for _, e in miss], latencies_ms=lat,
                session_failed=p.returncode != 0, tail=(p.stdout + p.stderr).strip().splitlines()[-1:])


def main():
    ap = ArgumentParser()
    for a in ("python", "baseline", "candidate", "condition", "out"):
        ap.add_argument("--" + a, required=True)
    ap.add_argument("--pairs", type=int, default=20)
    a = ap.parse_args()
    out = Path(a.out) / a.condition
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20261206 + (0 if a.condition == "L" else 1))
    rows = []
    for i in range(1, a.pairs + 1):
        order = ["B", "C"] if rng.random() < .5 else ["C", "B"]
        for arm in order:
            r = trial(a.python, a.baseline if arm == "B" else a.candidate, out, f"{a.condition}-{i:02d}-{arm}")
            r.update(arm=arm, pair=i, order="".join(order))
            rows.append(r)
            with open(out / "trials.jsonl", "a") as f:
                f.write(json.dumps({k: v for k, v in r.items() if k != "latencies_ms"}) + "\n")
            with open(out / "latencies.jsonl", "a") as f:
                f.write(json.dumps(dict(tag=r["tag"], arm=arm, latencies_ms=r["latencies_ms"])) + "\n")
    print("done", a.condition, len(rows))


if __name__ == "__main__":
    main()
