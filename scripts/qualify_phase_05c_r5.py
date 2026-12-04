"""Reproduce the independent workloads with disposable Linux synthetic data.

Run with PYTHONPATH=. from the checked-out revision. The R4-compatible modes
also run with this file copied into scripts/ on the pinned R4 checkout.
"""

from argparse import ArgumentParser
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Timer
from time import monotonic, monotonic_ns, sleep
import json
import logging
import math
import multiprocessing as mp
import os
import sqlite3

from qualify_phase_05c_r4 import TimedSDK, get_origin, measure, _recovery_backlog
from test_phase_05c_r3_iqa_delta import BINDING, Sim, SimStop, SupervisedSimFeed, attestation, seeded
from xauusd.realtime.market_data import tick_capture
from xauusd.realtime.market_data.batch import utc_ms
from xauusd.realtime.market_data.sdk_worker import SDKWorker, SupervisedBatchAdapter
from xauusd.realtime.market_data.tick_journal import TickJournal, replay_ticks


def blocked(path):
    result = measure(path, [60], [.001], 91)
    with closing(sqlite3.connect(path)) as db:
        input_count = db.execute("SELECT count(*) FROM inputs").fetchone()[0]
    replay_ticks(path, path.with_name("blocked-replay.db"))
    return {"workload": "blocked_recovery_91s", "limit_s": 91, "replay": "pass",
            "final_input_count": input_count, **result}


def deterministic(path, poll, commit):
    _, accepted = seeded(path, seconds=120)
    sim = Sim(accepted)
    feed = SupervisedSimFeed(sim)
    feed.poll_seconds = poll
    stop = SimStop(sim, 5000)
    # Use the same virtual clock and fake request timings as the QA. Attach
    # the R5 operational telemetry for thresholds without spawning a terminal.
    feed.worker = SDKWorker(stop, TimedSDK)
    original = TickJournal.append

    def delayed(journal, kind, *args, **kwargs):
        result = original(journal, kind, *args, **kwargs)
        if kind == "RECOVERY":
            sim.elapse(commit)
        return result

    def read(low, high, recovery):
        if recovery:
            sim.elapse(.130)

    feed.on_read = read
    TickJournal.append = delayed
    result = None
    try:
        result = tick_capture.collect_synthetic(feed, path, stop, timer_ns=sim.timer,
                                                clock_attestation=attestation(sim))
    except ValueError as error:
        result = str(error)
    finally:
        TickJournal.append = original
    with closing(TickJournal(path, BINDING, get_origin(path))) as journal:
        pending = journal.db.execute("""
            SELECT count(*) FROM coverage_intervals
            WHERE attempts=0 AND next_attempt_ms<? AND end_ms <= (SELECT cursor_ms FROM state)-15000
        """, (sim.wall_ms - 1000,)).fetchone()[0]
        return {"workload": "virtual_5000_polls", "poll_s": poll, "virtual_waits": sim.waits,
                "commit_delay_s": commit, "connections": feed.connects, "result": result,
                "overdue_eligible_first": pending, **journal.recovery_metrics(sim.wall_ms)}


class Timings(logging.Handler):
    def __init__(self):
        super().__init__()
        self.values = defaultdict(list)
        self.stops = []
        self.deadlines = []

    def emit(self, record):
        fields = record.getMessage().split()
        if fields[0] == "sdk_latency":
            if fields[1] == "operation=connect":
                return
            group = "recovery" if fields[2] == "recovery=True" else "capture"
            for item in fields[3:]:
                key, value = item.split("=")
                self.values[f"{group}_{key}"].append(int(value))
        elif fields[0] == "journal_commit":
            self.values[fields[1].split("=")[1].lower() + "_commit_ns"].append(int(fields[2].split("=")[1]))
        elif fields[0] == "poll_schedule":
            self.values["poll_wake_late_ns"].append(int(fields[1].split("=")[1]))
        elif fields[0] == "sdk_deadline":
            self.deadlines.append(record.getMessage())
        elif fields[0] == "collector_stopped":
            self.stops.append(record.getMessage())

    def distributions(self):
        return {
            key: {"n": len(ordered), **{
                f"p{p}_ms": round(ordered[math.ceil(p * len(ordered) / 100) - 1] / 1e6, 4)
                for p in (50, 95, 99, 100)
            }} for key, values in sorted(self.values.items()) if (ordered := sorted(values))
        }


def contend(path, stop):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE load (id INTEGER PRIMARY KEY, value BLOB)")
        while not stop.is_set():
            with db:
                db.execute("INSERT OR REPLACE INTO load VALUES (1, randomblob(65536))")
            sum(i * i for i in range(40_000))


def latency(path, concurrent, seconds, read_delay):
    os.environ["R4_QUAL_SDK_SECONDS"] = json.dumps([read_delay])
    _recovery_backlog(path)
    with closing(TickJournal(path, BINDING, get_origin(path))) as journal:
        initial = journal.checkpoint()[-1]
    append = TickJournal.append

    def delayed(journal, kind, *args, **kwargs):
        result = append(journal, kind, *args, **kwargs)
        if kind == "RECOVERY":
            sleep(.030)
        return result

    TickJournal.append = delayed
    load_stop = mp.get_context("spawn").Event()
    load = mp.get_context("spawn").Process(target=contend, args=(path.with_suffix(".load"), load_stop))
    if concurrent:
        load.start()
    observer = Timings()
    loggers = [logging.getLogger(SDKWorker.__module__), tick_capture.LOG]
    for logger in loggers:
        logger.setLevel(logging.DEBUG)
        logger.addHandler(observer)
    stop = Event()
    timer = Timer(seconds, stop.set)
    adapter = SupervisedBatchAdapter("XAUUSD", "DEMO LIVE", 1, stop, factory=TimedSDK)
    stamp = utc_ms(adapter.clock())
    began = monotonic()
    timer.start()
    try:
        result = tick_capture.collect_synthetic(adapter, path, stop, clock_attestation=(
            stamp, monotonic_ns(), {"source": "qualification fixture"}))
    finally:
        elapsed = monotonic() - began
        timer.cancel()
        timer.join()
        TickJournal.append = append
        for logger in loggers:
            logger.removeHandler(observer)
        if concurrent:
            load_stop.set()
            load.join(2)
            if load.is_alive():
                load.kill()
                load.join()
    with closing(sqlite3.connect(path)) as db:
        capture = [ts for ts, in db.execute("SELECT at_ms FROM inputs WHERE id>? AND kind='BATCH'", (initial,))]
        outcomes, = db.execute("SELECT count(*) FROM inputs WHERE id>? AND kind='RECOVERY'", (initial,)).fetchone()
    return {
        "workload": "concurrent" if concurrent else "idle", "elapsed_s": elapsed,
        "injected_recovery_read_ms": read_delay * 1000, "injected_commit_ms": 30,
        "capture_commits": len(capture), "max_capture_gap_s": max(
            ((b - a) / 1000 for a, b in zip(capture, capture[1:])), default=None),
        "recovery_outcomes": outcomes, "outcomes_per_s": outcomes / elapsed,
        "sdk_timeouts": adapter.worker.timeouts, "worker_restarts": adapter.worker.restarts,
        "stop_reason": "bounded_stop" if result is False else "measurement_timer",
        "collector_stop_events": observer.stops, "deadline_events": observer.deadlines,
        "latency": observer.distributions(),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("blocked", "deterministic", "latency"))
    parser.add_argument("--seconds", type=float, default=20)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        path = Path(directory)
        if args.mode == "blocked":
            rows = [blocked(path / "blocked.db")]
        elif args.mode == "deterministic":
            rows = [deterministic(path / "quarter.db", .25, 0), deterministic(path / "overload.db", 1, .350)]
        else:
            rows = [latency(path / f"{concurrent}-{delay}.db", concurrent, args.seconds, delay)
                    for concurrent, delay in ((False, .130), (True, .130), (True, .140))]
        for row in rows:
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
