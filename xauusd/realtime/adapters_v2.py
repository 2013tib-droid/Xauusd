"""Normalize the generated mock feed and replay committed v2 input events."""

from xauusd.research.market import grid_floor, utc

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


def append_collector_minute(journal, completeness, receipt, quotes, *, received_at):
    """Pass an acknowledged synthetic minute through the actual v2 writer.

    Quotes must be buffered until completeness is established. Receipt failures
    permanently stop this adapter generation and invalidate the journal's entries.
    """
    from .market_data.v2_handoff import CompletenessError
    from .execution_v2 import ProcessorV2
    from .models import MarketEvent

    if not isinstance(journal.processor, ProcessorV2):
        raise ValueError("collector minute requires the synthetic v2 writer")
    instrument = journal.processor.instrument
    received_at = utc(received_at)
    previous = journal.processor.clock or received_at
    try:
        close = completeness.accept(receipt)
        quotes = tuple(quotes)
        if (received_at < close or (journal.processor.clock and received_at < previous)
                or tuple(quote.market_at for quote in quotes) != receipt.event_times
                or any(quote.kind != "QUOTE" or quote.sequence != str(seq)
                       or quote.provider != instrument.provider or quote.symbol != instrument.symbol
                       or quote.received_at > received_at
                       for quote, seq in zip(quotes, receipt.sequences))):
            raise CompletenessError("COLLECTOR_QUOTE_EVIDENCE_MISMATCH")
    except (CompletenessError, AttributeError, TypeError, ValueError) as error:
        completeness.stopped = True
        reason = str(error) if isinstance(error, CompletenessError) else "COMPLETENESS_UNVERIFIED"
        at = max(received_at, previous)
        journal.append(MarketEvent("FAULT", at, instrument.provider, instrument.symbol, reason=reason))
        return False
    for quote in quotes:
        journal.append(quote)
    journal.append(event_for(instrument, "HEARTBEAT", received_at))
    return True
