"""IQA Phase 02B-INT: pengukuran skala (bukan tes; tidak dikoleksi pytest).

Mengukur waktu build() dan puncak RSS untuk N tick sintetis dalam satu publikasi,
masing-masing di proses terpisah, lalu menulis JSON ke stdout.

    python tests/phase02b_int_iqa/bench_scale.py 50000 200000 500000
"""
import json
import resource
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]


def one(n):
    from _iqa_common import SHA, make_receipt
    from tools.phase02b_int.publication import build, jsonl  # noqa: F401
    start = datetime(2024, 1, 1, tzinfo=UTC)
    base = int(start.timestamp() * 1000)
    step = 250  # 4 tick/detik
    tmp = Path(tempfile.mkdtemp())
    path = tmp / "t.csv"
    with path.open("w") as f:
        f.write("epoch_ms,bid,ask,bid_volume,ask_volume\n")
        for i in range(n):
            bid = 2000 + (i % 997) / 100
            f.write(f"{base + i * step},{bid:.2f},{bid + 0.2:.2f},1,1\n")
    end = start + timedelta(milliseconds=n * step)
    end = end.replace(second=0, microsecond=0)
    t0 = time.perf_counter()
    details, output = build([(path, make_receipt(path, "jforex", "dukascopy", "tick"))],
                            start, end, SHA)
    elapsed = time.perf_counter() - t0
    rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {"ticks": n, "input_bytes": path.stat().st_size, "build_seconds": round(elapsed, 2),
            "peak_rss_mib": round(rss_kib / 1024, 1),
            "output_bytes": sum(len(v) for v in output.values())}


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        print(json.dumps(one(int(sys.argv[2]))))
    else:
        rows = [json.loads(subprocess.check_output([sys.executable, __file__, "--one", n]))
                for n in sys.argv[1:]]
        print(json.dumps(rows, indent=1))
