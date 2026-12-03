"""Run the read-only MT5 batch collector independently of the dashboard and execution."""

from argparse import ArgumentParser
from contextlib import closing
from dataclasses import asdict
from datetime import datetime
import json
import logging
from pathlib import Path
import signal
import sqlite3
from threading import Event
from time import monotonic_ns

from ..adapters import AdapterError
from .batch import ClockAnomaly, ReadClock, SECOND, utc_ms
from .sdk_worker import RECOVERY_CALLS, RECOVERY_FRACTION, SupervisedBatchAdapter
from .tick_journal import OVERLAP_MS, TickJournal, minute, private_path, replay_ticks

LOG = logging.getLogger(__name__)


def collect(adapter, path, stop, *, closures=(), reconcile=False, timer_ns=monotonic_ns, clock_attestation=None):
    journal = None
    previous_clock = None
    supervised = isinstance(adapter, SupervisedBatchAdapter)
    startup_probe = False
    if supervised and clock_attestation is None:
        raise ValueError("Independent UTC attestation required")
    reconciliation_cursor = 0
    delay = adapter.poll_seconds
    degraded = False
    overloaded = False
    try:
        while not stop.is_set():
            attempted = None
            recovery = False
            if journal is not None and journal.clock_untrusted() and not startup_probe:
                stop.wait(min(30.0, delay))
                continue
            try:
                clock = ReadClock(adapter.clock, timer_ns, previous_clock)
                if adapter.api is None:
                    adapter.connect()
                    now, _ = clock.sample()
                    login, server = adapter.account
                    binding = [adapter.source.environment, login, server, asdict(adapter.instrument)]
                    if journal is None:
                        with closing(sqlite3.connect(path)) as db:
                            exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='settings'").fetchone()
                            origin_row = db.execute("SELECT value FROM settings").fetchone() if exists else None
                        origin = json.loads(origin_row[0])["origin_ms"] if origin_row else now
                        journal = TickJournal(path, binding, origin, closures)
                        resumed = origin_row is not None
                        if supervised:
                            reference, measured_ns, evidence = clock_attestation
                            _, observed_ns = clock.previous
                            if (abs((now - reference) * 1_000_000 - (observed_ns - measured_ns)) > 2_000_000_000
                                    or now < journal.checkpoint()[3]):
                                raise ClockAnomaly("CLOCK_ATTESTATION_MISMATCH")
                            journal.append("CLOCK_ATTESTED", now, evidence, expected=journal.checkpoint())
                        elif journal.clock_untrusted():
                            continue
                    else:
                        if binding != json.loads(journal.config)["binding"]:
                            raise AdapterError("SOURCE_MISMATCH")
                        resumed = True
                    if resumed:
                        checkpoint = journal.checkpoint()
                        if now < checkpoint[3]:
                            # A legacy journal has no continuity anchor. Allow one
                            # diagnostic probe for in-process adapters while the
                            # durable latch blocks all publication.
                            startup_probe = not supervised and previous_clock is None and not journal.clock_untrusted()
                            raise ClockAnomaly("CLOCK_REGRESSION")
                        journal.append("RECONNECT", now, None, expected=checkpoint)

                committed = False
                recovery_failure = None
                now, _ = clock.sample()
                checkpoint = journal.checkpoint()
                cursor, _, _, accepted, _ = checkpoint
                if now < accepted:
                    raise ClockAnomaly("CLOCK_REGRESSION")
                if accepted and now - accepted > 20 * SECOND and checkpoint[2] <= accepted:
                    journal.append("RECONNECT", now, None, expected=checkpoint)
                    checkpoint = journal.checkpoint()
                start = max(minute(origin), cursor - OVERLAP_MS)
                end = min(cursor + 30 * SECOND, (now // SECOND - 2) * SECOND)
                if end > cursor:
                    attempted = [start, end]
                    pages = adapter.pages(start, end, timer_ns=timer_ns, read_clock=clock)
                    available, began = clock.sample()
                    journal.ingest(pages, available, checkpoint)
                    committed = True
                    newest = journal.db.execute("SELECT max(event_ms) FROM ticks").fetchone()[0]
                    LOG.info("batch_committed cursor_ms=%s processing_ns=%s freshness_ms=%s",
                             end, timer_ns() - began, None if newest is None else available - newest)
                    attempted = None
                now, began_recovery = clock.sample()
                for slot in range(RECOVERY_CALLS if supervised else 1):
                    remaining = adapter.poll_seconds * RECOVERY_FRACTION - (timer_ns() - began_recovery) / 1e9
                    if supervised and remaining <= 0:
                        break
                    interval = journal.next_recovery(now, first=slot == 0)
                    if interval is None:
                        break
                    recovery = True
                    checkpoint = journal.checkpoint()
                    low, high, _ = interval
                    attempted = [low, high]
                    try:
                        limits = {"recovery_timeout": min(remaining, 0.15)} if supervised else {}
                        pages = adapter.pages(low, high, timer_ns=timer_ns, read_clock=clock, **limits)
                        failure = None
                    except ClockAnomaly:
                        raise
                    except AdapterError as error:
                        pages, failure = (), str(error)
                    available, _ = clock.sample()
                    now = available
                    journal.recover(interval, pages, available, checkpoint, failure=failure)
                    recovery_failure = recovery_failure or failure
                    attempted = None
                    if failure and (not supervised or adapter.api is None or adapter.worker.process is None):
                        raise AdapterError(failure)
                    recovery = False
                startup_probe = False
                if reconcile:
                    start_ms = journal.next_reconciliation(reconciliation_cursor, now)
                    if start_ms is not None:
                        checkpoint = journal.checkpoint()
                        status, native = adapter.native_bid_m1(start_ms)
                        available, _ = clock.sample()
                        journal.append("NATIVE", available,
                                       [start_ms, status, native, adapter.instrument.tick_size / 2],
                                       expected=checkpoint)
                        reconciliation_cursor = start_ms
                    else:
                        reconciliation_cursor = 0
                previous_clock = clock.previous
                delay = adapter.poll_seconds
                if supervised:
                    adapter.worker.record_poll(committed=committed, healthy=recovery_failure is None)
                    deferred = journal.db.execute(
                        "SELECT 1 FROM coverage_intervals WHERE recovery_status='DEFERRED' LIMIT 1"
                    ).fetchone() is not None
                    if deferred and not overloaded:
                        LOG.warning("collector_degraded reason=RECOVERY_OVERLOAD")
                    elif overloaded and not deferred:
                        LOG.info("collector_recovery_overload_cleared")
                    overloaded = deferred
                if recovery_failure and not degraded:
                    LOG.warning("collector_degraded reason=%s", recovery_failure)
                elif degraded and not recovery_failure and committed:
                    LOG.info("collector_reads_resumed")
                if recovery_failure or committed:
                    degraded = recovery_failure is not None
            except (AdapterError, ValueError) as error:
                reason = str(error) if isinstance(error, AdapterError) else "INVALID_BATCH_OR_CLOCK"
                if journal is not None:
                    cursor = journal.checkpoint()
                    try:
                        failed_at = utc_ms(adapter.clock())
                    except ValueError:
                        failed_at = cursor[3]
                    clock_fault = isinstance(error, (ClockAnomaly, ValueError))
                    if clock_fault and not reason.startswith("CLOCK_"):
                        reason = "CLOCK_OR_BATCH_INVALID"
                    journal.append("FAULT", failed_at, {
                        "reason": reason, "window": attempted, "clock_latch": clock_fault,
                        "global_recovery": recovery and clock_fault,
                        "last_clock_sample": clock.previous if clock_fault else None,
                    }, expected=cursor)
                    if attempted is not None or previous_clock is not None:
                        startup_probe = False
                    if clock_fault:
                        LOG.error("collector_clock_locked reason=%s action=restart_with_independent_utc", reason)
                        if supervised:
                            return False
                if supervised and reason == "SDK_RESTART_EXHAUSTED":
                    LOG.error("collector_unhealthy reason=%s consecutive_failures=%s",
                              reason, adapter.worker.consecutive_failures)
                    return False
                if reason == "SDK_STOPPING" and stop.is_set():
                    break
                if not degraded:
                    LOG.warning("collector_degraded reason=%s worker_restarts=%s", reason,
                                adapter.worker.restarts if supervised else None)
                degraded = True
                try:
                    adapter.close()
                except AdapterError:
                    LOG.warning("terminal_shutdown_failed")
                previous_clock = None if isinstance(error, (ClockAnomaly, ValueError)) else clock.previous
                stop.wait(delay)
                delay = min(30.0, delay * 2)
                continue
            stop.wait(adapter.poll_seconds)
    finally:
        if journal is not None:
            journal.close()
        adapter.close()


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("mt5-batch")
    capture.add_argument("--db", required=True, type=Path)
    capture.add_argument("--symbol", required=True)
    capture.add_argument("--environment", choices=("DEMO LIVE", "LIVE"), required=True)
    capture.add_argument("--poll-seconds", type=float, default=1.0)
    capture.add_argument("--closures", type=Path, help="Private JSON array of UTC interval endpoint pairs")
    capture.add_argument("--reconcile-bid", action="store_true")
    capture.add_argument("--trusted-utc", required=True, help="Current UTC from an independent source")
    capture.add_argument("--clock-evidence", required=True, help="Operator and independent UTC source reference")
    replay = commands.add_parser("replay")
    replay.add_argument("--db", required=True, type=Path)
    replay.add_argument("--output", required=True, type=Path)
    replay.add_argument("--replace", action="store_true", help="Replace a completed replay artifact")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        if args.command == "replay":
            replay_ticks(args.db, args.output, replace=args.replace)
        else:
            stop = Event()
            for name in (signal.SIGTERM, signal.SIGINT):
                signal.signal(name, lambda *_: stop.set())
            closures = ()
            if args.closures:
                pairs = json.loads(args.closures.read_text(encoding="utf-8"))
                closures = tuple((utc_ms(datetime.fromisoformat(a)), utc_ms(datetime.fromisoformat(b)))
                                 for a, b in pairs)
            path = private_path(args.db)
            path.touch(mode=0o600, exist_ok=True)
            measured_ns = monotonic_ns()
            reference = utc_ms(datetime.fromisoformat(args.trusted_utc))
            evidence = args.clock_evidence.strip()
            if not evidence or not 0.1 <= args.poll_seconds <= 10:
                raise ValueError("Independent clock evidence and a valid polling interval are required")
            adapter = SupervisedBatchAdapter(args.symbol, args.environment, args.poll_seconds, stop)
            if collect(adapter, path, stop, closures=closures, reconcile=args.reconcile_bid,
                       clock_attestation=(reference, measured_ns, {"source": evidence, "reference_ms": reference})) is False:
                return 1
    except (OSError, ValueError, TypeError, sqlite3.Error, RuntimeError):
        LOG.error("Batch journal or collector configuration failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
