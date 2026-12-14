"""Validated inputs and versioned policy for a single instrument feed."""

from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from typing import Literal

from xauusd.engine import CONTRACT_SIZE
from xauusd.research.config import load_config, positive_number
from xauusd.research.market import Quote, utc

BASELINE = "4d0b52b1ef15fcc23638f6d2339f77d75a3d2120"
STRATEGY_HASH = "6779bd7d4fefd41ed345f353bce7e1ab512c00783c73e7515e2435714eac6ad2"
DEFAULT_POLICY = Path(__file__).resolve().parents[2] / "configs" / "phase_05a.v1.json"
EXPERIMENTAL = "EXPERIMENTAL"
QUALIFICATION = "NOT_QUALIFIED"
TIMEFRAMES = {"M1": 1, "M5": 5, "M15": 15, "H1": 60}
EventKind = Literal["CONNECTING", "CONNECTED", "DISCONNECTED", "HEARTBEAT", "QUOTE", "FAULT", "STOPPED"]
EVENT_KINDS = ("CONNECTING", "CONNECTED", "DISCONNECTED", "HEARTBEAT", "QUOTE", "FAULT", "STOPPED")


def serialize(value):
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"cannot serialize {type(value).__name__}")


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False, default=serialize)


def digest(value):
    return sha256(encode(value).encode()).hexdigest()


@dataclass(frozen=True)
class Policy:
    version: str
    strategy_hash: str
    equity_m5: float
    equity_m15: float
    max_quote_age_seconds: int
    max_transport_delay_seconds: int
    heartbeat_timeout_seconds: int
    signal_ttl_seconds: int
    circuit_failure_limit: int
    circuit_cooldown_seconds: int
    circuit_probe_quotes: int
    retry_base_seconds: int
    retry_cap_seconds: int

    def __post_init__(self):
        if self.version != "1.0.0" or self.strategy_hash != STRATEGY_HASH:
            raise ValueError("unsupported policy or strategy config")
        if not all(positive_number(value) for value in (self.equity_m5, self.equity_m15)):
            raise ValueError("experimental account equity must be positive")
        thresholds = (
            self.max_quote_age_seconds, self.max_transport_delay_seconds, self.heartbeat_timeout_seconds,
            self.signal_ttl_seconds, self.circuit_failure_limit, self.circuit_cooldown_seconds,
            self.circuit_probe_quotes, self.retry_base_seconds, self.retry_cap_seconds,
        )
        if any(type(value) is not int or value <= 0 for value in thresholds):
            raise ValueError("policy thresholds must be positive integers")
        if (self.max_transport_delay_seconds > self.max_quote_age_seconds
                or self.signal_ttl_seconds > self.max_quote_age_seconds
                or self.retry_base_seconds > self.retry_cap_seconds):
            raise ValueError("inconsistent policy thresholds")

    def equity(self, timeframe):
        return {"M5": self.equity_m5, "M15": self.equity_m15}[timeframe]


def load_policy(path=DEFAULT_POLICY):
    values = json.loads(Path(path).read_text(encoding="utf-8"))
    equity = values.pop("account_equity_usd")
    if set(equity) != {"M5", "M15"}:
        raise ValueError("independent M5 and M15 balances required")
    return Policy(equity_m5=equity["M5"], equity_m15=equity["M15"], **values)


def approved_config():
    config = load_config()
    if config.hash != STRATEGY_HASH:
        raise ValueError("approved strategy v1 configuration hash mismatch")
    return config


@dataclass(frozen=True)
class Instrument:
    provider: str
    symbol: str
    contract_size: float
    tick_size: float
    min_lot: float
    lot_step: float
    max_lot: float
    quote_currency: str
    synthetic: bool
    stream_verified: bool
    instrument: str = "XAUUSD"

    def __post_init__(self):
        if (self.instrument != "XAUUSD" or any(
            not isinstance(value, str) or not value.strip() or len(value) > 128
            for value in (self.provider, self.symbol, self.quote_currency)
        )):
            raise ValueError("invalid instrument identity")
        if (type(self.synthetic) is not bool or type(self.stream_verified) is not bool
                or not all(positive_number(value) for value in
                           (self.contract_size, self.tick_size, self.min_lot, self.lot_step, self.max_lot))
                or self.min_lot > self.max_lot):
            raise ValueError("invalid instrument specification")

    def supports(self, config):
        return (self.contract_size == CONTRACT_SIZE and self.quote_currency == "USD"
                and (self.min_lot, self.lot_step, self.max_lot)
                == (config.min_lot, config.lot_step, config.max_lot))


@dataclass(frozen=True)
class MarketEvent:
    kind: EventKind
    received_at: datetime
    provider: str
    symbol: str
    market_at: datetime | None = None
    bid: float | None = None
    ask: float | None = None
    sequence: str | None = None
    reason: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "received_at", utc(self.received_at))
        if self.provider is None or self.symbol is None:
            raise ValueError("provider and symbol are required")
        if self.kind not in EVENT_KINDS:
            raise ValueError("unknown market event kind")
        for label in (self.provider, self.symbol, self.sequence, self.reason):
            if label is not None and (not isinstance(label, str) or not label or len(label) > 128):
                raise ValueError("invalid event label")
        if self.kind == "QUOTE":
            quote = Quote(self.market_at, self.bid, self.ask, self.received_at)
            if not quote.valid() or self.reason is not None:
                raise ValueError("invalid bid/ask quote")
            object.__setattr__(self, "market_at", quote.timestamp)
            object.__setattr__(self, "bid", float(self.bid))
            object.__setattr__(self, "ask", float(self.ask))
        elif any(value is not None for value in (self.market_at, self.bid, self.ask, self.sequence)):
            raise ValueError("quote fields are only valid on quotes")

    @property
    def key(self):
        if self.kind == "QUOTE":
            identity = self.sequence if self.sequence is not None else (self.bid, self.ask)
            return digest((self.kind, self.provider, self.symbol, self.market_at,
                           self.sequence is not None, identity))
        return digest(asdict(self))

    @property
    def fingerprint(self):
        if self.kind == "QUOTE":
            return digest((self.key, self.bid, self.ask))
        return self.key

    @property
    def order(self):
        sequence = self.sequence
        if sequence is None:
            sequence_order = (0,)
        elif sequence.isascii() and sequence.isdecimal():
            sequence_order = (1, int(sequence), sequence)
        else:
            sequence_order = (2, sequence)
        return self.market_at, sequence_order, self.key

    @classmethod
    def from_payload(cls, data):
        fields = dict(data)
        for key in ("received_at", "market_at"):
            if fields.get(key) is not None:
                fields[key] = datetime.fromisoformat(fields[key])
        return cls(**fields)
