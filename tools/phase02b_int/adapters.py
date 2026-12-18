"""Immutable source receipts and wrappers around the existing historical decoders."""
import csv
import hashlib
import io
import re
import zipfile
from importlib import resources
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation

from xauusd.data_pipeline.calendar import local_to_utc, pinned_zone
from xauusd.data_pipeline.providers import dukascopy, histdata
from xauusd.data_pipeline.schema import MINUTE, SIDES, floor, price, utc

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MT5_TICK = "time time_msc bid ask last volume flags volume_real source_epoch_ms"
MT5_M1 = "time open high low close tick_volume spread real_volume source_epoch_ms"
JFOREX = "epoch_ms bid ask bid_volume ask_volume"
M1 = "timestamp " + " ".join(SIDES)
SEPAUL = "time open high low close tick_volume spread real_volume"
PAIRED = M1 + " " + " ".join("ask_" + side for side in SIDES)


def digest(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Source:
    provider: str
    feed: str
    original_symbol: str
    format: str
    kind: str
    sha256: str
    timezone: str
    timestamp_evidence: str
    stamp: str
    precision: int
    tick_size: str
    synthetic: bool
    epoch_offset_ms: int = 0
    partition_start: str = ""
    price_divisor: int = 0
    scale_evidence: str = ""
    ordered_same_ms_ticks: bool = False
    canonical_symbol: str = "XAUUSD"

    def __post_init__(self):
        if (not all(isinstance(value, str) and value.strip() for value in (
                self.provider, self.feed, self.original_symbol, self.timestamp_evidence))
                or self.canonical_symbol != "XAUUSD" or type(self.synthetic) is not bool
                or not re.fullmatch("[0-9a-f]{64}", self.sha256)
                or type(self.precision) is not int or not 0 <= self.precision <= 8
                or type(self.epoch_offset_ms) is not int
                or abs(self.epoch_offset_ms) >= 86_400_000
                or type(self.ordered_same_ms_ticks) is not bool):
            raise ValueError("invalid source receipt")
        if not isinstance(self.tick_size, str):
            raise ValueError("tick size must be an exact decimal string")
        self.validate_price(self.tick_size)
        if self.kind not in ("tick", "m1"):
            raise ValueError("unsupported source kind")
        if self.stamp not in (("instant",) if self.kind == "tick" else ("open", "close")):
            raise ValueError("explicit timestamp semantics required")
        fixed = {"xm-mt5": "UTC", "jforex": "UTC", "bi5": "UTC",
                 "histdata": "fixed-EST", "sepaul-zip": "UTC", "mdl-m1": "UTC"}
        providers = {"xm-mt5": "xm", "jforex": "dukascopy", "bi5": "dukascopy",
                     "histdata": "histdata", "sepaul-zip": "sepaul", "mdl-m1": "market-data-lab"}
        if self.format in fixed:
            if self.timezone != fixed[self.format] or self.provider != providers[self.format]:
                raise ValueError("provider or timezone disagrees with source format")
            if self.kind == "m1" and self.stamp != "open":
                raise ValueError("source format labels M1 at the open")
        elif self.format in ("m1-csv", "paired-m1-csv") and self.kind == "m1":
            if self.timezone != "UTC":
                if not re.fullmatch(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+)*", self.timezone):
                    raise ValueError("invalid source timezone")
                # A tzdata folder such as ``America`` is not a zone. Opening it raises
                # IsADirectoryError on POSIX but PermissionError on Windows, so check
                # the resource type first instead of relying on the platform error.
                if not resources.files("tzdata.zoneinfo").joinpath(*self.timezone.split("/")).is_file():
                    raise ValueError("unknown source timezone")
                try:
                    pinned_zone(self.timezone)
                except (FileNotFoundError, IsADirectoryError, PermissionError) as error:
                    raise ValueError("unknown source timezone") from error
        else:
            raise ValueError("unsupported source format or kind")
        required_kind = {"jforex": "tick", "bi5": "tick", "sepaul-zip": "m1", "mdl-m1": "m1"}
        if self.format in required_kind and self.kind != required_kind[self.format]:
            raise ValueError("source kind incompatible with archive format")
        if self.epoch_offset_ms and self.format != "xm-mt5":
            raise ValueError("epoch correction is only supported for XM MT5")

    def validate_price(self, value):
        parsed = price(value)
        if parsed <= 0 or parsed != parsed.quantize(Decimal(1).scaleb(-self.precision)):
            raise ValueError("positive price at declared precision required")
        return parsed


def wall_timestamp(value, timezone):
    if timezone == "UTC":
        stamp = datetime.fromisoformat(value)
        return utc(stamp if stamp.tzinfo else stamp.replace(tzinfo=UTC))
    return local_to_utc(datetime.fromisoformat(value), timezone)


def quantity(value):
    if value in ("", None):
        return None
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        raise ValueError("invalid quantity")
    return number


def csv_rows(raw, source):
    headers = {"xm-mt5": MT5_TICK if source.kind == "tick" else MT5_M1,
               "jforex": JFOREX, "sepaul-zip": SEPAUL, "mdl-m1": M1, "m1-csv": M1, "paired-m1-csv": PAIRED}
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    fields = headers[source.format].split()
    identity = ["provider", "feed", "symbol"]
    if reader.fieldnames not in (fields, fields + identity):
        # The MT5 exporter takes field order from the SDK structured array.
        if (source.format != "xm-mt5" or reader.fieldnames is None
                or len(reader.fieldnames) != len(fields)
                or set(reader.fieldnames) != set(fields)):
            raise ValueError("unexpected source header")
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("invalid CSV row width")
        if "provider" in row and [row[k] for k in identity] != [
                source.provider, source.feed, source.original_symbol]:
            raise ValueError("mixed provider, feed or symbol")
        if source.format == "xm-mt5":
            ms = int(row["time_msc"]) if source.kind == "tick" else 1000 * int(row["time"])
            if int(row["source_epoch_ms"]) != ms or int(row["time"]) != ms // 1000:
                raise ValueError("inconsistent MT5 clocks")
            stamp = EPOCH + timedelta(milliseconds=ms - source.epoch_offset_ms)
        elif source.format == "jforex":
            stamp = EPOCH + timedelta(milliseconds=int(row["epoch_ms"]))
        elif source.format == "mdl-m1":
            stamp = EPOCH + timedelta(milliseconds=int(row["timestamp"]))
        else:
            stamp = wall_timestamp(row.get("timestamp", row.get("time")), source.timezone)
        result = {"timestamp_utc": stamp}
        if source.kind == "tick":
            result.update(bid=row["bid"], ask=row["ask"],
                          bid_size=row.get("bid_volume"), ask_size=row.get("ask_volume"))
        else:
            result.update({f"bid_{k}": row[k] for k in SIDES})
            result.update({f"ask_{k}": row.get(f"ask_{k}") for k in SIDES})
            result["tick_volume"] = row.get("tick_volume")
            # MT5 real_volume zero cannot establish an available trade-volume series.
            result["trade_volume"] = row.get("real_volume") if row.get("real_volume") not in (
                None, "", "0") else None
        yield result


def decoded(raw, source):
    if source.format == "histdata":
        yield from histdata.rows(io.BytesIO(raw), source.kind)
    elif source.format == "bi5" and source.kind == "tick":
        start = utc(source.partition_start)
        if start.minute or start.second or start.microsecond:
            raise ValueError("BI5 partition must start on an exact UTC hour")
        yield from dukascopy.decode(io.BytesIO(raw), start, timedelta(hours=1),
                                    {"price_divisor": source.price_divisor,
                                     "scale_evidence": source.scale_evidence})
    elif source.format == "sepaul-zip" and source.kind == "m1":
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            expected = {f"xauusd_{frame}.csv" for frame in ("m1", "m5", "m10", "m15", "m30", "h1")}
            if (set(archive.namelist()) != expected or len(archive.namelist()) != len(expected)
                    or sum(member.file_size for member in archive.infolist()) > 200_000_000):
                raise ValueError("invalid Sepaul archive layout or size")
            yield from csv_rows(archive.read("xauusd_m1.csv"), source)
    else:
        yield from csv_rows(raw, source)


def normalize_record(row, source):
    if "error" in row:
        raise ValueError(row["error"])
    stamp = utc(row["timestamp_utc"])
    record = {"timestamp_utc": stamp}
    if source.kind == "tick":
        bid, ask = (source.validate_price(row[key]) for key in ("bid", "ask"))
        if ask < bid or stamp.microsecond % 1000:
            raise ValueError("crossed tick or invalid millisecond precision")
        return {**record, "bid": bid, "ask": ask, "spread": ask - bid,
                **{key: quantity(row.get(key)) for key in ("bid_size", "ask_size")}}
    if stamp != floor(stamp, 1):
        raise ValueError("misaligned M1 timestamp")
    record["timestamp_utc"] = stamp - MINUTE if source.stamp == "close" else stamp
    for side in ("bid", "ask"):
        fields = [f"{side}_{key}" for key in SIDES]
        raw = [row.get(key) for key in fields]
        if side == "ask" and all(value in ("", None) for value in raw):
            record.update(dict.fromkeys(fields))
            continue
        opening, high, low, close = values = [source.validate_price(value) for value in raw]
        if not low <= min(opening, close) <= max(opening, close) <= high:
            raise ValueError("invalid OHLC")
        record.update(zip(fields, values))
    if any(record[f"ask_{k}"] is not None and record[f"ask_{k}"] < record[f"bid_{k}"]
           for k in SIDES):
        raise ValueError("crossed bid/ask OHLC")
    return {**record, **{key: quantity(row.get(key)) for key in ("tick_volume", "trade_volume")}}


def read_source(path, source):
    """Verify the exact bytes consumed, preserving zero-based source ordinals."""
    raw = path.read_bytes()
    if digest(raw) != source.sha256:
        raise ValueError("source checksum mismatch")
    result = []
    previous = None
    duplicates = 0
    for index, row in enumerate(decoded(raw, source)):
        try:
            record = normalize_record(row, source)
        except (InvalidOperation, TypeError) as error:
            raise ValueError(f"invalid numeric value in source row {index}") from error
        if previous is not None:
            stamp = record["timestamp_utc"]
            if stamp < previous["timestamp_utc"]:
                raise ValueError("source timestamps are out of order")
            if stamp == previous["timestamp_utc"]:
                if source.kind == "tick" and source.ordered_same_ms_ticks:
                    pass
                elif record == previous:
                    duplicates += 1
                    continue
                else:
                    raise ValueError(f"conflicting duplicate at {stamp.isoformat()}")
        result.append({**record, "source_sequence": index, "raw_file_id": source.sha256})
        previous = record
    return result, duplicates
