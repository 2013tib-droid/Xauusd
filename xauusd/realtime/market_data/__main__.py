"""Collect private quote observations or replay them without contacting a provider."""

from argparse import ArgumentParser
from datetime import datetime
import json
import logging
from pathlib import Path
import signal
import sqlite3
from threading import Event

from xauusd.research.market import UTC

from ..adapters import MockMarketDataAdapter
from .feed import Observation, Policy, Source, collect
from .journal import Journal, replay
from .mt5 import MT5SnapshotAdapter


class JsonLog(logging.Formatter):
    def format(self, record):
        return json.dumps({
            "time": datetime.now(UTC).isoformat(), "level": record.levelname,
            "event": record.getMessage(), "outcome": getattr(record, "outcome", None),
            "revision": getattr(record, "revision", None),
        })


def fixture(path):
    mock = MockMarketDataAdapter()
    instrument = mock.connect()
    source = Source(instrument.provider, instrument.symbol, "SYNTHETIC", 1_000_000, "FIXTURE")
    with Journal(path, source, new=True) as journal:
        events = mock.events(Event())
        first = next(events)
        journal.record(Observation("RESTART", first.received_at))
        journal.record(Observation("CONNECTED", first.received_at))
        journal.record(Observation("QUOTE", first.received_at, first.market_at, first.bid, first.ask))
        last = first
        for last in events:
            journal.record(Observation(last.kind, last.received_at, last.market_at, last.bid, last.ask))
        journal.record(Observation("STOPPED", last.received_at))


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser("mt5")
    capture.add_argument("--db", required=True, type=Path)
    capture.add_argument("--symbol", required=True)
    capture.add_argument("--environment", required=True, choices=("DEMO LIVE", "LIVE"))
    capture.add_argument("--poll-seconds", type=float, default=1.0)
    capture.add_argument("--max-spread-usd", type=float, default=1.0)
    offline = commands.add_parser("replay")
    offline.add_argument("--db", required=True, type=Path)
    offline.add_argument("--output", required=True, type=Path)
    synthetic = commands.add_parser("fixture")
    synthetic.add_argument("--db", required=True, type=Path)
    args = parser.parse_args()

    handler = logging.StreamHandler()
    handler.setFormatter(JsonLog())
    logging.getLogger(__package__).addHandler(handler)
    logging.getLogger(__package__).setLevel(logging.INFO)
    try:
        if args.command == "fixture":
            fixture(args.db)
        elif args.command == "replay":
            replay(args.db, args.output)
        else:
            stop = Event()
            for name in (signal.SIGINT, signal.SIGTERM):
                signal.signal(name, lambda *_: stop.set())
            adapter = MT5SnapshotAdapter(args.symbol, args.environment, poll_seconds=args.poll_seconds)
            with Journal(args.db, adapter.source, Policy(max_spread_usd=args.max_spread_usd)) as journal:
                collect(journal, adapter, stop, clock=lambda: datetime.now(UTC))
    except (OSError, ValueError, sqlite3.Error, RuntimeError):
        logging.getLogger(__name__).error("market_data_journal_or_configuration_failure")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
