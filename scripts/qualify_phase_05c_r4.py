"""Run real SQLite and spawned synthetic SDK latency scenarios.

Invoke from the repository root with PYTHONPATH=. using the CI environment.
The independent 600-poll workload and 30-day model remain in the R3 script.
"""

from contextlib import closing
from datetime import datetime, timezone
from itertools import cycle
import json
import logging
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Timer
from time import monotonic, monotonic_ns, sleep

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests" / "realtime"))
from test_phase_05c_r3_iqa_delta import Instrument, _recovery_backlog

from xauusd.realtime.market_data import tick_capture
from xauusd.realtime.market_data.batch import Page, utc_ms
from xauusd.realtime.market_data.sdk_worker import SupervisedBatchAdapter
from xauusd.realtime.market_data.tick_journal import TickJournal


class TimedSDK:
    def __init__(self, *args):
        self.account = (42, "iqa")
        self.instrument = Instrument()
        self.latencies = cycle(json.loads(os.environ["R4_QUAL_SDK_SECONDS"]))

    def connect(self):
        pass

    def pages(self, low, high, *, max_calls, timer_ns):
        if max_calls == 4:
            latency = next(self.latencies)
            if latency < 0:
                try:
                    Path(os.environ["R4_QUAL_CRASH_MARKER"]).touch(exist_ok=False)
                except FileExistsError:
                    latency = .010
                else:
                    os._exit(5)
            sleep(latency)
        return (Page(low, high, utc_ms(datetime.now(timezone.utc)), 0, ()),)

    def close(self):
        pass


SCENARIOS = {
    "fast": ([.005], [.001]),
    "120ms": ([.120], [.030]),
    "130ms": ([.130], [.030]),
    "140ms": ([.140], [.030]),
    "variable": ([.010, .120, .140, .080], [.002, .030, .045, .012]),
    "slow": ([.200], [.030]),
    "blocked": ([60], [.001]),
    "transient_crash": ([-1, .010], [.001]),
}


class Measurement(logging.Handler):
    def __init__(self):
        super().__init__()
        self.deferrals = 0

    def emit(self, record):
        self.deferrals += record.msg.startswith("recovery_degraded=budget_deferral")


def measure(path, read, commit, seconds):
    os.environ["R4_QUAL_SDK_SECONDS"] = json.dumps(read)
    os.environ["R4_QUAL_CRASH_MARKER"] = str(path.with_suffix(".crashed"))
    _recovery_backlog(path)
    binding = ["DEMO LIVE", 42, "iqa", {"symbol": "XAUUSD", "tick_size": 0.01}]
    with closing(TickJournal(path, binding, get_origin(path))) as journal:
        start_input = journal.checkpoint()[-1]
        baseline = journal.recovery_metrics(0)["unverified"]
    before_bytes = path.stat().st_size
    append = TickJournal.append
    delays = cycle(commit)

    def delayed(self, kind, *args, **kwargs):
        append(self, kind, *args, **kwargs)
        if kind == "RECOVERY":
            sleep(next(delays))

    TickJournal.append = delayed
    stop = Event()
    adapter = SupervisedBatchAdapter("XAUUSD", "DEMO LIVE", 1, stop, factory=TimedSDK)
    timer = Timer(seconds, stop.set)
    measurement = Measurement()
    logger = tick_capture.LOG
    old_level = logger.level
    logger.setLevel(20)
    logger.addHandler(measurement)
    started = monotonic()
    timer.start()
    try:
        reference = utc_ms(datetime.now(timezone.utc))
        result = tick_capture.collect_synthetic(adapter, path, stop, clock_attestation=(
            reference, monotonic_ns(), {"source": "synthetic qualification", "reference_ms": reference}))
    finally:
        elapsed = monotonic() - started
        timer.cancel()
        TickJournal.append = append
        logger.removeHandler(measurement)
        logger.setLevel(old_level)
    with closing(TickJournal(path, binding, get_origin(path))) as journal:
        metrics = journal.recovery_metrics(utc_ms(datetime.now(timezone.utc)))
        rows = journal.db.execute("SELECT kind, at_ms, payload FROM inputs WHERE id > ?", (start_input,)).fetchall()
    scans = [stamp for kind, stamp, _ in rows if kind == "BATCH"]
    first = []
    outcomes = 0
    for kind, stamp, data in rows:
        if kind == "RECOVERY":
            outcomes += 1
            _, high, attempts = json.loads(data)["interval"]
            if attempts == 0:
                first.append((stamp - high) / 1000)
    gaps = [(b - a) / 1000 for a, b in zip(scans, scans[1:])]
    return {
        "elapsed_s": elapsed, "arrivals": metrics["unverified"] - baseline, "recovery_outcomes": outcomes,
        "active": metrics["active"], "deferred": metrics["deferred"], "exhausted": metrics["exhausted"],
        "budget_deferrals": measurement.deferrals, "sdk_timeouts": adapter.worker.timeouts,
        "worker_restarts": adapter.worker.restarts, "capture_commits": len(scans),
        "max_capture_gap_s": max(gaps, default=None), "first_retry_median_age_s": sorted(first)[len(first)//2] if first else None,
        "journal_growth_bytes": path.stat().st_size - before_bytes,
        "stop_reason": "failure" if result is False else "measurement_timer",
    }


def get_origin(path):
    from sqlite3 import connect
    with closing(connect(path)) as db:
        return json.loads(db.execute("SELECT value FROM settings").fetchone()[0])["origin_ms"]


if __name__ == "__main__":
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 12
    with TemporaryDirectory() as temporary:
        for name, (sdk, commit) in SCENARIOS.items():
            print(json.dumps({"scenario": name, **measure(Path(temporary) / f"{name}.db",
                                                          sdk, commit, duration)}), flush=True)
