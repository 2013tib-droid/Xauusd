"""Synthetic read-only SDK for spawned-worker probes (IQA R3)."""
from dataclasses import dataclass
from datetime import datetime, timezone
import os, time
from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data.batch import Page

@dataclass
class Instrument:
    symbol: str = "XAUUSD"
    tick_size: float = 0.01

def now_ms():
    return int(datetime.now(timezone.utc).timestamp() * 1000)

class SynthSDK:
    """environment string selects behaviour: NORMAL | SLOWREC:<ms> | MT5ERR:<n> | SLOWREC_ONCE_EVERY:<k>"""
    def __init__(self, symbol, environment):
        self.mode = symbol
        self.account = (42, "synthetic")
        self.instrument = Instrument()
        self.calls = 0
    def connect(self):
        pass
    def pages(self, low, high, *, max_calls, timer_ns):
        self.calls += 1
        if self.mode.startswith("SLOWREC:") and max_calls == 4:
            time.sleep(int(self.mode.split(":")[1]) / 1000)
        if self.mode.startswith("MT5ERR") and max_calls == 32:
            raise AdapterError("MT5_BATCH_UNAVAILABLE")
        return (Page(low, high, max(high, now_ms()), 0, ()),)
    def native_bid_m1(self, start_ms):
        return "MISSING", None
    def close(self):
        pass
