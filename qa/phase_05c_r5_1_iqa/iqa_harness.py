"""Independent R5.1 audit harness. Synthetic only: no broker, no network.

Fixtures here are written for this audit and do not import the candidate's
own test helpers. Time is injected through a scripted ``timer_ns`` that can
jump to an exact nanosecond on a chosen call. The journal calls its timer at
four check points per foreground BATCH, in this order:

    0  before BEGIN IMMEDIATE
    1  after the write lock is held
    2  after staging and the pending marker, before COMMIT
    3  after COMMIT returns, before the acknowledgement

A SQLITE_BUSY on BEGIN adds one extra call between 0 and 1.
"""

from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import sqlite3

from xauusd.realtime.market_data.batch import Page, Tick
from xauusd.realtime.market_data.sdk_worker import SDKWorker, SupervisedBatchAdapter

START = 1_900_000_020_000 - (1_900_000_020_000 % 60_000)  # minute aligned
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
VIEWS = ("tick_timing", "candle_quality", "batch_health", "unverified_coverage_ranges")
TABLES = ("state", "inputs", "ticks", "candles", "quality", "corrections",
          "coverage_reads", "coverage_intervals", "capture_publication_pending")


@dataclass(frozen=True)
class Spec:
    symbol: str = "XAUUSD"
    tick_size: float = 0.01


BINDING = ["DEMO LIVE", 7001, "iqa-audit", asdict(Spec())]


def tick(ms, bid=2400.10, ask=2400.30):
    return Tick(ms, bid, ask, 0.0, 0, 6, 0.0)


def page(low, high, received, *, every_ms=250):
    ticks = tuple((tick(ms, 2400 + (ms % 7000) / 1000), 1) for ms in range(low, high, every_ms))
    return Page(low, high, received, 0, ticks)


def batch(low, high, *, lag_ms=2000):
    """One-second leaves with ticks, received ``lag_ms`` after the range end."""
    pages = tuple(page(t, t + 1000, high + lag_ms) for t in range(low, high, 1000))
    return pages, high + lag_ms


class Script:
    """Monotonic timer that jumps on a given call index (0-based)."""

    def __init__(self, base_ns, jumps=None, hooks=None):
        self.now = base_ns
        self.calls = 0
        self.jumps = dict(jumps or {})
        self.hooks = dict(hooks or {})

    def __call__(self):
        index = self.calls
        self.calls += 1
        if index in self.jumps:
            self.now = max(self.now, self.jumps[index])
        if index in self.hooks:
            self.hooks[index]()
        return self.now


def rows(path, sql, args=()):
    with closing(sqlite3.connect(path)) as db:
        return db.execute(sql, args).fetchall()


def snapshot(path):
    with closing(sqlite3.connect(path)) as db:
        return {t: db.execute(f"SELECT * FROM {t} ORDER BY 1").fetchall() for t in TABLES}


def views(path):
    with closing(sqlite3.connect(path)) as db:
        return {v: db.execute(f"SELECT * FROM {v}").fetchall() for v in VIEWS}


def bounds(path):
    return rows(path, "SELECT cursor_ms, sealed_ms FROM state")[0]


def pending(path):
    return rows(path, "SELECT input_id FROM capture_publication_pending")


def faults(path):
    return [r[0] for r in rows(path, "SELECT json_extract(payload,'$.reason') FROM inputs "
                                     "WHERE kind='FAULT' ORDER BY id")]


# --- Collector-level virtual time -------------------------------------------

class Clock:
    """Wall and monotonic time move together unless deliberately split."""

    def __init__(self, wall_ms):
        self.wall_ms, self.mono_ns = wall_ms, 5 * 10**12

    def wall(self):
        return EPOCH + timedelta(milliseconds=self.wall_ms)

    def timer(self):
        return self.mono_ns

    def advance(self, seconds):
        self.wall_ms += round(seconds * 1000)
        self.mono_ns += round(seconds * 1e9)


class Stop:
    def __init__(self, clock, polls):
        self.clock, self.remaining = clock, polls

    def is_set(self):
        return self.remaining <= 0

    def wait(self, seconds):
        self.remaining -= 1
        self.clock.advance(seconds)


class Feed(SupervisedBatchAdapter):
    """Supervised, operational code path; reads are answered in-process."""

    def __init__(self, clock, stop):
        self.clock_source = clock
        self.poll_seconds = 1.0
        self.capture_timeout = 0.75
        self.source = type("Source", (), {"environment": "DEMO LIVE", "symbol": "XAUUSD"})()
        # A real SDKWorker instance selects the operational path; it is never started.
        self.worker = SDKWorker(stop, object)
        self.worker.process = object()
        self.api = None
        self.account = (7001, "iqa-audit")
        self.instrument = Spec()
        self.on_foreground = None
        self.foreground = 0

    def clock(self):
        return self.clock_source.wall()

    def connect(self):
        self.api = True

    def close(self):
        self.api = None

    def pages(self, low, high, *, timer_ns, read_clock, recovery_timeout=None):
        read_clock.sample()
        if recovery_timeout is None:
            self.foreground += 1
            if self.on_foreground:
                self.on_foreground(self.foreground)
        received, _ = read_clock.sample()
        return tuple(page(t, t + 1000, received) for t in range(low, high, 1000))


def attestation(clock):
    return clock.wall_ms, clock.mono_ns, {"source": "iqa synthetic reference"}
