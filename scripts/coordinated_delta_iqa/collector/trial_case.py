"""Empirical Linux synthetic trial, invoked explicitly by the stress protocol."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
import sqlite3
from threading import Event, Timer
import time

from xauusd.realtime.market_data import tick_journal as storage
from xauusd.realtime.market_data.batch import Page, utc_ms
from xauusd.realtime.market_data.sdk_worker import SupervisedBatchAdapter
from xauusd.realtime.market_data.tick_capture import collect_synthetic as collect

from dataclasses import asdict, dataclass


@dataclass
class Instrument:
    symbol: str = "XAUUSD"
    tick_size: float = 0.01


BINDING = ["DEMO LIVE", 42, "iqa", asdict(Instrument())]


class LatencySDK:
    def __init__(self, *args):
        self.account = (42, "iqa")
        self.instrument = Instrument()
        self.latency = float(os.environ.get("IQA_RECOVERY_LATENCY", "0"))

    def connect(self):
        pass

    def pages(self, low, high, *, max_calls, timer_ns):
        if max_calls == 4:
            time.sleep(self.latency)
        now = utc_ms(datetime.now(timezone.utc))
        return (Page(low, high, now, 0, ()),)

    def close(self):
        pass


def _recovery_backlog(path):
    now = utc_ms(datetime.now(timezone.utc)) // 60_000 * 60_000
    origin = now - 600_000
    with closing(storage.TickJournal(path, BINDING, origin)) as journal:
        for i in range(400):
            low = origin + i * 1000
            journal.ingest((Page(low, low + 1000, low + 1000, 0, ()),), low + 1000, journal.checkpoint())


def test_recovery_session_timing(tmp_path, monkeypatch):
    # 130 ms SDK reads (below the 150 ms per-call deadline) and 30 ms journal
    # commits (synchronous=FULL on an ordinary disk) leave 0.6 - 3 * 0.16 =
    # 0.12 s for the fourth slot, which is issued anyway with a 120 ms deadline.
    monkeypatch.setenv("IQA_RECOVERY_LATENCY", "0.13")
    path = tmp_path / "j.db"
    _recovery_backlog(path)
    original = storage.TickJournal.append

    def fsync_latency(self, kind, *args, **kwargs):
        result = original(self, kind, *args, **kwargs)
        if kind == "RECOVERY":
            time.sleep(0.03)
        return result
    monkeypatch.setattr(storage.TickJournal, "append", fsync_latency)
    stop = Event()
    timer = Timer(25, stop.set)
    timer.start()
    adapter = SupervisedBatchAdapter("XAUUSD", "DEMO LIVE", 1.0, stop, factory=LatencySDK)
    reference = utc_ms(datetime.now(timezone.utc))
    try:
        result = collect(adapter, path, stop, clock_attestation=(
            reference, time.monotonic_ns(), {"source": "iqa", "reference_ms": reference}))
    finally:
        timer.cancel()
    with closing(sqlite3.connect(path)) as db:
        failures = [json.loads(p)["failure"] for (p,) in db.execute(
            "SELECT payload FROM inputs WHERE kind='RECOVERY'")]
    assert result is not False, f"collector stopped during timing trial: {failures}"
    assert "SDK_TIMEOUT" not in failures
