"""Measure SQLite storage and full deterministic recovery on generated quotes."""

from itertools import islice
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

from xauusd.realtime.__main__ import processor_factory
from xauusd.realtime.adapters import MockMarketDataAdapter, event_for
from xauusd.realtime.storage import Journal


def measure(path, make, events):
    started = perf_counter()
    with Journal(path, make) as journal:
        for event in events:
            journal.append(event)
        count = journal.offset
        candles = journal.connection.execute("SELECT COUNT(*) FROM candles").fetchone()[0]
        signals = journal.connection.execute("SELECT COUNT(*) FROM signals").fetchone()[0]
        wal_bytes = path.with_name(path.name + "-wal").stat().st_size
    ingest_seconds = perf_counter() - started
    recovery_times = []
    for _ in range(3):
        started = perf_counter()
        with Journal(path, make) as recovered:
            assert recovered.offset == count == len(events)
        recovery_times.append(perf_counter() - started)
    return {
        "events": count, "candles": candles, "signals": signals, "database_bytes": path.stat().st_size,
        "wal_bytes_before_writer_close": wal_bytes, "ingest_seconds": round(ingest_seconds, 6),
        "recovery_seconds": [round(sample, 6) for sample in recovery_times],
        "median_recovery_seconds": round(median(recovery_times), 6),
    }


def main():
    adapter = MockMarketDataAdapter()
    source = adapter.connect()
    quotes = list(adapter.events(Event()))
    events = [event_for(source, "CONNECTED", quotes[0].received_at), *quotes]
    make = processor_factory(source, synthetic=True)
    with TemporaryDirectory(prefix="phase-05a-iqa-") as directory:
        results = [
            measure(Path(directory) / f"fixture-{size}.db", make, list(islice(events, size)))
            for size in (128, 2048, len(events))
        ]
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
