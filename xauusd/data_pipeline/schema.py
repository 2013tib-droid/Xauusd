from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import pairwise

import pyarrow as pa

MINUTE = timedelta(minutes=1)
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
FRAMES = (1, 5, 15, 60, 240)
PRICE = pa.decimal128(20, 8)
QUANTUM = Decimal("0.00000001")
STAMP = pa.timestamp("us", tz="UTC")
FLAGS = pa.list_(pa.field("element", pa.string()))
SIDES = ("open", "high", "low", "close")
SPREADS = ("open", "close", "min", "max", "mean", "median")

IDENTITY = [
    ("provider", pa.string()), ("instrument", pa.string()),
    ("source_sequence", pa.int64()), ("raw_file_id", pa.string()),
]
TICK = pa.schema([
    ("timestamp_utc", STAMP), *IDENTITY, ("bid", PRICE), ("ask", PRICE),
    ("bid_size", pa.float64()), ("ask_size", pa.float64()), ("spread", PRICE),
    ("quality_flags", FLAGS),
])
SOURCE_M1 = pa.schema([
    ("timestamp_utc", STAMP), *IDENTITY,
    *((f"bid_{side}", PRICE) for side in SIDES), ("quality_flags", FLAGS),
])
CANDLE = pa.schema([
    ("bar_start_utc", STAMP), ("bar_end_utc", STAMP), ("available_at_utc", STAMP),
    ("provider", pa.string()), ("instrument", pa.string()), ("timeframe_minutes", pa.int16()),
    *((f"{quote}_{side}", PRICE) for quote in ("bid", "ask") for side in SIDES),
    *((f"spread_{stat}", PRICE) for stat in SPREADS),
    ("tick_count", pa.int64()), ("expected_m1_count", pa.int16()),
    ("observed_m1_count", pa.int16()), ("coverage_ratio", pa.float64()),
    ("is_complete", pa.bool_()), ("quality_flags", FLAGS), ("dataset_version", pa.string()),
])


def utc(value: str) -> datetime:
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if parsed.utcoffset() != timedelta(0):
        raise ValueError(f"timestamp must explicitly use UTC: {value}")
    return parsed.astimezone(UTC)


def floor(ts: datetime, minutes: int) -> datetime:
    return ts.replace(hour=0, minute=0, second=0, microsecond=0) + (
        (ts.hour * 60 + ts.minute) // minutes * minutes * MINUTE
    )


def intervals(start: datetime, end: datetime, step: timedelta):
    while start < end:
        yield start
        start += step


def ordered(rows, key):
    return all(key(left) <= key(right) for left, right in pairwise(rows))


def price(value) -> Decimal:
    parsed = Decimal(value)
    if not parsed.is_finite() or abs(parsed) >= Decimal("1000000000000"):
        raise ValueError(f"price outside canonical decimal: {value}")
    scaled = parsed.quantize(QUANTUM)
    if scaled != parsed:
        raise ValueError(f"price precision exceeds eight decimal digits: {value}")
    return scaled
