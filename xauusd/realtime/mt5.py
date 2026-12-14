"""Opt-in MT5 snapshot transport, using read APIs on an existing terminal."""

from datetime import datetime
from importlib import import_module
import math

from xauusd.research.market import UTC

from .adapters import AdapterError, event_for
from .models import Instrument


class MT5ReadOnlyAdapter:
    def __init__(self, symbol, *, poll_seconds=1.0, clock=lambda: datetime.now(UTC)):
        if not isinstance(symbol, str) or not symbol.strip():
            raise ValueError("specify the exact symbol shown by the existing terminal")
        if not math.isfinite(poll_seconds) or not 0.1 <= poll_seconds <= 10:
            raise ValueError("poll interval must be between 0.1 and 10 seconds")
        self.symbol, self.poll_seconds, self.clock = symbol, poll_seconds, clock
        self.api = self.instrument = None

    def connect(self):
        self.instrument = None
        try:
            self.api = import_module("MetaTrader5")
        except ImportError:
            raise AdapterError("MT5_DEPENDENCY_UNAVAILABLE") from None
        if not self.api.initialize(timeout=5000):
            raise AdapterError("MT5_INITIALIZE_FAILED")
        info = self.api.symbol_info(self.symbol)
        if info is None:
            raise AdapterError("MT5_SYMBOL_UNAVAILABLE")
        try:
            if info.name != self.symbol or not info.visible:
                raise AdapterError("MT5_SYMBOL_UNAVAILABLE")
            if (type(info.visible) is not bool
                    or not all(isinstance(code, str) and code for code in (info.currency_base, info.currency_profit))):
                raise ValueError("incomplete MT5 metadata")
            if (info.currency_base, info.currency_profit) != ("XAU", "USD"):
                raise AdapterError("MT5_UNSUPPORTED_INSTRUMENT")
            self.instrument = Instrument(
                "MT5_CANDIDATE", info.name, info.trade_contract_size, info.trade_tick_size,
                info.volume_min, info.volume_step, info.volume_max,
                info.currency_profit, False, False,
            )
        except (AttributeError, TypeError, ValueError):
            raise AdapterError("MT5_INVALID_SPECIFICATION") from None
        return self.instrument

    def events(self, stop):
        if self.instrument is None:
            raise AdapterError("MT5_NOT_CONNECTED")
        prior = None
        while not stop.is_set():
            terminal = self.api.terminal_info()
            if not getattr(terminal, "connected", False):
                raise AdapterError("MT5_TERMINAL_DISCONNECTED")
            tick = self.api.symbol_info_tick(self.symbol)
            now = self.clock()
            if tick is None:
                raise AdapterError("MT5_QUOTE_UNAVAILABLE")
            try:
                if type(tick.time_msc) is not int or tick.time_msc <= 0:
                    raise ValueError("invalid MT5 timestamp")
                stamp = datetime.fromtimestamp(tick.time_msc / 1000, UTC)
                quote = event_for(self.instrument, "QUOTE", now, market_at=stamp, bid=tick.bid, ask=tick.ask)
            except (AttributeError, OSError, OverflowError, TypeError, ValueError):
                yield event_for(self.instrument, "FAULT", now, reason="MT5_INVALID_QUOTE")
            else:
                if quote.key != prior:
                    prior = quote.key
                    yield quote
                else:
                    yield event_for(self.instrument, "HEARTBEAT", now)
            stop.wait(self.poll_seconds)

    def historical_warmup(self, request):
        raise AdapterError("MT5_HISTORY_DISABLED")

    def close(self):
        if self.api is not None:
            self.api.shutdown()
            self.api = self.instrument = None
