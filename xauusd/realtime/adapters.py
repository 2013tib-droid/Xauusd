"""Transport contracts and deterministic synthetic adapters."""

from collections.abc import Iterator
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
from threading import Event
from typing import Protocol

from xauusd.research.market import UTC, utc
from xauusd.research.synthetic import fixtures

from .gates import CalendarSnapshot, Coverage, NewsSnapshot
from .models import Instrument, MarketEvent


class AdapterError(RuntimeError):
    """Fixed operational error code without provider error text or secrets."""


@dataclass(frozen=True)
class WarmupRequest:
    start: datetime
    end: datetime
    purpose: str = "SYNTHETIC_FIXTURE"

    def __post_init__(self):
        object.__setattr__(self, "start", utc(self.start))
        object.__setattr__(self, "end", utc(self.end))
        if self.purpose != "SYNTHETIC_FIXTURE" or self.start >= self.end:
            raise ValueError("only bounded synthetic warmup requests are supported")


class MarketDataAdapter(Protocol):
    def connect(self) -> Instrument: ...
    def events(self, stop: Event) -> Iterator[MarketEvent]: ...
    def historical_warmup(self, request: WarmupRequest) -> tuple[MarketEvent, ...]: ...
    def close(self) -> None: ...


def synthetic_instrument(provider):
    return Instrument(provider, "XAUUSD", 100.0, 0.01, 0.01, 0.01, 100.0, "USD", True, True)


def synthetic_gates():
    coverage = Coverage(datetime(2026, 3, 25, tzinfo=UTC), datetime(2026, 4, 2, tzinfo=UTC),
                        datetime(2026, 3, 25, tzinfo=UTC))
    return CalendarSnapshot("GENERATED_SESSION_V1", coverage), NewsSnapshot("GENERATED_CLEAR_V1", coverage)


def event_for(instrument, kind, received_at, **fields):
    return MarketEvent(kind, received_at, instrument.provider, instrument.symbol, **fields)


def ticks_from_research_bars(instrument, bars):
    """Represent each generated research candle by tradable synthetic quote pairs."""
    minute = timedelta(minutes=1)
    last = None
    for bar in bars:
        stamp = bar.opens_at
        while stamp < bar.closes_at:
            # Reproduce the parent OHLC with extra in-range quotes for freshness.
            pairs = [(bar.bid.open, bar.ask.open), (bar.bid.high, bar.ask.high),
                     (bar.bid.low, bar.ask.low), (bar.bid.close, bar.ask.close)]
            for seconds, (bid, ask) in zip((0, 15, 30, 45), pairs):
                last = stamp + timedelta(seconds=seconds)
                yield event_for(instrument, "QUOTE", last, market_at=last, bid=bid, ask=ask)
            stamp += minute
    if last is not None:
        yield event_for(instrument, "HEARTBEAT", last + timedelta(seconds=15))


class MockMarketDataAdapter:
    def __init__(self, scenario="bullish_reclaim", timeframe=5):
        self.instrument = synthetic_instrument("MOCK_V1")
        self.scenario, self.timeframe = scenario, timeframe

    def connect(self):
        return self.instrument

    def events(self, stop):
        for event in ticks_from_research_bars(self.instrument, fixtures(self.scenario, self.timeframe)):
            if stop.is_set():
                break
            yield event

    def historical_warmup(self, request):
        if type(request) is not WarmupRequest:
            raise TypeError("synthetic warmup request required")
        return tuple(event for event in self.events(Event())
                     if event.kind == "QUOTE" and request.start <= event.market_at < request.end
                     and event.received_at < request.end)

    def close(self):
        pass


class RecordedSyntheticAdapter:
    """Read explicitly generated fixture records in their original arrival order."""

    def __init__(self, recording):
        document = json.loads(recording)
        if set(document) != {"format", "data_class", "events"} or (
                document["format"], document["data_class"]) != ("1.0.0", "GENERATED_SYNTHETIC_FIXTURE"):
            raise ValueError("unrecognized synthetic recording")
        self.instrument = synthetic_instrument("RECORDED_SYNTHETIC_V1")
        self.recording = tuple(MarketEvent.from_payload({
            **row, "provider": self.instrument.provider, "symbol": self.instrument.symbol,
        }) for row in document["events"])

    def connect(self):
        return self.instrument

    def events(self, stop):
        for event in self.recording:
            if stop.is_set():
                break
            yield event

    def historical_warmup(self, request):
        if type(request) is not WarmupRequest:
            raise TypeError("synthetic warmup request required")
        return tuple(event for event in self.recording
                     if event.kind == "QUOTE" and request.start <= event.market_at < request.end
                     and event.received_at < request.end)

    def close(self):
        pass


def run_transport(journal, adapter, stop, *, clock=lambda: datetime.now(UTC), wait=None):
    """Run a transport with explicit connection events and capped retry intervals."""
    wait = stop.wait if wait is None else wait
    instrument, policy = journal.processor.instrument, journal.processor.policy
    delay = policy.retry_base_seconds

    def control(kind, reason=None):
        journal.append(event_for(instrument, kind, clock(), reason=reason))

    try:
        while not stop.is_set():
            control("CONNECTING")
            try:
                if adapter.connect() != instrument:
                    raise AdapterError("INSTRUMENT_SPEC_CHANGED")
                control("CONNECTED")
                for event in adapter.events(stop):
                    if stop.is_set():
                        break
                    applied = journal.append(event)
                    if journal.processor.connection == "DISCONNECTED":
                        raise AdapterError("TRANSPORT_HEARTBEAT_TIMEOUT")
                    if (applied and journal.processor.quote is event
                            and journal.processor.circuit_until is None):
                        delay = policy.retry_base_seconds
                break
            except AdapterError as error:
                if journal.processor.connection != "DISCONNECTED":
                    control("DISCONNECTED", str(error))
            finally:
                with suppress(AdapterError):
                    adapter.close()
            if not stop.is_set():
                wait(delay)
                delay = min(delay * 2, policy.retry_cap_seconds)
    finally:
        control("STOPPED")
