import csv

from .schema import SIDES, utc
from .storage import atomic, read_table, sha256, write_json

HEADER = ("Datetime", "Open", "High", "Low", "Close", "Volume")


def export(run, timeframe, report):
    if report["invalid_record_count"]:
        raise ValueError("accepted CSV requires resolution of structural quarantine")
    path = run.base("exports") / f"M{timeframe}.csv"
    count, first, previous, gaps = 0, None, None, []
    with atomic(path) as temp, temp.open("w", newline="", encoding="ascii") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for entry in run.load("processed")["files"]:
            if entry["timeframe"] != timeframe:
                continue
            for candle in read_table(run.store.root, entry).to_pylist():
                if candle["is_complete"] is not True or candle["available_at_utc"] > run.end:
                    continue
                stamp = candle["bar_start_utc"]
                if previous and stamp < previous:
                    raise ValueError("duplicate or out-of-order export candle")
                if previous and stamp > previous:
                    gaps.append([previous, stamp])
                first = stamp if first is None else first
                previous = candle["bar_end_utc"]
                writer.writerow([stamp.strftime("%Y-%m-%d %H:%M:%S"),
                                 *(format(candle[f"bid_{side}"], "f") for side in SIDES),
                                 candle["tick_count"] if candle["tick_count"] is not None else ""])
                count += 1
        if not count:
            raise ValueError("no complete calendar-verified candles available at the cutoff")
    if first > run.start:
        gaps.insert(0, [run.start, first])
    if previous < run.end:
        gaps.append([previous, run.end])
    sidecar = {
        "dataset_version": run.version, "provider": run.store.provider,
        "instrument": run.store.instrument, "timeframe_minutes": timeframe,
        "price_basis": "bid", "timestamp": "UTC bar opening time",
        "python_source_tz": "UTC", "javascript_offset_hours": 0,
        "volume": "quote count for tick input; empty for bid-only source candles",
        "execution_model_limitation": "Phase 02A uses fixed-spread execution.",
        "accepted_rows": count, "coverage": [first, previous], "requested": [run.start, run.end],
        "unexported_intervals_including_closures": gaps, "dataset_verdict": report["acceptance_verdict"],
        "quality_report": str((run.base("reports") / "quality.json").relative_to(run.store.root)),
        "sha256": sha256(path),
    }
    write_json(path.with_suffix(".json"), sidecar)
    return path, sidecar


def verify_export(run, frame):
    from .storage import read_json

    path = run.base("exports") / f"M{frame}.csv"
    meta = read_json(path.with_suffix(".json"))
    if meta["sha256"] != sha256(path) or meta["dataset_version"] != run.version:
        raise ValueError("export checksum or dataset identity mismatch")
    with path.open(newline="", encoding="ascii") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(HEADER):
            raise ValueError("export schema mismatch")
        stamps = [utc(row["Datetime"] + "+00:00") for row in reader]
    if len(stamps) != meta["accepted_rows"] or stamps != sorted(set(stamps)):
        raise ValueError("export rows or ordering mismatch")
