import csv
import lzma
import zipfile
from collections import Counter, defaultdict
from decimal import InvalidOperation

from .providers import dukascopy, histdata, mt5
from .schema import SOURCE_M1, TICK, floor, utc
from .storage import parquet, write_json

LATE_M1_BATCH_SIZE = 4096


def records(store, entry, window):
    path = store.verify(entry)
    start, end = utc(entry["start"]), utc(entry["end"])
    if store.provider == "dukascopy":
        yield from dukascopy.decode(path, start, end - start, store.config["providers"]["dukascopy"])
    elif store.provider == "histdata":
        yield from histdata.rows(path, store.kind, window)
    else:
        yield from mt5.rows(path, store.kind, store.config["providers"]["mt5"])


def normalize(run, inventory):
    store = run.store
    schema = TICK if store.kind == "tick" else SOURCE_M1
    entries = []
    counts = Counter()
    observations = []
    for entry in inventory:
        if entry["status"] not in {"imported", "downloaded"}:
            continue
        part = entry["partition"]
        raw_id = f"{part}:{entry['sha256']}"
        part_start, part_end = utc(entry["start"]), utc(entry["end"])
        day, rows, issues, files = None, [], [], []
        first, last, previous = None, None, None
        total = 0
        late_rows = defaultdict(list)
        late_count = 0

        def flush():
            if rows:
                path = run.path("normalized", day, f"{day:%d}-{part}.parquet")
                files.append({**parquet(path, store.root, rows, schema), "day": day.isoformat()})
                rows.clear()

        def flush_late():
            for late_day in sorted(late_rows):
                batch = late_rows[late_day]
                sequence = batch[0]["source_sequence"]
                name = f"{late_day:%d}-{part}-late-{sequence}.parquet"
                path = run.path("normalized", late_day, name)
                files.append({**parquet(path, store.root, batch, schema), "day": late_day.isoformat()})
                del late_rows[late_day]

        try:
            for sequence, row in enumerate(records(store, entry, (run.start, run.end))):
                total += 1
                if "error" in row:
                    issues.append({"sequence": sequence, **row})
                    continue
                ts = row["timestamp_utc"]
                first = ts if first is None else min(first, ts)
                last = ts if last is None else max(last, ts)
                if not part_start <= ts < part_end:
                    issues.append({"sequence": sequence, "error": "timestamp_outside_raw_partition",
                                   "timestamp_utc": ts})
                    continue
                if not run.start <= ts < run.end:
                    counts["outside_requested_window"] += 1
                    continue
                next_day = floor(ts, 1440)
                late = day is not None and next_day < day
                if late and store.kind == "tick":
                    issues.append({"sequence": sequence, "error": "unsorted_timestamp_across_utc_days",
                                   "timestamp_utc": ts})
                    continue
                flags = ["unsorted_timestamp"] if late or (previous and ts < previous) else []
                row.update(provider=store.provider, instrument=store.instrument, raw_file_id=raw_id,
                           source_sequence=sequence, quality_flags=flags)
                if late:
                    # Validation needs both payloads to quarantine the entire UTC-minute group.
                    flags.append("unsorted_timestamp_across_utc_days")
                    counts["m1_rows_out_of_order_across_utc_days"] += 1
                    late_rows[next_day].append(row)
                    late_count += 1
                    if late_count == LATE_M1_BATCH_SIZE:
                        flush_late()
                        late_count = 0
                    continue
                if next_day != day:
                    flush()
                    day = next_day
                previous = ts
                if store.kind == "tick":
                    row["spread"] = row["ask"] - row["bid"]
                    # Arrow retains NaN/inf for quarantine at validation.
                rows.append(row)
            flush()
            flush_late()
        except (ValueError, OSError, lzma.LZMAError, zipfile.BadZipFile, csv.Error,
                EOFError, InvalidOperation) as error:
            issues.append({"sequence": None, "error": str(error), "discarded_normalized_rows":
                           sum(item["rows"] for item in files) + len(rows)
                           + sum(len(batch) for batch in late_rows.values())})
            counts["discarded_on_partition_error"] += issues[-1]["discarded_normalized_rows"]
            files.clear()
        counts["invalid"] += len(issues)
        counts["records"] += total
        counts["partition_errors"] += sum(row["sequence"] is None for row in issues)
        observations.append({"partition": part, "raw_file_id": raw_id, "record_count": total,
                             "first_timestamp_utc": first, "last_timestamp_utc": last,
                             "invalid": len(issues)})
        if issues:
            write_json(run.base("quarantine") / "normalize" / f"{part}.json", issues)
        entries.extend(files)
    return run.save("normalized", entries, counts=dict(counts), raw_observations=observations)
