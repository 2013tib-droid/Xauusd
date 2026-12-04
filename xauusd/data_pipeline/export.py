import csv
from datetime import timedelta
from itertools import chain

from .schema import MINUTE, SIDES, floor, utc
from .storage import atomic, json_bytes, read_json, read_table, sha256, write_json

HEADER = ("Datetime", "Open", "High", "Low", "Close", "Volume")
STAMP = "%Y-%m-%d %H:%M:%S"


def candles(run, frame):
    for entry in run.load("processed")["files"]:
        if entry["timeframe"] == frame:
            yield from read_table(run.store.root, entry).to_pylist()


def export_path(run, frame):
    return run.base("exports") / f"M{frame}.csv"


def export_gaps(run, frame, stamps):
    """Rescan the aligned, published range for omitted candles."""
    step = frame * MINUTE
    start = floor(run.start, frame)
    if start < run.start:
        start += step
    end = floor(run.end - timedelta(seconds=run.latency), frame)
    if start >= end:
        raise ValueError("no aligned and published candles at the cutoff")
    gaps = []
    if run.start < start:
        gaps.append({"start": run.start, "end": start, "status": "cutoff_edge"})
    previous = start
    for stamp in chain(stamps, (end,)):
        if stamp < previous or stamp > end or floor(stamp, frame) != stamp:
            raise ValueError("duplicate, misaligned, out-of-order or out-of-range export candle")
        if stamp > previous:
            status = run.calendar.classify_gap(previous, stamp)
            if status != "scheduled_closure":
                raise ValueError(f"accepted export {status}: {previous.isoformat()} to {stamp.isoformat()}")
            gaps.append({"start": previous, "end": stamp, "status": status})
        previous = stamp + step
    if end < run.end:
        gaps.append({"start": end, "end": run.end, "status": "cutoff_edge"})
    return gaps


def metadata(run, timeframe, report):
    return {
        "dataset_version": run.version, "provider": run.store.provider,
        "instrument": run.store.instrument, "timeframe_minutes": timeframe,
        "requested": [run.start, run.end], "dataset_verdict": report["acceptance_verdict"],
        "quality_report": str((run.base("reports") / "quality.json").relative_to(run.store.root)),
    }


def export(run, timeframe, report):
    if report.get("acceptance_verdict") != "ACCEPTED":
        raise ValueError("accepted CSV requires dataset verdict ACCEPTED")
    if report["invalid_record_count"]:
        raise ValueError("accepted CSV requires resolution of structural quarantine")
    if report["dataset_version"] != run.version:
        raise ValueError("quality report does not match export dataset")
    path = export_path(run, timeframe)
    stamps = []
    with atomic(path) as temp, temp.open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for candle in candles(run, timeframe):
            if candle["is_complete"] is not True or candle["available_at_utc"] > run.end:
                continue
            stamp = candle["bar_start_utc"]
            stamps.append(stamp)
            writer.writerow([stamp.strftime(STAMP),
                             *(format(candle[f"bid_{side}"], "f") for side in SIDES),
                             candle["tick_count"] if candle["tick_count"] is not None else ""])
        if not stamps:
            raise ValueError("no complete calendar-verified candles available at the cutoff")
        gaps = export_gaps(run, timeframe, stamps)
    sidecar = {
        **metadata(run, timeframe, report), "export_mode": "accepted",
        "price_basis": "bid", "timestamp": "UTC bar opening time",
        "python_source_tz": "UTC", "javascript_offset_hours": 0,
        "volume": "quote count for tick input; empty for bid-only source candles",
        "execution_model_limitation": "Phase 02A uses fixed-spread execution.",
        "accepted_rows": len(stamps), "coverage": [stamps[0], stamps[-1] + timeframe * MINUTE],
        "unexported_intervals_including_closures": [[gap["start"], gap["end"]] for gap in gaps],
        "gaps": gaps, "sha256": sha256(path),
    }
    write_json(path.with_suffix(".json"), sidecar)
    return path, sidecar


def export_diagnostic(run, timeframe, report):
    """Write published canonical candles with their quality flags in a non-engine format."""
    path = run.base("diagnostics") / f"M{timeframe}.diagnostic.jsonl"
    count = 0
    with atomic(path) as temp, temp.open("wb") as stream:
        for candle in candles(run, timeframe):
            if candle["available_at_utc"] <= run.end:
                stream.write(json_bytes(candle) + b"\n")
                count += 1
        if not count:
            raise ValueError("no published candles for diagnostic export at the cutoff")
    sidecar = {
        **metadata(run, timeframe, report), "export_mode": "diagnostic",
        "engine_compatible": False, "diagnostic_rows": count, "sha256": sha256(path),
    }
    write_json(path.with_suffix(".json"), sidecar)
    return path, sidecar


def verify_export(run, frame):
    path = export_path(run, frame)
    meta = read_json(path.with_suffix(".json"))
    expected = {
        "sha256": sha256(path), "dataset_version": run.version, "export_mode": "accepted",
        "dataset_verdict": "ACCEPTED", "timeframe_minutes": frame,
        "provider": run.store.provider, "instrument": run.store.instrument,
        "requested": [run.start.isoformat(), run.end.isoformat()],
    }
    if any(meta.get(field) != value for field, value in expected.items()):
        raise ValueError("export checksum, acceptance or dataset identity mismatch")
    with path.open(newline="", encoding="ascii") as stream:
        reader = csv.reader(stream)
        if next(reader, None) != list(HEADER):
            raise ValueError("export schema mismatch")
        stamps = []
        for row in reader:
            if len(row) != len(HEADER):
                raise ValueError("export row width mismatch")
            stamp = utc(row[0] + "+00:00")
            if stamp.strftime(STAMP) != row[0]:
                raise ValueError("export timestamp format mismatch")
            stamps.append(stamp)
    if not stamps or len(stamps) != meta["accepted_rows"]:
        raise ValueError("export row count mismatch")
    gaps = export_gaps(run, frame, stamps)
    coverage = [stamps[0], stamps[-1] + frame * MINUTE]
    if (json_bytes(meta["gaps"]) != json_bytes(gaps)
            or json_bytes(meta["coverage"]) != json_bytes(coverage)
            or json_bytes(meta["unexported_intervals_including_closures"])
            != json_bytes([[gap["start"], gap["end"]] for gap in gaps])):
        raise ValueError("export gap or coverage metadata mismatch")
    return meta
