import lzma
import struct
from datetime import timedelta
from decimal import Decimal

from ..schema import price

RECORD = struct.Struct(">IIIff")
ENDPOINT = "https://datafeed.dukascopy.com/datafeed"


def hourly_url(instrument, start):
    return (f"{ENDPOINT}/{instrument}/{start.year:04d}/{start.month - 1:02d}/"
            f"{start.day:02d}/{start.hour:02d}h_ticks.bi5")


def binary(path, duration):
    with lzma.open(path, "rb") as stream:
        while chunk := stream.read(RECORD.size * 8192):
            if len(chunk) % RECORD.size:
                raise ValueError("truncated BI5 record")
            for values in RECORD.iter_unpack(chunk):
                if values[0] >= duration.total_seconds() * 1000:
                    raise ValueError("BI5 timestamp outside partition")
                yield values


def decode(path, start, duration, config):
    divisor = config["price_divisor"]
    if not isinstance(divisor, int) or divisor < 1 or not config["scale_evidence"]:
        raise ValueError("Dukascopy XAUUSD divisor requires instrument-specific evidence")
    for offset, ask, bid, ask_size, bid_size in binary(path, duration):
        yield {
            "timestamp_utc": start + timedelta(milliseconds=offset),
            "bid": price(Decimal(bid) / divisor), "ask": price(Decimal(ask) / divisor),
            "ask_size": ask_size, "bid_size": bid_size,
        }
