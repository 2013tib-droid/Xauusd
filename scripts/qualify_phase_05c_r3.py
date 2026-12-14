"""Measure SQLite and project 30 days of R3 admission and retry scheduling."""

from collections import deque
from contextlib import closing
import heapq
import json
from pathlib import Path
import resource
from tempfile import TemporaryDirectory
from time import monotonic_ns, process_time

from xauusd.realtime.market_data.batch import Page
from xauusd.realtime.market_data.sdk_worker import RECOVERY_CALLS
from xauusd.realtime.market_data.tick_journal import (
    MAX_ACTIVE_RECOVERY, RECOVERY_ATTEMPTS, RECOVERY_DELAY_MS, TickJournal,
)

START = 1_800_000_000_000
DAYS = 30


def sqlite_workload(path, slots):
    began, cpu = monotonic_ns(), process_time()
    first_latencies = []
    samples = []
    with closing(TickJournal(path, "synthetic", START)) as journal:
        for second in range(1, 601):
            end = START + second * 1000
            now = end + 2000
            scan = Page(max(START, end - 16_000), end, now, 0, ())
            journal.ingest((scan,), now, journal.checkpoint())
            for slot in range(slots):
                work = journal.next_recovery(now, first=slot == 0)
                if work is None:
                    break
                low, high, attempts = work
                journal.recover(work, (Page(low, high, now, 0, ()),), now, journal.checkpoint())
                if not attempts:
                    first_latencies.append(now - high)
            if second in (300, 600):
                active = journal.recovery_metrics(now)
                active.update(
                    poll=second,
                    arrives_per_s=1,
                    attempts_per_s=active["attempts"] / second,
                    allocated_bytes=journal.db.execute("PRAGMA page_count").fetchone()[0]
                    * journal.db.execute("PRAGMA page_size").fetchone()[0],
                    wal_bytes=Path(str(path) + "-wal").stat().st_size,
                    first_retry_max_ms=max(first_latencies),
                    first_retry_mean_ms=sum(first_latencies) / len(first_latencies),
                    overdue_first=journal.db.execute("""
                        SELECT count(*) FROM coverage_intervals
                        WHERE attempts=0 AND next_attempt_ms<=?
                    """, (now,)).fetchone()[0],
                    capture_interruptions=0, worker_restarts=0,
                )
                samples.append(active)
    return {"samples": samples, "cpu_seconds": process_time() - cpu,
            "elapsed_seconds": (monotonic_ns() - began) / 1e9,
            "process_peak_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}


def simulate(scenario):
    duration = DAYS * 86_400
    first, retry, deferred = [], [], deque()
    arrivals = served = exhausted = interruptions = restarts = 0
    first_count = latency_total = max_latency = peak = 0
    # Scale integer timestamps to permit four leaves in one poll. All leaves
    # are mature outside the 15 s overlap by their 60 s first due time.
    unit = 4
    delay = RECOVERY_DELAY_MS * unit // 1000

    for second in range(1, duration + 1):
        if scenario == "clock_anomalies" and 3600 <= second % 86_400 < 3660:
            interruptions += 1  # Manual re-attestation after a minute.
            continue
        if scenario == "reconnect_storms" and second % 3600 < 10:
            interruptions += 1
            restarts += second % 3600 == 0
            continue
        if scenario == "blocked_sdk" and second >= 3600:
            # Inject four consecutive transport failures ending in exhaustion.
            interruptions += 1
            restarts += second in (3611, 3623, 3637)
            continue

        now = second * unit
        leaves = 4 if scenario == "overload" else 1
        slots = 1 if scenario in ("slow_sdk", "overload") else RECOVERY_CALLS
        for leaf in range(leaves):
            stamp = now - 2 * unit - (leaves - 1 - leaf)
            arrivals += 1
            if len(first) + len(retry) < MAX_ACTIVE_RECOVERY:
                heapq.heappush(first, (stamp + delay + 2 * unit, stamp, 0))
            elif deferred and deferred[-1][1] == stamp - 1:
                deferred[-1][1] = stamp
            else:
                deferred.append([stamp, stamp])
        peak = max(peak, len(first) + len(retry))
        for slot in range(slots):
            if first and first[0][0] <= now and (slot == 0 or not retry or first[0] <= retry[0]):
                due_heap = first
            elif retry and retry[0][0] <= now:
                due_heap = retry
            else:
                break
            _, stamp, attempts = heapq.heappop(due_heap)
            served += 1
            if not attempts:
                first_count += 1
                latency_total += now - stamp
                max_latency = max(max_latency, now - stamp)
            attempts += 1
            if attempts < RECOVERY_ATTEMPTS:
                heapq.heappush(retry, (now + delay, stamp, attempts))
            else:
                exhausted += 1
                if deferred:
                    low, high = deferred[0]
                    heapq.heappush(first, (low + delay + 2 * unit, low, 0))
                    if low == high:
                        deferred.popleft()
                    else:
                        deferred[0][0] += 1

    active = len(first) + len(retry)
    pending = arrivals - exhausted
    oldest = min([item[1] for item in first + retry] + ([deferred[0][0]] if deferred else []),
                 default=duration * unit)
    return {
        "seconds": duration, "arrivals": arrivals, "attempts": served, "exhausted": exhausted,
        "arrival_intervals_per_s": arrivals / duration, "service_attempts_per_s": served / duration,
        "active": active, "peak_active": peak, "deferred": pending - active, "unverified": arrivals,
        "oldest_pending_seconds": duration - oldest / unit,
        "first_retry_max_seconds": max_latency / unit,
        "first_retry_mean_seconds": latency_total / max(1, first_count) / unit,
        "capture_interrupted_polls": interruptions, "worker_restarts": restarts,
    }


def main():
    with TemporaryDirectory() as directory:
        local = {str(slots): sqlite_workload(Path(directory) / f"{slots}.db", slots)
                 for slots in (1, RECOVERY_CALLS)}
    scenarios = ("normal", "persistent_omissions", "empty", "clock_anomalies", "reconnect_storms",
                 "slow_sdk", "blocked_sdk", "overload")
    began, cpu = monotonic_ns(), process_time()
    projected = {scenario: simulate(scenario) for scenario in scenarios}
    print(json.dumps({
        "sqlite": local, "simulation": projected,
        "model_runtime": {"cpu_seconds": process_time() - cpu,
                          "elapsed_seconds": (monotonic_ns() - began) / 1e9,
                          "process_peak_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
    }, indent=2))


if __name__ == "__main__":
    main()
