"""Synthetic Linux resource measurement for one dense UTC day. NOT native Windows/JForex evidence.

    cd <candidate> && LSIQA_CANDIDATE=$PWD python <qa>/scripts/low_storage_iqa/measure.py <workdir> <ticks/hour> <out.json>
"""
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

sys.path[:0] = [os.environ["LSIQA_CANDIDATE"], str(Path(__file__).parent)]
import lsiqa  # noqa: E402

CHILD = r'''
import json, resource, sys, time
sys.path[:0] = [sys.argv[1], sys.argv[2]]
from pathlib import Path
from lsiqa import Probe
from scripts.low_storage.storage import Admission
from scripts.low_storage.partition import convert, ordered_ticks
from scripts.low_storage.replay import replay
from types import SimpleNamespace
work = Path(sys.argv[3]); stage = sys.argv[4]
probe = Probe({work: ("v", 10**15)})
t = time.time()
if stage == "convert":
    m = convert(work / "root" / "dense", work / "out", Admission(work / "sys", work / "out", work / "vcache",
                10**11, 10**10, probe), 10**10)
    extra = {"rows": m["rows"], "parquet_bytes": m["partition"]["bytes"]}
else:
    import hashlib
    path = work / "out" / "2020-01-15.json"
    entry = {"path": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    catalog = {"start_utc": "2020-01-15T00:00:00+00:00", "end_exclusive_utc": "2020-01-16T00:00:00+00:00",
               "version": "m", "partitions": [entry]}
    policy = Admission(work / "sys", work / "out", work / "out", 0, 10**11, probe)
    bars = 0
    for frames, _ in replay(work / "out", catalog, SimpleNamespace(state=lambda _: "active"),
                            max_rows_15m=10**7, admission=policy):
        bars += sum(len(v) for v in frames.values())
    extra = {"bars": bars}
print(json.dumps({"seconds": round(time.time() - t, 2),
                  "peak_rss_mib": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), **extra}))
'''


def main():
    work, per_hour, output = Path(sys.argv[1]).resolve(), int(sys.argv[2]), Path(sys.argv[3])
    for name in ("sys", "root", "vcache", "out"):
        (work / name).mkdir(parents=True, exist_ok=True)
    base = lsiqa.ms("2020-01-15T00:00:00+00:00")
    step = 3_600_000 // per_hour
    ticks = [(base + h * 3_600_000 + i * step, round(1930 + ((h * per_hour + i) * 7919 % 5000) / 1000, 3),
              round(1930.25 + ((h * per_hour + i) * 7919 % 5000) / 1000, 3), round(1 + i % 13 / 4, 2), 1.0)
             for h in range(24) for i in range(per_hour)]
    hour_bytes = 80 * per_hour + 4096
    t = time.time()
    before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    lsiqa.run_bounded(work / "root", "dense", "2020-01-15", work / "sys", work / "vcache",
                      24 * (hour_bytes + 65536) + 2**20, 10**7, hour_bytes, ticks)
    java = {"seconds": round(time.time() - t, 2),
            "peak_rss_mib_harness_jvm": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024, 1)}
    raw = work / "root" / "dense"
    raw_bytes = sum(p.stat().st_size for p in raw.glob("*.csv"))
    custody_bytes = sum(p.stat().st_size for r in (raw, raw.with_name("dense.jforex-commitment"))
                        for p in r.rglob("*") if p.is_file())
    results = {"ticks": len(ticks), "ticks_per_hour": per_hour, "raw_csv_bytes": raw_bytes,
               "custody_bytes": custody_bytes, "java_export": java}
    for stage in ("convert", "replay"):
        done = subprocess.run([sys.executable, "-c", CHILD, os.environ["LSIQA_CANDIDATE"], str(Path(__file__).parent),
                               str(work), stage], capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(done.stderr[-3000:])
        results[stage] = json.loads(done.stdout)
    results["parquet_to_raw_ratio"] = round(results["convert"]["parquet_bytes"] / raw_bytes, 4)
    results["note"] = "Synthetic Linux measurement; prices are a deterministic pattern, not market data."
    output.write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
