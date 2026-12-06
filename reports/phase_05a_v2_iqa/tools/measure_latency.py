"""Controlled offline latency measurements for Phase 05A realtime v2 (IQA).

Run from the root of a checkout of candidate 16fe479b3c2d280f906d64a4cee2e32996ab92f6:

    PYTHONTZPATH='' python <this file> --out <json>

Synthetic fixtures only. Measures wall-clock service time of the writer and the read API on
this host. These are EMPIRICAL numbers for this Linux container; they are not a native
Windows/MT5 measurement and do not establish a production latency guarantee.
"""

from argparse import ArgumentParser
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import statistics
import sys
import tempfile
import time

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "tests" / "realtime"), str(ROOT)]

from fastapi.testclient import TestClient  # noqa: E402

import test_phase_05a_latency_v2 as fx  # noqa: E402
from test_realtime import SOURCE  # noqa: E402
from xauusd.realtime.adapters import event_for  # noqa: E402
from xauusd.realtime.api_v2 import create_v2_app  # noqa: E402
from xauusd.realtime.storage import Journal  # noqa: E402

US = timedelta(microseconds=1)


def summary(samples_ns):
    data = sorted(samples_ns)
    pick = lambda q: data[min(len(data) - 1, int(q * len(data)))] / 1e6  # noqa: E731
    return {"n": len(data), "min_ms": data[0] / 1e6, "p50_ms": pick(.50), "p90_ms": pick(.90),
            "p95_ms": pick(.95), "p99_ms": pick(.99), "max_ms": data[-1] / 1e6,
            "mean_ms": statistics.fmean(data) / 1e6}


def timed(call):
    start = time.perf_counter_ns()
    value = call()
    return time.perf_counter_ns() - start, value


def processor_samples(case, repeats):
    """In-memory ProcessorV2.apply service time: publication heartbeat and entry quote."""
    publication, quote = [], []
    for _ in range(repeats):
        process = deepcopy(fx.warm_processor(case))
        _, strict = fx.warm_input(case)
        elapsed, _ = timed(lambda: process.apply(event_for(SOURCE, "HEARTBEAT", strict.timestamp)))
        publication.append(elapsed)
        elapsed, _ = timed(lambda: process.apply(fx.entry_quote(case, strict.timestamp, 1)))
        quote.append(elapsed)
    return summary(publication), summary(quote)


def journal_samples(db, case, quotes):
    """Durable Journal.append (SQLite WAL, synchronous=FULL) after warm-up."""
    _, strict = fx.warm_input(case)
    out = {}
    with Journal(db, fx.make_v2()) as journal:
        elapsed, _ = timed(lambda: journal.append(event_for(SOURCE, "HEARTBEAT", strict.timestamp)))
        out["publication_append_ms"] = elapsed / 1e6
        samples = []
        base = strict.timestamp
        for index in range(quotes):
            at = base + index * 1000 * US  # 1 ms spacing: stays within the publication minute
            event = fx.entry_quote(fx.BUY if case == fx.BUY else fx.SELL, at, 0, sequence=str(index + 1))
            elapsed, _ = timed(lambda: journal.append(event))
            samples.append(elapsed)
        out["quote_append"] = summary(samples)
    return out


def api_samples(db, case, requests):
    _, strict = fx.warm_input(case)
    client = TestClient(create_v2_app(db, clock=lambda: strict.timestamp + 2 * US))
    path = fx.LATEST if case == fx.BUY else fx.LATEST.replace("M5", "M15")
    samples = []
    for _ in range(requests):
        elapsed, response = timed(lambda: client.get(path))
        assert response.status_code == 200
        samples.append(elapsed)
    return summary(samples)


def recovery_samples(db, repeats):
    samples = []
    for _ in range(repeats):
        elapsed, _ = timed(lambda: Journal(db, fx.make_v2()).close())
        samples.append(elapsed)
    events, = sqlite3.connect(db).execute("SELECT COUNT(*) FROM market_events").fetchone()
    return {"events": events, **summary(samples)}


def main():
    parser = ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--processor-repeats", type=int, default=40)
    parser.add_argument("--quotes", type=int, default=2000)
    parser.add_argument("--requests", type=int, default=300)
    parser.add_argument("--recoveries", type=int, default=3)
    args = parser.parse_args()
    report = {
        "candidate": os.environ.get("CANDIDATE_SHA", "16fe479b3c2d280f906d64a4cee2e32996ab92f6"),
        "host": {"platform": platform.platform(), "python": platform.python_version(),
                 "sqlite": sqlite3.sqlite_version, "cpu_count": os.cpu_count()},
        "scope": "synthetic fixture, Linux container, single writer, local SQLite; not native Windows/MT5",
        "cases": {},
    }
    work = Path(tempfile.mkdtemp(prefix="iqa-lat-"))
    for case in (fx.BUY, fx.SELL):
        name = f"{case[2]}-{case[0]}"
        prefix, _ = fx.warm_input(case)
        warm = work / f"{name}.db"
        with Journal(warm, fx.make_v2()) as journal:
            for event in prefix:
                journal.append(event)
        publication, quote = processor_samples(case, args.processor_repeats)
        measured = work / f"{name}-measured.db"
        shutil.copy(warm, measured)
        result = {"processor_publication": publication, "processor_entry_quote": quote,
                  **journal_samples(measured, case, args.quotes),
                  "api_signals_latest": api_samples(measured, case, args.requests),
                  "restart_recovery": recovery_samples(measured, args.recoveries)}
        report["cases"][name] = result
        print(name, json.dumps(result, indent=1))
    args.out.write_text(json.dumps(report, indent=2, default=str) + "\n")
    shutil.rmtree(work)


if __name__ == "__main__":
    main()
