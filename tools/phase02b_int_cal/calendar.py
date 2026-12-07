"""Validate externally pinned, explicit UTC calendar partitions."""
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from importlib.resources import files
from io import BytesIO
from zoneinfo import ZoneInfo

MINUTE = timedelta(minutes=1)
CONTRACT = "phase02b-int-cal/v1"
CLOSURES = {"scheduled", "weekend", "holiday", "early_close"}


class CalendarError(ValueError):
    def __init__(self, code, detail):
        self.code = code
        super().__init__(f"{code}: {detail}")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def decode(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key {key}")
            result[key] = value
        return result

    def nonfinite(value):
        raise ValueError(f"invalid JSON number {value}")

    return json.loads(data, object_pairs_hook=unique, parse_constant=nonfinite)


def fields(record, keys):
    if not isinstance(record, dict) or record.keys() != set(keys.split()):
        raise ValueError(f"expected fields {keys}")


def string(value):
    if not isinstance(value, str) or not value.strip() or value.strip() != value:
        raise ValueError("expected nonempty trimmed string")
    return value


def stamp(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00(?:Z|\+00:00)", value
    ):
        raise ValueError("expected explicit minute-aligned UTC timestamp")
    return datetime.fromisoformat(value)


def timezone_bytes(key):
    if not re.fullmatch(r"[A-Za-z0-9_+\-]+(?:/[A-Za-z0-9_+\-]+)*", string(key)):
        raise ValueError("invalid IANA timezone key")
    return files("tzdata.zoneinfo").joinpath(*key.split("/")).read_bytes()


@dataclass(frozen=True)
class Span:
    start: datetime
    end: datetime
    kind: str
    reason: str


@dataclass(frozen=True)
class Calendar:
    provider: str
    feed: str
    instrument: str
    version: str
    status: str
    available_at: datetime
    evidence_sha256: str
    source_sha256: str
    timezone_sha256: str
    spans: tuple[Span, ...]


def _validate(evidence, source, expected_sha256, mode):
    if evidence is None:
        raise CalendarError("unknown_calendar_coverage", "calendar evidence is missing")
    if sha256(evidence) != expected_sha256:
        raise ValueError("calendar evidence hash mismatch")
    doc = decode(evidence)
    fields(doc, "contract provider feed instrument version status source timezone coverage spans transitions")
    if doc["contract"] != CONTRACT:
        raise ValueError("unknown calendar contract")
    for key in ("provider", "feed", "instrument", "version"):
        string(doc[key])
    if doc["instrument"] != "XAUUSD":
        raise ValueError("expected XAUUSD instrument")
    if mode not in {"research", "production"}:
        raise ValueError("unknown calendar admission mode")
    if doc["status"] not in {"synthetic", "verified"}:
        raise ValueError("unknown calendar evidence status")
    if mode == "production" and doc["status"] == "synthetic":
        raise CalendarError("production_calendar_not_verified", "synthetic evidence is research-only")
    if mode == "production" or doc["status"] == "verified":
        raise CalendarError("production_calendar_not_verified", "no production authority is configured")

    fields(doc["source"], "locator sha256 available_at")
    string(doc["source"]["locator"])
    available_at = stamp(doc["source"]["available_at"])
    if not isinstance(source, bytes) or sha256(source) != doc["source"]["sha256"]:
        raise ValueError("calendar source bytes do not match receipt")
    fields(doc["timezone"], "key tzif_sha256")
    tz_bytes = timezone_bytes(doc["timezone"]["key"])
    tz_hash = sha256(tz_bytes)
    if tz_hash != doc["timezone"]["tzif_sha256"]:
        raise ValueError("timezone rules hash mismatch")
    zone = ZoneInfo.from_file(BytesIO(tz_bytes), key=doc["timezone"]["key"])
    fields(doc["coverage"], "start end")
    start, end = stamp(doc["coverage"]["start"]), stamp(doc["coverage"]["end"])
    if start >= end:
        raise ValueError("empty effective calendar range")

    if not isinstance(doc["spans"], list):
        raise ValueError("expected ordered calendar spans")
    cursor = start
    spans = []
    for item in doc["spans"]:
        fields(item, "start end kind reason")
        span = Span(stamp(item["start"]), stamp(item["end"]), item["kind"], item["reason"])
        if span.start < cursor or span.end <= span.start or span.end > end:
            raise ValueError("overlapping, reversed or out-of-range spans")
        if span.start > cursor:
            raise CalendarError("unknown_calendar_coverage", f"no evidence for {cursor} to {span.start}")
        if (span.kind, span.reason) != ("open", "session") and (
            span.kind != "closed" or span.reason not in CLOSURES
        ):
            raise ValueError("invalid session or closure reason")
        spans.append(span)
        cursor = span.end
    if cursor != end:
        raise CalendarError("unknown_calendar_coverage", "calendar ends before its effective range")

    # The v1 contract is minute-resolved. Include changes at the first covered
    # minute, and exclude changes at the exclusive endpoint.
    actual = []
    cursor = start
    old = (start - MINUTE).astimezone(zone).utcoffset()
    while cursor < end:
        offset = cursor.astimezone(zone).utcoffset()
        if offset != old:
            actual.append((cursor, int(old.total_seconds()), int(offset.total_seconds())))
        old = offset
        cursor += MINUTE
    if not isinstance(doc["transitions"], list):
        raise ValueError("expected ordered timezone transitions")
    declared = []
    for item in doc["transitions"]:
        fields(item, "at before_seconds after_seconds")
        before, after = item["before_seconds"], item["after_seconds"]
        if type(before) is not int or type(after) is not int:
            raise ValueError("timezone offsets must be integer seconds")
        declared.append((stamp(item["at"]), before, after))
    if declared != actual:
        raise ValueError("declared DST transitions disagree with pinned timezone rules")
    return Calendar(doc["provider"], doc["feed"], doc["instrument"], doc["version"],
                    doc["status"], available_at, expected_sha256, doc["source"]["sha256"],
                    tz_hash, tuple(spans))


def load_calendar(evidence, source, *, expected_sha256, mode="research"):
    """The expected evidence hash must come from outside the evidence document."""
    try:
        return _validate(evidence, source, expected_sha256, mode)
    except CalendarError:
        raise
    except (ValueError, TypeError, KeyError, OSError, OverflowError) as error:
        raise CalendarError("ambiguous_calendar_evidence", str(error)) from error
