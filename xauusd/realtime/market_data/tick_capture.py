"""Run the read-only MT5 batch collector independently of the dashboard and execution."""

from argparse import ArgumentParser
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
from .batch import MT5TickBatchAdapter, SECOND, utc_ms
from .tick_journal import TickJournal, minute, private_path, replay_ticks

LOG = logging.getLogger(__name__)


def collect(adapter, path, stop, *, closures=(), reconcile=False, timer_ns=monotonic_ns):
    journal = None
    previous_clock = None
    reconciliation_cursor = 0
    delay = adapter.poll_seconds
    try:
        while not stop.is_set():
            attempted = None
            try:
                if adapter.api is None:
                    adapter.connect()
                    now = utc_ms(adapter.clock())
                    login, server = adapter.account
                    binding = [adapter.source.environment, login, server, asdict(adapter.instrument)]
                    if journal is None:
                        with sqlite3.connect(path) as db:
                            exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='settings'").fetchone()
                            origin_row = db.execute("SELECT value FROM settings").fetchone() if exists else None
                        origin = json.loads(origin_row[0])["origin_ms"] if origin_row else now
                        journal = TickJournal(path, binding, origin, closures)
                        resumed = origin_row is not None
                    else:
                        resumed = True
                    if resumed:
                        journal.append("RECONNECT", now, None, expected=journal.checkpoint())

                now, elapsed = utc_ms(adapter.clock()), timer_ns()
                if previous_clock is not None:
                    prior_ms, prior_ns = previous_clock
                    if abs((now - prior_ms) * 1_000_000 - (elapsed - prior_ns)) > 2_000_000_000:
                        raise AdapterError("CLOCK_SKEW")
                previous_clock = now, elapsed
                checkpoint = journal.checkpoint()
                cursor, _, _, accepted, _ = checkpoint
                if now < accepted:
                    raise AdapterError("CLOCK_REGRESSION")
                if accepted and now - accepted > 20 * SECOND and checkpoint[2] <= accepted:
                    journal.append("RECONNECT", now, None, expected=checkpoint)
                    checkpoint = journal.checkpoint()
                start = max(minute(origin), cursor - 15 * SECOND)
                end = min(cursor + 30 * SECOND, (now // SECOND - 2) * SECOND)
                if end > cursor:
                    attempted = [start, end]
                    pages = adapter.pages(start, end, timer_ns=timer_ns)
                    began = timer_ns()
                    available = utc_ms(adapter.clock())
                    journal.ingest(pages, available, checkpoint)
                    newest = journal.db.execute("SELECT max(event_ms) FROM ticks").fetchone()[0]
                    LOG.info("batch_committed cursor_ms=%s processing_ns=%s freshness_ms=%s",
                             end, timer_ns() - began, None if newest is None else available - newest)
                if reconcile:
                    start_ms = journal.next_reconciliation(reconciliation_cursor, now)
                    if start_ms is not None:
                        checkpoint = journal.checkpoint()
                        status, native = adapter.native_bid_m1(start_ms)
                        journal.append("NATIVE", utc_ms(adapter.clock()),
                                       [start_ms, status, native, adapter.instrument.tick_size / 2],
                                       expected=checkpoint)
                        reconciliation_cursor = start_ms
                    else:
                        reconciliation_cursor = 0
                delay = adapter.poll_seconds
            except (AdapterError, ValueError) as error:
                reason = str(error) if isinstance(error, AdapterError) else "INVALID_BATCH_OR_CLOCK"
                if journal is not None:
                    cursor = journal.checkpoint()
                    try:
                        failed_at = utc_ms(adapter.clock())
                    except ValueError:
                        failed_at = cursor[3]
                    journal.append("FAULT", failed_at, {"reason": reason, "window": attempted}, expected=cursor)
                LOG.warning("batch_retry %s", reason)
                try:
                    adapter.close()
                except AdapterError:
                    LOG.warning("terminal_shutdown_failed")
                previous_clock = None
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
    replay = commands.add_parser("replay")
    replay.add_argument("--db", required=True, type=Path)
    replay.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        if args.command == "replay":
            replay_ticks(args.db, args.output)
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
            adapter = MT5TickBatchAdapter(args.symbol, args.environment, poll_seconds=args.poll_seconds)
            collect(adapter, path, stop, closures=closures, reconcile=args.reconcile_bid)
    except (OSError, ValueError, TypeError, sqlite3.Error, RuntimeError):
        LOG.error("Batch journal or collector configuration failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
