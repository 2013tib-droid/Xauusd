"""Normalize the generated mock feed and replay committed v2 input events."""

from xauusd.research.market import grid_floor

from .adapters import MockMarketDataAdapter, event_for


class WatermarkedMockAdapter(MockMarketDataAdapter):
    """The generated mock exhausts all prices in a minute before its next open."""

    def events(self, stop):
        previous = None
        for event in super().events(stop):
            if event.kind == "QUOTE":
                minute = grid_floor(event.market_at, 1)
                if previous is not None and minute > previous:
                    yield event_for(self.instrument, "HEARTBEAT", event.received_at)
                previous = minute
            yield event


def replay_synthetic(journal, events):
    """Consume ordered fixture events via the same append path as realtime ingestion."""
    instrument = journal.processor.instrument
    if not instrument.synthetic:
        raise ValueError("offline execution v2 replay requires synthetic events")
    for index, event in enumerate(events):
        if index == 0 and event.kind == "QUOTE":
            journal.append(event_for(instrument, "CONNECTED", event.received_at))
        journal.append(event)
