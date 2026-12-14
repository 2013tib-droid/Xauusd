"""Observe MT5 XAUUSD snapshots through read APIs on a local terminal."""

from datetime import datetime, timedelta
from time import monotonic

from xauusd.research.market import UTC

from ..adapters import AdapterError
from ..mt5 import MT5ReadOnlyAdapter
from .feed import EPOCH, Observation, Source


class MT5SnapshotAdapter(MT5ReadOnlyAdapter):
    def __init__(self, symbol, environment, *, poll_seconds=1.0,
                 clock=lambda: datetime.now(UTC), timer=monotonic):
        super().__init__(symbol, poll_seconds=poll_seconds, clock=clock)
        if environment not in ("DEMO LIVE", "LIVE"):
            raise ValueError("MT5 requires a broker account environment")
        self.source = Source("MT5", symbol, environment, 1000, "SNAPSHOT")
        self.timer, self.account, self.specification = timer, None, None

    def _account_guard(self):
        terminal = self.api.terminal_info()
        if not getattr(terminal, "connected", False):
            raise AdapterError("MT5_TERMINAL_DISCONNECTED")
        if getattr(terminal, "tradeapi_disabled", None) is not True:
            raise AdapterError("MT5_PYTHON_TRADING_ENABLED")
        account = self.api.account_info()
        expected = self.api.ACCOUNT_TRADE_MODE_DEMO if self.source.environment == "DEMO LIVE" else (
            self.api.ACCOUNT_TRADE_MODE_REAL
        )
        if account is None or account.trade_mode != expected:
            raise AdapterError("MT5_ACCOUNT_MODE_MISMATCH")
        identity = account.login, account.server
        if self.account is None:
            self.account = identity
        elif identity != self.account:
            raise AdapterError("MT5_ACCOUNT_CHANGED")

    def connect(self):
        try:
            instrument = super().connect()
            self._account_guard()
            if self.specification is None:
                self.specification = instrument
            elif self.specification != instrument:
                raise AdapterError("SOURCE_MISMATCH")
        except AdapterError:
            raise
        except Exception:
            raise AdapterError("MT5_READ_FAILED") from None
        return self.source

    def observations(self, stop):
        previous = None
        while not stop.is_set():
            try:
                self._account_guard()
                tick = self.api.symbol_info_tick(self.symbol)
                now, elapsed = self.clock(), self.timer()
                self._account_guard()
            except AdapterError:
                raise
            except Exception:
                raise AdapterError("MT5_READ_FAILED") from None
            if tick is None:
                raise AdapterError("MT5_QUOTE_UNAVAILABLE")
            if previous and abs((now - previous[0]).total_seconds() - (elapsed - previous[1])) > 2:
                yield Observation("CLOCK_SKEW", now)
            else:
                try:
                    if (type(tick.time_msc) is not int or tick.time_msc <= 0
                            or tick.time != tick.time_msc // 1000):
                        raise ValueError("Invalid MT5 epoch milliseconds")
                    market_at = EPOCH + timedelta(milliseconds=tick.time_msc)
                    sample = Observation("QUOTE", now, market_at, tick.bid, tick.ask)
                except (AttributeError, OverflowError, TypeError, ValueError):
                    yield Observation("FAULT", now)
                else:
                    yield sample
            previous = now, elapsed
            stop.wait(self.poll_seconds)

    def close(self):
        try:
            super().close()
        except Exception:
            self.api = self.instrument = None
            raise AdapterError("MT5_READ_FAILED") from None
