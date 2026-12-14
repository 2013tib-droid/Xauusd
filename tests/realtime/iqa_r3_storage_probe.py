"""Bounded storage and scheduling probe for Phase 05C-R3 independent QA.

Not collected by pytest. Run from the repository root:

    PYTHONPATH=. python tests/realtime/iqa_r3_storage_probe.py [polls] [ticks_per_second]

It drives the actual SQLite journal through the production four-slot recovery
policy on synthetic one-second polls, with a configurable number of synthetic
ticks per second carried through every scan overlap and every recovery read.
All figures are measurements of this bounded run; 30-day figures are linear
extrapolations of the measured slope and are labelled as projections.
"""

from contextlib import closing
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic, process_time

from xauusd.realtime.market_data import tick_journal as storage
from xauusd.realtime.market_data.batch import Page, Tick
from xauusd.realtime.market_data.sdk_worker import RECOVERY_CALLS

START = 1_800_000_000_000
MONTH_POLLS = 30 * 86_400


def ticks_between(low, high, per_second):
    if not per_second:
        return ()
    step = 1000 // per_second
    return tuple((Tick(event_ms=t, bid=2350.0 + (t % 7) * 0.01, ask=2350.25 + (t % 7) * 0.01,
                       last=0.0, volume=0, flags=6, volume_real=0.0), 1)
                 for t in range(low - low % step + (step if low % step else 0), high, step))


def size(path):
    main = path.stat().st_size
    wal = Path(str(path) + "-wal")
    return main, wal.stat().st_size if wal.exists() else 0


def run(path, polls, per_second):
    samples, slowest_poll = [], 0.0
    began, cpu = monotonic(), process_time()
    with closing(storage.TickJournal(path, "iqa-probe", START)) as journal:
        for second in range(1, polls + 1):
            t0 = monotonic()
            end = START + second * 1000
            now = end + 2000
            cursor = journal.checkpoint()[0]
            low = max(START, cursor - storage.OVERLAP_MS)
            journal.ingest((Page(low, end, now, 0, ticks_between(low, end, per_second)),), now,
                           journal.checkpoint())
            for slot in range(RECOVERY_CALLS):
                interval = journal.next_recovery(now, first=slot == 0)
                if interval is None:
                    break
                a, b, _ = interval
                journal.recover(interval, (Page(a, b, now, 0, ticks_between(a, b, per_second)),), now,
                                journal.checkpoint())
            slowest_poll = max(slowest_poll, monotonic() - t0)
            if second % (polls // 4) == 0:
                db = journal.db
                pages = db.execute("PRAGMA page_count").fetchone()[0] * db.execute("PRAGMA page_size").fetchone()[0]
                tables = {name: db.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
                          for name in ("inputs", "ticks", "coverage_reads", "coverage_intervals", "quality")}
                payload = db.execute("SELECT sum(length(payload)) FROM inputs").fetchone()[0]
                samples.append({"poll": second, "allocated_bytes": pages, "wal_bytes": size(path)[1],
                                "input_payload_bytes": payload, "rows": tables,
                                **{k: v for k, v in journal.recovery_metrics(now).items() if k != "mode"}})
    first, last = samples[0], samples[-1]
    slope = (last["allocated_bytes"] - first["allocated_bytes"]) / (last["poll"] - first["poll"])
    return {
        "polls": polls, "ticks_per_second": per_second, "samples": samples,
        "bytes_per_poll_slope": slope,
        "projected_30d_bytes_at_1hz": slope * MONTH_POLLS,
        "payload_share_of_growth": (last["input_payload_bytes"] - first["input_payload_bytes"])
        / max(1, last["allocated_bytes"] - first["allocated_bytes"]),
        "slowest_poll_seconds": slowest_poll,
        "cpu_seconds": process_time() - cpu, "elapsed_seconds": monotonic() - began,
    }


def backlog(path, deferred):
    with closing(storage.TickJournal(path, "iqa-probe", START)) as journal:
        top = START + (deferred + 1124) * 1000
        journal.db.execute("UPDATE state SET cursor_ms=?, accepted_ms=?", (top, top + 2000))
        journal.db.executemany(
            "INSERT INTO coverage_intervals(start_ms, end_ms, next_attempt_ms, recovery_status, attempts)"
            " VALUES (?,?,?,?,?)",
            # Every active interval is on its last attempt, so each outcome
            # exhausts it and promotes the oldest deferred interval.
            ((START + i * 1000, START + i * 1000 + 1000, START + i * 1000 + 61_000,
              "DEFERRED" if i < deferred else "PENDING", 0 if i < deferred else storage.RECOVERY_ATTEMPTS - 1)
             for i in range(deferred + 1024)))
        journal.db.commit()
    t = monotonic()
    journal = storage.TickJournal(path, "iqa-probe", START)
    opened = monotonic() - t
    try:
        now = top + 10_000_000
        selects, recovers, exhausts = [], [], []
        for _ in range(300):
            t = monotonic()
            interval = journal.next_recovery(now, first=False)
            selects.append(monotonic() - t)
            t = monotonic()
            journal.recover(interval, (), now, journal.checkpoint(), failure="EMPTY")
            (exhausts if interval[2] == storage.RECOVERY_ATTEMPTS - 1 else recovers).append(monotonic() - t)
            now += 1
        t = monotonic()
        metrics = journal.recovery_metrics(now)
        metrics_time = monotonic() - t
        t = monotonic()
        ranges = journal.db.execute("SELECT count(*) FROM unverified_coverage_ranges").fetchone()[0]
        view_time = monotonic() - t
    finally:
        journal.close()

    def p(values, q):
        values = sorted(values)
        return values[min(len(values) - 1, int(q * len(values)))] if values else None

    return {"deferred": deferred, "file_bytes": path.stat().st_size, "open_seconds": opened,
            "select_p50": p(selects, .5), "select_p99": p(selects, .99),
            "recover_p50": p(recovers, .5), "recover_p99": p(recovers, .99),
            "exhaust_with_promotion_p50": p(exhausts, .5),
            "recovery_metrics_seconds": metrics_time, "unverified_view_seconds": view_time,
            "unverified_ranges": ranges, "active": metrics["active"], "deferred_after": metrics["deferred"],
            "exhausted_after": metrics["exhausted"]}


def main():
    polls = int(sys.argv[1]) if len(sys.argv) > 1 else 1800
    rates = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [0, 4]
    with TemporaryDirectory(dir=os.environ.get("IQA_PROBE_DIR")) as directory:
        directory = Path(directory)
        result = {"workload": [run(directory / f"w{r}.db", polls, r) for r in rates],
                  "backlog": [backlog(directory / f"b{n}.db", n) for n in (10_000, 100_000, 1_000_000)]}
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
