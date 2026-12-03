"""Run a synthetic replay, read-only API, or opt-in MT5 candidate transport."""

from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path
import signal
from threading import Event

from xauusd.research.market import UTC

from .adapters import (AdapterError, MockMarketDataAdapter, RecordedSyntheticAdapter,
                       event_for, run_transport, synthetic_gates)
from .gates import CalendarSnapshot, NewsSnapshot
from .models import approved_config, load_policy
from .processor import Processor
from .storage import Journal

RECORDING = Path(__file__).resolve().parents[2] / "examples/phase_05a/synthetic-events.v1.json"


def processor_factory(instrument, *, synthetic):
    calendar, news = synthetic_gates() if synthetic else (
        CalendarSnapshot("UNCONFIGURED"), NewsSnapshot("UNCONFIGURED"),
    )
    policy, strategy = load_policy(), approved_config()
    return lambda: Processor(instrument, policy, strategy, calendar, news)


def stop_event():
    stop = Event()

    def stop_requested(*_):
        stop.set()

    signal.signal(signal.SIGINT, stop_requested)
    signal.signal(signal.SIGTERM, stop_requested)
    return stop


def replay(database, source):
    adapter = (MockMarketDataAdapter() if source == "mock" else
               RecordedSyntheticAdapter(RECORDING.read_text(encoding="utf-8")))
    instrument, stop = adapter.connect(), stop_event()
    try:
        with Journal(database, processor_factory(instrument, synthetic=True)) as journal:
            for index, event in enumerate(adapter.events(stop)):
                if index == 0 and event.kind == "QUOTE":
                    journal.append(event_for(instrument, "CONNECTED", event.received_at))
                journal.append(event)
            if stop.is_set() and journal.processor.clock:
                journal.append(event_for(instrument, "STOPPED", journal.processor.clock))
            print(f"{journal.offset} committed events · {journal.processor.config_hash}")
    finally:
        adapter.close()


def mt5_ingest(database, symbol):
    from .mt5 import MT5ReadOnlyAdapter

    adapter = MT5ReadOnlyAdapter(symbol)
    try:
        instrument = adapter.connect()
    finally:
        adapter.close()
    with Journal(database, processor_factory(instrument, synthetic=False)) as journal:
        run_transport(journal, adapter, stop_event())


def main():
    parser = ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    replay_parser = subcommands.add_parser("replay")
    replay_parser.add_argument("--db", type=Path, required=True)
    replay_parser.add_argument("--source", choices=("mock", "recorded"), default="mock")
    serve_parser = subcommands.add_parser("serve")
    serve_parser.add_argument("--db", type=Path, required=True)
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=3000, metavar="PORT")
    mt5_parser = subcommands.add_parser("mt5")
    mt5_parser.add_argument("--db", type=Path, required=True)
    mt5_parser.add_argument("--symbol", required=True)
    args = parser.parse_args()
    if args.command == "replay":
        replay(args.db, args.source)
    elif args.command == "mt5":
        try:
            mt5_ingest(args.db, args.symbol)
        except AdapterError as error:
            parser.exit(1, f"{error}\n")
    else:
        import uvicorn

        from .api import create_app

        if not 1 <= args.port <= 65535:
            parser.error("--port must be between 1 and 65535")
        if not args.db.is_file():
            parser.error("--db must be an existing journal")
        uvicorn.run(create_app(args.db, clock=lambda: datetime.now(UTC)), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
