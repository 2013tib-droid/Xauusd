"""Provider contract and causal quote/candle projection."""

from collections import Counter
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from datetime import datetime
import logging
import math
from threading import Event
from typing import Literal, Protocol

from xauusd.research.market import grid_floor, spread_width, utc

from ..adapters import AdapterError
from ..candles import Minute, aggregate
from ..models import MarketEvent

FRAMES = (1, 5, 15)
EPOCH = datetime.fromisoformat("1970-01-01T00:00:00+00:00")
Environment = Literal["SYNTHETIC", "DEMO LIVE", "LIVE"]
CONTROL = {"RESTART", "CONNECTING", "CONNECTED", "DISCONNECTED", "HEARTBEAT", "STOPPED", "FAULT"}


@dataclass(frozen=True)
class Source:
    provider: str
    symbol: str
    environment: Environment
    timestamp_unit_us: int
    coverage: Literal["SNAPSHOT", "EVENT_STREAM", "FIXTURE"]

    def __post_init__(self):
        if (not all(isinstance(value, str) and 0 < len(value) <= 128 and value.isprintable()
                    for value in (self.provider, self.symbol))
                or self.environment not in ("SYNTHETIC", "DEMO LIVE", "LIVE")
                or self.coverage not in ("SNAPSHOT", "EVENT_STREAM", "FIXTURE")
                or (self.environment == "SYNTHETIC") != (self.coverage == "FIXTURE")
                or type(self.timestamp_unit_us) is not int
                or self.timestamp_unit_us not in (1, 1000, 1_000_000)):
            raise ValueError("Invalid feed source")


@dataclass(frozen=True)
class Policy:
    max_spread_usd: float = 1.0
    max_age_seconds: int = 5
    max_gap_seconds: int = 20

    def __post_init__(self):
        if (not isinstance(self.max_spread_usd, (int, float))
                or isinstance(self.max_spread_usd, bool)
                or not math.isfinite(self.max_spread_usd) or self.max_spread_usd <= 0
                or type(self.max_age_seconds) is not int or type(self.max_gap_seconds) is not int
                or not 0 < self.max_age_seconds < self.max_gap_seconds < 60):
            raise ValueError("Invalid feed policy")

    def stale(self, now, quote):
        return (now - quote.market_at).total_seconds() >= self.max_age_seconds


@dataclass(frozen=True)
class Observation:
    kind: str
    received_at: datetime
    market_at: datetime | None = None
    bid: float | None = None
    ask: float | None = None
    sequence: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "received_at", utc(self.received_at))
        if self.kind not in CONTROL | {"QUOTE", "CLOCK_SKEW"}:
            raise ValueError("Unknown observation kind")
        fields = (self.market_at, self.bid, self.ask, self.sequence)
        if self.kind == "QUOTE":
            object.__setattr__(self, "market_at", utc(self.market_at))
            if (not all(isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n)
                        for n in (self.bid, self.ask))
                    or self.sequence is not None and (
                        not isinstance(self.sequence, str) or not 0 < len(self.sequence) <= 128)):
                raise ValueError("Invalid quote observation")
        elif any(value is not None for value in fields):
            raise ValueError("Unexpected control fields")

    @classmethod
    def from_record(cls, row):
        for name in ("received_at", "market_at"):
            if row[name] is not None:
                row[name] = datetime.fromisoformat(row[name])
        return cls(**row)


class QuoteAdapter(Protocol):
    source: Source

    def connect(self) -> Source: ...
    def observations(self, stop: Event) -> Iterator[Observation]: ...
    def close(self) -> None: ...


class Projection:
    def __init__(self, source, policy):
        self.source, self.policy = source, policy
        self.connection = "STOPPED"
        self.reason = "NO_QUOTE"
        self.observed_at = self.high_water = self.quote = None
        self.counts = Counter()
        self._discard()

    def _discard(self):
        self.bucket = self.minute = None
        self.partitions = {size: [] for size in FRAMES[1:]}

    def interrupt(self, reason):
        self.quote = None
        self._discard()
        self.reason = reason

    def apply(self, event, prior_fingerprint):
        now = event.received_at
        if self.observed_at is not None and now < self.observed_at:
            self.interrupt("CLOCK_SKEW")
            # Connection transitions still take effect during a backward jump.
            if event.kind in {"RESTART", "CONNECTING", "DISCONNECTED", "STOPPED"}:
                self.connection = "STOPPED" if event.kind == "RESTART" else event.kind
            return "CLOCK_SKEW", None, []
        self.observed_at = now
        if event.kind != "QUOTE":
            if event.kind == "HEARTBEAT":
                if self.quote and self.policy.stale(now, self.quote):
                    self.interrupt("STALE_QUOTE")
                    return self.reason, None, []
            else:
                if event.kind not in {"FAULT", "CLOCK_SKEW"}:
                    self.connection = "STOPPED" if event.kind == "RESTART" else event.kind
                self.interrupt(event.kind)
            return event.kind, None, []

        failure = self._check(event)
        if failure:
            self.interrupt(failure)
            return failure, None, []
        quote = MarketEvent("QUOTE", now, self.source.provider, self.source.symbol,
                            event.market_at, event.bid, event.ask, event.sequence)
        fingerprint = prior_fingerprint(quote.key)
        if fingerprint is not None:
            if fingerprint != quote.fingerprint:
                self.interrupt("SEQUENCE_CONFLICT")
                return self.reason, None, []
            if self.quote and self.policy.stale(now, self.quote):
                self.interrupt("STALE_QUOTE")
            return "DUPLICATE", None, []
        if self.policy.stale(now, quote):
            self.interrupt("STALE_QUOTE")
            return self.reason, None, []
        if self.high_water and quote.market_at < self.high_water:
            self.interrupt("OUT_OF_ORDER")
            return self.reason, None, []

        outcome = "ACCEPTED"
        if ((self.high_water and
             (quote.market_at - self.high_water).total_seconds() >= self.policy.max_gap_seconds)
                or (self.quote and
                    (now - self.quote.received_at).total_seconds() >= self.policy.max_gap_seconds)):
            self.interrupt("QUOTE_GAP")
            outcome = "QUOTE_GAP"
        self.reason = outcome
        closed = self._collect(quote)
        self.quote = quote
        self.high_water = quote.market_at
        return outcome, quote, closed

    def _check(self, event):
        if self.connection != "CONNECTED":
            return "NOT_CONNECTED"
        if event.market_at > event.received_at:
            return "CLOCK_SKEW"
        if (event.market_at <= EPOCH
                or event.market_at.microsecond % self.source.timestamp_unit_us):
            return "TIMESTAMP_PRECISION"
        if event.bid <= 0 or event.ask < event.bid:
            return "INVALID_SPREAD"
        if spread_width(event.bid, event.ask) > self.policy.max_spread_usd:
            return "ABNORMAL_SPREAD"
        return None

    def _collect(self, quote):
        bucket = grid_floor(quote.market_at, 1)
        closed = []
        if self.bucket is None:
            # Require an observed transition into the bucket after startup or a fault.
            self.bucket = bucket
            return closed
        if bucket > self.bucket:
            if self.minute is not None:
                bar = self.minute.candle(self.bucket, quote.received_at)
                closed.append((1, bar))
                for size, partition in self.partitions.items():
                    if self.bucket == grid_floor(self.bucket, size):
                        partition.clear()
                    partition.append(bar)
                    if bar.closes_at == grid_floor(bar.closes_at, size):
                        if len(partition) == size:
                            closed.append((size, aggregate(partition, quote.received_at)))
                        partition.clear()
            self.bucket, self.minute = bucket, Minute()
        if self.minute is not None:
            self.minute.add(quote)
        return closed

    def status(self):
        return {
            "connection": self.connection,
            "reason": self.reason,
            "observed_at": self.observed_at,
            "quote": asdict(self.quote) if self.quote else None,
            "counts": dict(self.counts),
        }


def collect(journal, adapter: QuoteAdapter, stop, *, clock, wait=None):
    """Retry transport interruptions, preserving the receipt order in the journal."""
    wait = stop.wait if wait is None else wait
    delay = 1
    journal.record(Observation("RESTART", clock()))
    try:
        while not stop.is_set():
            journal.record(Observation("CONNECTING", clock()))
            try:
                if adapter.connect() != journal.source:
                    raise AdapterError("SOURCE_MISMATCH")
                journal.record(Observation("CONNECTED", clock()))
                for event in adapter.observations(stop):
                    if stop.is_set():
                        break
                    if journal.record(event) == "ACCEPTED":
                        delay = 1
            except AdapterError as error:
                reason = str(error)
                known = {
                    "MT5_DEPENDENCY_UNAVAILABLE", "MT5_INITIALIZE_FAILED", "MT5_SYMBOL_UNAVAILABLE",
                    "MT5_UNSUPPORTED_INSTRUMENT", "MT5_INVALID_SPECIFICATION",
                    "MT5_TERMINAL_DISCONNECTED", "MT5_ACCOUNT_MODE_MISMATCH",
                    "MT5_ACCOUNT_CHANGED", "MT5_PYTHON_TRADING_ENABLED", "MT5_READ_FAILED",
                    "MT5_QUOTE_UNAVAILABLE", "SOURCE_MISMATCH",
                }
                logging.getLogger(__name__).warning("transport_failure", extra={
                    "outcome": reason if reason in known else "TRANSPORT_ERROR",
                })
            finally:
                try:
                    adapter.close()
                except AdapterError:
                    pass
            if not stop.is_set():
                journal.record(Observation("DISCONNECTED", clock()))
                wait(delay)
                delay = min(30, delay * 2)
    finally:
        journal.record(Observation("STOPPED", clock()))
