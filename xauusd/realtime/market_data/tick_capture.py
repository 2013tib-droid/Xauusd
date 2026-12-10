"""Run the read-only MT5 batch collector independently of the dashboard and execution."""

from argparse import ArgumentParser
from contextlib import closing
from dataclasses import asdict
from datetime import datetime
import json
import logging
import math
from pathlib import Path
import signal
import sqlite3
from threading import Event
from time import monotonic_ns

from ..adapters import AdapterError
from .batch import ClockAnomaly, ReadClock, SECOND, utc_ms
from .sdk_worker import (
    RECOVERY_CALLS, RECOVERY_COMMIT_RESERVE, RECOVERY_FRACTION, RECOVERY_TIMEOUT,
    RECOVERY_SCHEDULING_RESERVE, SDKWorker, SupervisedBatchAdapter,
)
from .storage_limits import (
    MIB, StorageLimits, check_replay_space, measured_bytes_per_poll, recommend_limits,
)
from .utc_reference import (
    DEFAULT_PROVIDERS, REATTEST_DEFAULT_S, Provider, acquire, check_providers, check_reattest_seconds,
)
from .tick_journal import (
    OVERLAP_MS, RECOVERY_ATTEMPTS, CaptureAckFailed, CaptureDeadlineExpired, TickJournal, minute, private_path,
    replay_ticks,
)

LOG = logging.getLogger(__name__)
CAPTURE_STARTUP_GRACE = 3.0
OLDEST_PENDING_WARNING_MS = 240_000
OVERDUE_WARNING_MS = 5_000
OLDEST_PENDING_STOP_MS = 1_800_000
OVERDUE_STOP_MS = 1_200_000
DEFERRED_STOP = 128
CURSOR_LAG_WARNING_MS = 10_000
CURSOR_LAG_STOP_MS = 300_000


def recovery_budget(poll_seconds):
    slot_cost = RECOVERY_TIMEOUT + RECOVERY_COMMIT_RESERVE + RECOVERY_SCHEDULING_RESERVE
    budget = poll_seconds * RECOVERY_FRACTION
    if (not math.isfinite(poll_seconds) or poll_seconds > 10
            or budget <= (RECOVERY_ATTEMPTS + 1) * slot_cost):
        raise ValueError("POLL_RECOVERY_HEADROOM: polling interval cannot admit nominal recovery")
    return budget


def collect(adapter, path, stop, *, closures=(), reconcile=False, storage_limits,
            providers=DEFAULT_PROVIDERS, reattest_seconds=REATTEST_DEFAULT_S):
    """Run the pilot with periodic in-process external UTC consensus and storage limits."""
    if not isinstance(storage_limits, StorageLimits):
        raise ValueError("Pilot storage limits are required")
    if adapter.source.environment != "DEMO LIVE":
        raise ValueError("The diagnostic pilot requires a demo account")
    providers = check_providers(providers)
    reattest_seconds = check_reattest_seconds(reattest_seconds)
    LOG.info("utc_providers=%s reattest_s=%s", ",".join(p.url for p in providers), reattest_seconds)
    return _collect(adapter, path, stop, closures=closures, reconcile=reconcile,
                    reference_provider=lambda timer: acquire(timer, providers),
                    reattest_ns=int(reattest_seconds * 1e9), storage_limits=storage_limits)


def collect_synthetic(adapter, path, stop, **kwargs):
    """Run fixture workloads with injected clocks and no external time access."""
    return _collect(adapter, path, stop, **kwargs)


def _collect(adapter, path, stop, *, closures=(), reconcile=False, timer_ns=monotonic_ns,
             clock_attestation=None, reference_provider=None, storage_limits=None,
             reattest_ns=REATTEST_DEFAULT_S * 1_000_000_000):
    journal = None
    attested_ns = None
    clock = ReadClock(adapter.clock, timer_ns)
    previous_clock = None
    commit_reserve = RECOVERY_COMMIT_RESERVE
    deferrals = 0
    pilot = reference_provider is not None
    supervised = isinstance(adapter, SupervisedBatchAdapter)
    operational = supervised and isinstance(adapter.worker, SDKWorker)
    budget = recovery_budget(adapter.poll_seconds) if supervised else 0
    maximum_gap = max(2.0, 1.5 * adapter.poll_seconds)
    last_capture_ns = None
    capture_started_ns = None
    previous_deferred = 0
    startup_probe = False
    if supervised and clock_attestation is None and not pilot:
        raise ValueError("Independent UTC attestation required")
    reconciliation_cursor = 0
    delay = adapter.poll_seconds
    status_due_ns = None

    def storage_ok(*, report=False):
        if storage_limits is None:
            return True
        reason, sizes = storage_limits.inspect(path)
        if reason or report:
            LOG.log(logging.ERROR if reason else logging.INFO, "storage reason=%s %s", reason, sizes)
        return reason is None

    def capture_deadline():
        anchor = capture_started_ns if last_capture_ns is None else last_capture_ns
        limit = max(CAPTURE_STARTUP_GRACE, maximum_gap) if last_capture_ns is None else maximum_gap
        return anchor + int(limit * 1e9)

    def capture_stale(at_ns):
        return capture_started_ns is not None and at_ns >= capture_deadline()

    def observe_utc():
        # Any provider failure is a clock fault: the caller latches the journal.
        try:
            return reference_provider(timer_ns)
        except ClockAnomaly:
            raise
        except Exception:
            raise ClockAnomaly("CLOCK_REFERENCE_UNAVAILABLE") from None

    def safe_stop(reason, now, *, window=None, expected=None):
        LOG.error("collector_stopped reason=%s", reason)
        if journal is not None and not journal.clock_untrusted() and storage_ok():
            journal.append("FAULT", now, {"reason": reason, "window": window},
                           expected=journal.checkpoint() if expected is None else expected)
        return False

    def stop_publication(error, now, *, window=None, expected=None):
        # R51-IQA-01/03: a classified publication stop records a FAULT when the
        # write lock allows it; otherwise it is logged and the collector stops.
        try:
            return safe_stop(str(error), now, window=window, expected=expected)
        except (sqlite3.OperationalError, RuntimeError):
            LOG.exception("publication_fault_not_recorded reason=%s", error)
            return False

    try:
        while not stop.is_set():
            cycle_start = timer_ns()
            report = status_due_ns is None or cycle_start >= status_due_ns
            if not storage_ok(report=report):
                return False
            if report:
                status_due_ns = cycle_start + 60_000_000_000
            attempted = None
            recovery = False
            if journal is not None and journal.clock_untrusted() and not startup_probe:
                stop.wait(min(30.0, delay))
                continue
            try:
                if operational and capture_stale(cycle_start):
                    now, _ = clock.sample()
                    return safe_stop("CAPTURE_STALE", now)
                if pilot and journal is None:
                    observation = observe_utc()
                    clock.sample()

                if pilot and journal is not None:
                    clock.sample()
                    if attested_ns is None:
                        raise ClockAnomaly("CLOCK_ATTESTATION_REQUIRED")
                    if timer_ns() - attested_ns >= reattest_ns:
                        # Due: no BATCH/RECOVERY until fresh external UTC is
                        # accepted. Failure raises a clock fault (latch).
                        observation = observe_utc()
                        now, observed_ns = clock.sample()
                        journal.attest(observation, now, observed_ns, renew=True)
                        clock.reanchor(clock.previous)
                        attested_ns = observed_ns
                        LOG.info("clock_trust=TRUSTED renewal=true")
                if adapter.api is None:
                    if not storage_ok():
                        return False
                    adapter.connect()
                    now, _ = clock.sample()
                    login, server = adapter.account
                    binding = [adapter.source.environment, login, server, asdict(adapter.instrument)]
                    if journal is None:
                        Path(path).touch(mode=0o600, exist_ok=True)
                        with closing(sqlite3.connect(path)) as db:
                            exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='settings'").fetchone()
                            origin_row = db.execute("SELECT value FROM settings").fetchone() if exists else None
                        origin = json.loads(origin_row[0])["origin_ms"] if origin_row else now
                        journal = TickJournal(path, binding, origin, closures, require_attestation=pilot,
                                              busy_timeout=.1 if operational else 5)
                        resumed = origin_row is not None
                        if pilot:
                            if not storage_ok():
                                return False
                            attested = clock.previous
                            journal.attest(observation, now, attested[1])
                            clock.reanchor(attested)
                            attested_ns = attested[1]
                            LOG.info("clock_trust=TRUSTED")
                        elif supervised:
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
                            startup_probe = (not pilot and not supervised and previous_clock is None
                                             and not journal.clock_untrusted())
                            raise ClockAnomaly("CLOCK_REGRESSION")
                        journal.append("RECONNECT", now, None, expected=checkpoint)

                now, sampled = clock.sample()
                if capture_started_ns is None:
                    capture_started_ns = sampled
                checkpoint = journal.checkpoint()
                cursor, _, _, accepted, _ = checkpoint
                if operational and now - cursor >= CURSOR_LAG_STOP_MS:
                    return safe_stop("CAPTURE_CURSOR_LAG_LIMIT", now)
                if operational and now - cursor >= CURSOR_LAG_WARNING_MS:
                    LOG.warning("capture_degraded=cursor_lag lag_ms=%s", now - cursor)
                if now < accepted:
                    raise ClockAnomaly("CLOCK_REGRESSION")
                if accepted and now - accepted > 20 * SECOND and checkpoint[2] <= accepted:
                    journal.append("RECONNECT", now, None, expected=checkpoint)
                    checkpoint = journal.checkpoint()
                start = max(minute(origin), cursor - OVERLAP_MS)
                end = min(cursor + 30 * SECOND, (now // SECOND - 2) * SECOND)
                if end > cursor:
                    attempted = [start, end]
                    if not storage_ok():
                        return False
                    pages = adapter.pages(start, end, timer_ns=timer_ns, read_clock=clock)
                    available, _ = clock.sample()
                    if stop.is_set():
                        return
                    if not storage_ok():
                        return False
                    available, began = clock.sample()
                    if operational and capture_stale(began):
                        return safe_stop("CAPTURE_STALE", available, window=attempted)
                    try:
                        if operational:
                            journal.ingest(pages, available, checkpoint, deadline_ns=capture_deadline(),
                                           timer_ns=timer_ns)
                        else:
                            journal.ingest(pages, available, checkpoint)
                    except (CaptureDeadlineExpired, CaptureAckFailed) as error:
                        staged = isinstance(error, CaptureDeadlineExpired) and not error.committed
                        return stop_publication(error, available, window=attempted if staged else None,
                                                expected=checkpoint if staged else None)
                    committed_ns = timer_ns()
                    if operational and capture_stale(committed_ns):
                        return safe_stop("CAPTURE_ACK_OVERRUN", available)
                    last_capture_ns = committed_ns
                    LOG.debug("journal_commit kind=BATCH elapsed_ns=%s", last_capture_ns - began)
                    newest = journal.db.execute("SELECT max(event_ms) FROM ticks").fetchone()[0]
                    LOG.info("batch_committed cursor_ms=%s processing_ns=%s freshness_ms=%s",
                             end, timer_ns() - began, None if newest is None else available - newest)
                    attempted = None
                now, began_recovery = clock.sample()
                recovery_anchor = cycle_start if operational else began_recovery
                if operational:
                    oldest, overdue, deferred = journal.operational_backlog(now, DEFERRED_STOP)
                    if oldest >= OLDEST_PENDING_WARNING_MS or overdue >= OVERDUE_WARNING_MS or deferred > previous_deferred:
                        LOG.warning("recovery_degraded=backlog oldest_ms=%s overdue_ms=%s deferred=%s growth=%s",
                                    oldest, overdue, deferred, max(0, deferred - previous_deferred))
                    previous_deferred = deferred
                    if oldest >= OLDEST_PENDING_STOP_MS or overdue >= OVERDUE_STOP_MS or deferred >= DEFERRED_STOP:
                        return safe_stop("RECOVERY_BACKLOG_LIMIT", now)
                for slot in range(RECOVERY_CALLS if supervised else 1):
                    interval = journal.next_recovery(now, first=slot == 0)
                    if interval is None:
                        break
                    if not storage_ok():
                        return False
                    checkpoint = journal.checkpoint()
                    remaining = budget - (timer_ns() - recovery_anchor) / 1e9
                    if supervised and remaining < RECOVERY_TIMEOUT + commit_reserve + RECOVERY_SCHEDULING_RESERVE:
                        deferrals += 1
                        LOG.info("recovery_degraded=budget_deferral deferrals=%s remaining_s=%.3f",
                                 deferrals, remaining)
                        if slot == 0:
                            # A single anomalously slow commit cannot suppress
                            # future recovery indefinitely.
                            commit_reserve = max(RECOVERY_COMMIT_RESERVE, commit_reserve / 2)
                        break
                    recovery = True
                    low, high, _ = interval
                    attempted = [low, high]
                    try:
                        limits = {"recovery_timeout": RECOVERY_TIMEOUT} if supervised else {}
                        pages = adapter.pages(low, high, timer_ns=timer_ns, read_clock=clock, **limits)
                        failure = None
                    except ClockAnomaly:
                        raise
                    except AdapterError as error:
                        if str(error) == "SDK_STOPPING":
                            return
                        pages, failure = (), str(error)
                    clock.sample()
                    if stop.is_set():
                        return
                    if not storage_ok():
                        return False
                    now, _ = clock.sample()
                    commit_start = timer_ns()
                    try:
                        if operational and failure is None:
                            journal.recover(interval, pages, now, checkpoint,
                                            deadline_ns=capture_deadline(), timer_ns=timer_ns)
                        else:
                            journal.recover(interval, pages, now, checkpoint, failure=failure)
                    except (CaptureDeadlineExpired, CaptureAckFailed) as error:
                        return stop_publication(error, now)
                    commit_elapsed = timer_ns() - commit_start
                    LOG.debug("journal_commit kind=RECOVERY elapsed_ns=%s", commit_elapsed)
                    commit_reserve = max(RECOVERY_COMMIT_RESERVE, commit_elapsed / 1e9)
                    attempted = None
                    if failure:
                        LOG.warning("recovery_degraded=%s", failure)
                    if operational and failure and adapter.worker.process is None:
                        # A failed shared terminal session has no safe isolated
                        # recovery path. End this capture session before backoff.
                        return safe_stop("RECOVERY_SESSION_LOST", now, window=[low, high])
                    if failure and (not supervised or adapter.api is None or adapter.worker.process is None):
                        raise AdapterError(failure)
                    recovery = False
                startup_probe = False
                if pilot:
                    deferred = journal.db.execute("""
                        SELECT 1 FROM coverage_intervals WHERE recovery_status='DEFERRED'
                        ORDER BY end_ms, start_ms LIMIT 1
                    """).fetchone()
                    if deferred:
                        LOG.warning("recovery_degraded=deferred_backlog")
                if reconcile and (not operational or
                                  timer_ns() - cycle_start < (adapter.poll_seconds - .15) * 1e9):
                    start_ms = journal.next_reconciliation(reconciliation_cursor, now)
                    if start_ms is not None:
                        checkpoint = journal.checkpoint()
                        if not storage_ok():
                            return False
                        limits = {"timeout": .1} if operational else {}
                        status, native = adapter.native_bid_m1(start_ms, **limits)
                        available, _ = clock.sample()
                        if stop.is_set():
                            return
                        if not storage_ok():
                            return False
                        available, _ = clock.sample()
                        journal.append("NATIVE", available,
                                       [start_ms, status, native, adapter.instrument.tick_size / 2],
                                       expected=checkpoint)
                        reconciliation_cursor = start_ms
                    else:
                        reconciliation_cursor = 0
                previous_clock = clock.previous
                delay = adapter.poll_seconds
            except (AdapterError, ValueError) as error:
                if str(error) == "SDK_STOPPING":
                    return
                if operational and not isinstance(error, ClockAnomaly):
                    try:
                        clock.sample()
                    except ClockAnomaly as observed:
                        error = observed
                reason = str(error) if isinstance(error, AdapterError) else "INVALID_BATCH_OR_CLOCK"
                if journal is not None:
                    if not storage_ok():
                        return False
                    cursor = journal.checkpoint()
                    try:
                        failed_at = utc_ms(adapter.clock())
                    except (AttributeError, TypeError, ValueError, OverflowError):
                        failed_at = cursor[3]
                    clock_fault = isinstance(error, ClockAnomaly) or (not operational and isinstance(error, ValueError))
                    if clock_fault and not reason.startswith("CLOCK_"):
                        reason = "CLOCK_OR_BATCH_INVALID"
                    journal.append("FAULT", failed_at, {
                        "reason": reason, "window": attempted, "clock_latch": clock_fault,
                        "global_recovery": recovery and clock_fault,
                        "last_clock_sample": clock.previous if clock_fault else None,
                    }, expected=cursor)
                    if attempted is not None or previous_clock is not None:
                        startup_probe = False
                LOG.warning("batch_retry %s worker_restarts=%s", reason,
                            adapter.worker.restarts if supervised else None)
                if pilot and (journal is None or journal.clock_untrusted()):
                    LOG.error("collector_stopped clock_trust=UNRESOLVED reason=%s", reason)
                    return False
                if operational and (adapter.worker.process is None or isinstance(error, ClockAnomaly)):
                    LOG.error("collector_stopped reason=%s", reason)
                    return False
                if supervised and reason == "SDK_RESTART_EXHAUSTED":
                    LOG.warning("worker_exhausted=true recovery_degraded=true; waiting for rolling cooldown")
                try:
                    adapter.close()
                except AdapterError:
                    LOG.warning("terminal_shutdown_failed")
                if startup_probe:
                    # The legacy diagnostic probe cannot write through the
                    # existing latch. Its samples describe the reconnect only.
                    clock = ReadClock(adapter.clock, timer_ns)
                stop.wait(delay)
                delay = min(30.0, delay * 2)
                continue
            due = cycle_start + int(adapter.poll_seconds * 1e9)
            stop.wait(max(0, due - timer_ns()) / 1e9)
            LOG.debug("poll_schedule late_ns=%s", max(0, timer_ns() - due))
    finally:
        if journal is not None:
            journal.close()
        adapter.close()
        if operational:
            LOG.info("collector_shutdown worker_restarts=%s sdk_failures=%s budget_deferrals=%s",
                     adapter.worker.restarts, dict(adapter.worker.failure_counts), deferrals)


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("mt5-batch")
    capture.add_argument("--db", required=True, type=Path)
    capture.add_argument("--symbol", required=True)
    capture.add_argument("--environment", choices=("DEMO LIVE",), required=True)
    capture.add_argument("--poll-seconds", type=float, default=1.0)
    capture.add_argument("--closures", type=Path, help="Private JSON array of UTC interval endpoint pairs")
    capture.add_argument("--reconcile-bid", action="store_true")
    capture.add_argument("--min-free-mib", required=True, type=int)
    capture.add_argument("--journal-budget-mib", required=True, type=int)
    capture.add_argument("--utc-provider", action="append", dest="utc_providers", metavar="URL",
                         help="HTTPS URL whose HTTP Date is read; repeat for each provider "
                              "(at least two distinct hosts, all must agree). Default: "
                              + ", ".join(p.url for p in DEFAULT_PROVIDERS))
    capture.add_argument("--reattest-seconds", type=int, default=REATTEST_DEFAULT_S,
                         help="Interval between external UTC re-attestations (60-900 s)")
    replay = commands.add_parser("replay")
    replay.add_argument("--db", required=True, type=Path)
    replay.add_argument("--output", required=True, type=Path)
    replay.add_argument("--replace", action="store_true", help="Replace a completed replay artifact")
    sizing = commands.add_parser("sizing", help="Recommend pilot storage limits; offline only")
    measured = sizing.add_mutually_exclusive_group(required=True)
    measured.add_argument("--bytes-per-poll", type=float)
    measured.add_argument("--from-journal", type=Path, help="Measure an existing (stopped) journal")
    sizing.add_argument("--poll-seconds", type=float, default=1.0)
    sizing.add_argument("--hours", required=True, type=float)
    sizing.add_argument("--margin", type=float, default=2.0)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        if args.command == "sizing":
            batches = None
            per_poll = args.bytes_per_poll
            if args.from_journal is not None:
                per_poll, batches = measured_bytes_per_poll(args.from_journal)
            print(json.dumps({**recommend_limits(per_poll, poll_seconds=args.poll_seconds, hours=args.hours,
                                                 margin=args.margin), "measured_batches": batches},
                             sort_keys=True))
        elif args.command == "replay":
            check_replay_space(args.db, private_path(args.output))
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
            limits = StorageLimits(args.min_free_mib * MIB, args.journal_budget_mib * MIB)
            if not 0.1 <= args.poll_seconds <= 10:
                raise ValueError("Invalid polling interval")
            providers = check_providers(
                [Provider.parse(url) for url in args.utc_providers] if args.utc_providers else DEFAULT_PROVIDERS)
            check_reattest_seconds(args.reattest_seconds)
            adapter = SupervisedBatchAdapter(args.symbol, args.environment, args.poll_seconds, stop)
            if collect(adapter, path, stop, closures=closures, reconcile=args.reconcile_bid,
                       storage_limits=limits, providers=providers,
                       reattest_seconds=args.reattest_seconds) is False:
                return 1
    except (AdapterError, OSError, ValueError, TypeError, sqlite3.Error, RuntimeError) as error:
        LOG.error("Batch collector stopped: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
