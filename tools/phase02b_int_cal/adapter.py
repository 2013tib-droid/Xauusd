"""Calendar-aware research handoff from a checksum-verified INT publication."""
import csv
import io
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from itertools import groupby

from tools.phase02b_int.publication import QUARANTINE, verify
from xauusd.data_pipeline.export import HEADER, STAMP
from xauusd.data_pipeline.schema import SIDES, floor, price
from xauusd.data_pipeline.storage import digest

from .calendar import CONTRACT, MINUTE, CalendarError, decode, load_calendar, sha256, stamp


@dataclass(frozen=True)
class Candle:
    start: datetime
    available_at: datetime
    ohlc: tuple[Decimal, Decimal, Decimal, Decimal]


@dataclass(frozen=True)
class Handoff:
    csv_bytes: bytes
    candles: tuple[Candle, ...]
    audit: dict

    @property
    def audit_sha256(self):
        return digest(self.audit)


def ordered_m1(data, start, end):
    previous = None
    seen = set()
    for line in data.splitlines():
        row = decode(line)
        if not isinstance(row, dict):
            raise CalendarError("invalid_m1_candle", "expected an M1 object")
        at = stamp(row["bar_start_utc"])
        if at in seen:
            raise CalendarError("duplicate_timestamp", str(at))
        if previous is not None and at < previous:
            raise CalendarError("invalid_timestamp_ordering", str(at))
        if not (
            start <= at < end
            and stamp(row["bar_end_utc"]) == at + MINUTE
            and stamp(row["available_at_utc"]) == at + MINUTE
            and type(row["timeframe_minutes"]) is int and row["timeframe_minutes"] == 1
            and type(row["observed_m1_count"]) is int and row["observed_m1_count"] == 1
            and type(row["expected_m1_count"]) is int and row["expected_m1_count"] == 1
            and row["grid_complete"] is True and row["interval_closed"] is True
        ):
            raise CalendarError("invalid_m1_candle", str(at))
        raw = tuple(row[f"bid_{side}"] for side in SIDES)
        if not all(isinstance(value, str) for value in raw):
            raise CalendarError("invalid_m1_candle", f"expected decimal prices at {at}")
        opening, high, low, close = map(price, raw)
        if not (0 < low <= min(opening, close) <= max(opening, close) <= high):
            raise CalendarError("invalid_m1_candle", f"inconsistent OHLC at {at}")
        seen.add(at)
        previous = at
        yield at, (opening, high, low, close)


def _assemble(data, calendar, start, end, frame):
    if not start < end or start < calendar.spans[0].start or end > calendar.spans[-1].end:
        raise CalendarError("unknown_calendar_coverage", f"requested interval {start} to {end}")
    step = frame * MINUTE
    observations = iter(tuple(ordered_m1(data, start, end)))
    current = next(observations, None)
    candles, closures, omitted = [], [], []
    expected = observed = 0
    for span in calendar.spans:
        left, right = max(span.start, start), min(span.end, end)
        if left >= right:
            continue
        minutes = (right - left) // MINUTE
        if span.kind == "closed":
            if current is not None and current[0] < right:
                raise CalendarError("ambiguous_calendar_evidence", f"observed M1 during closure at {current[0]}")
            closures.append({"start": left, "end": right, "minutes": minutes,
                             "reason": span.reason, "classification": "synthetic_scheduled_closure"})
            continue

        expected += minutes

        def session():
            nonlocal current, observed
            cursor = left
            while cursor < right:
                if current is None or current[0] != cursor:
                    raise CalendarError("unexpected_missing_market_data", str(cursor))
                yield current
                observed += 1
                current = next(observations, None)
                cursor += MINUTE

        for bucket, group in groupby(session(), lambda item: floor(item[0], frame)):
            members = list(group)
            if bucket < left or bucket + step > right:
                omitted.append({"start": members[0][0], "end": members[-1][0] + MINUTE,
                                "minutes": len(members), "classification": "partial_session_or_window_bar"})
                continue
            prices = [values for _, values in members]
            candles.append(Candle(bucket, bucket + step, (prices[0][0], max(p[1] for p in prices),
                                                          min(p[2] for p in prices), prices[-1][3])))
    return tuple(candles), {
        "expected_open_m1": expected, "observed_open_m1": observed, "closures": closures,
        "omitted_partial_bars": omitted, "exported_bars": len(candles),
        "closed_m1": sum(item["minutes"] for item in closures),
        "omitted_open_m1": sum(item["minutes"] for item in omitted),
    }


def prepare(dataset, *, expected_dataset_version, evidence, source, expected_calendar_sha256,
            frame=15, mode="research"):
    """Return one validated bid OHLC stream plus provenance and coverage accounting."""
    if type(frame) is not int or frame not in (5, 15):
        raise ValueError("engine handoff supports M5 or M15")
    calendar = load_calendar(evidence, source, expected_sha256=expected_calendar_sha256, mode=mode)
    if not isinstance(expected_dataset_version, str) or len(expected_dataset_version) != 64:
        raise ValueError("externally pinned dataset version required")
    manifest = verify(dataset, expected_version=expected_dataset_version)
    details = manifest["dataset"]
    identity = details["identity"]
    if manifest["namespace"] != QUARANTINE or identity["synthetic"] is not True:
        raise CalendarError("production_calendar_not_verified", "handoff requires a synthetic publication")
    if identity["kind"] != "m1":
        raise ValueError("handoff requires native M1 source observations")
    if any(partition["identical_duplicates_dropped"] for partition in details["sources"]):
        raise CalendarError("duplicate_timestamp", "INT publication discarded duplicate source rows")
    if tuple(identity[k] for k in ("provider", "feed", "instrument")) != (
        calendar.provider, calendar.feed, calendar.instrument
    ):
        raise CalendarError("ambiguous_calendar_evidence", "calendar and dataset identity differ")
    coverage = details["requested_coverage"]
    start, end = map(stamp, (coverage["start_inclusive"], coverage["as_of_exclusive"]))
    if calendar.available_at > start:
        raise CalendarError("unknown_calendar_coverage", "calendar unavailable at requested start")
    data = (dataset / "M1.jsonl").read_bytes()
    checksum = sha256(data)
    if checksum != details["output_checksums"]["M1.jsonl"]:
        raise ValueError("M1 bytes changed during handoff")
    candles, accounting = _assemble(data, calendar, start, end, frame)
    if not candles:
        raise CalendarError("no_engine_bars", "no complete session-contained bars")
    # Internal excluded open minutes would create an engine gap whose missing
    # time was tradable. Edge exclusions are explicit in the audit.
    for item in accounting["omitted_partial_bars"]:
        if item["start"] < candles[-1].available_at and item["end"] > candles[0].start:
            raise CalendarError("partial_session_boundary", "internal frame gap includes open minutes")

    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(HEADER)
    for candle in candles:
        writer.writerow([candle.start.strftime(STAMP), *candle.ohlc, ""])
    encoded = output.getvalue().encode("ascii")
    audit = {
        **accounting, "contract": CONTRACT, "mode": mode, "frame": frame, "start": start, "as_of": end,
        "provider": calendar.provider, "feed": calendar.feed, "instrument": calendar.instrument,
        "calendar_version": calendar.version, "calendar_status": calendar.status,
        "calendar_available_at": calendar.available_at,
        "calendar_sha256": calendar.evidence_sha256, "calendar_source_sha256": calendar.source_sha256,
        "timezone_sha256": calendar.timezone_sha256, "dataset_version": expected_dataset_version,
        "m1_sha256": checksum, "csv_sha256": sha256(encoded),
    }
    return Handoff(encoded, candles, audit)
