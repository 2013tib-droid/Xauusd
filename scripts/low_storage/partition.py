"""Convert sealed HDR2 windows into daily Parquet without changing source bytes."""
from contextlib import nullcontext
import csv
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import json
import io
import os
from pathlib import Path
import re

import pyarrow as pa
import pyarrow.parquet as pq

from scripts.mt5_history_export import writer_lock
from scripts.windows.inventory import inventory
from scripts.low_storage.storage import canonical, digest, drive_sha, durable, private_file, sync_directory

HEADER = ("epoch_ms", "bid", "ask", "bid_volume", "ask_volume")
SCHEMA = pa.schema([("epoch_ms", pa.int64()), ("hour_start_ms", pa.int64()), ("source_row", pa.int64()),
                    *((name, pa.string()) for name in HEADER[1:])])
BATCH = 4096
DAY_MS = 86_400_000


def epoch(text):
    point = datetime.fromisoformat(text)
    if point.utcoffset() != timedelta(0):
        raise ValueError("UTC boundary required")
    return (point - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(milliseconds=1)


def raw_rows(path, start, stop):
    with path.open(newline="", encoding="utf-8") as stream:
        rows = csv.reader(stream, strict=True)
        if tuple(next(rows, [])) != HEADER:
            raise ValueError("Incorrect HDR2 CSV header")
        for ordinal, row in enumerate(rows):
            if len(row) != len(HEADER) or not re.fullmatch(r"[0-9]+", row[0]):
                raise ValueError("Invalid HDR2 raw row")
            stamp = int(row[0])
            if not start <= stamp < stop:
                raise ValueError("Wrong hourly ownership")
            for value in row[1:]:
                if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?(?:[Ee][+-]?[0-9]+)?", value):
                    raise ValueError("Invalid exported numeric lexeme")
            yield dict(zip(SCHEMA.names, (stamp, start, ordinal, *row[1:]), strict=True))


def parquet_rows(path):
    reader = pq.ParquetFile(path)
    try:
        if reader.schema_arrow != SCHEMA:
            raise ValueError("Unexpected partition schema")
        for batch in reader.iter_batches(batch_size=BATCH):
            yield from batch.to_pylist()
    finally:
        reader.close()


def custody(roots):
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.name == ".capture.lock":
                continue
            if path.resolve(strict=True) != path:
                raise ValueError("Linked custody artifact")
            if path.is_file():
                yield {"path": f"{root.name}/{path.relative_to(root).as_posix()}",
                       "bytes": path.stat().st_size, "sha256": digest(path)}
            elif not path.is_dir():
                raise ValueError("Unexpected custody artifact")


def convert(raw, destination, admission, peak_bytes, extra_custody=()):
    """Publish one manifest for one fully sealed day, then leave all originals in place."""
    raw, destination = Path(raw).resolve(strict=True), Path(destination).resolve(strict=True)
    commitment = raw.with_name(raw.name + ".jforex-commitment")
    if not commitment.is_dir() or commitment.resolve() != commitment:
        raise ValueError("Retained HDR2 commitment required")
    roots = (raw, commitment, *(Path(root).resolve(strict=True) for root in extra_custody))
    if (len({root.name for root in roots}) != len(roots)
            or any(destination.is_relative_to(root) or root.is_relative_to(destination) for root in roots)
            or destination != admission.staging.resolve(strict=True)):
        raise ValueError("Use dedicated unlinked custody and admitted output roots")
    with writer_lock(raw), writer_lock(destination):
        return _convert(raw, roots, destination, admission, peak_bytes)


class LimitedOutput(io.RawIOBase):
    def __init__(self, file, limit, admission, staged):
        self.file, self.limit, self.admission, self.staged = file, limit, admission, staged

    def writable(self):
        return True

    def tell(self):
        return self.file.tell()

    def write(self, data):
        current = self.tell()
        if len(data) + current > self.limit:
            raise OSError("Parquet writer exceeded the admitted peak")
        self.admission.check(len(data), stage_used=self.staged + current)
        return self.file.write(data)


def _convert(raw, roots, dest, admission, peak):
    windows, _ = inventory(raw, "jforex", audit=True)
    if len(windows) != 24 or any(w["coverage_status"] not in {"OBSERVED", "EMPTY_UNCLASSIFIED"} for w in windows):
        raise ValueError("Complete sealed UTC day required; anomalous evidence needs disposition")
    day = epoch(windows[0]["start_utc"])
    if day % DAY_MS or epoch(windows[-1]["end_exclusive_utc"]) != day + DAY_MS:
        raise ValueError("Exact UTC day required")
    label = datetime.fromtimestamp(day // 1000, UTC).date().isoformat()
    manifest_path = dest / f"{label}.json"
    final = dest / f"{label}.parquet"
    part = dest / f".{label}.parquet.part"
    artifacts = list(custody(roots))
    staged = sum(p.stat().st_size for p in dest.iterdir() if p.is_file() and p not in {part, final})

    def source():
        for hour in windows:
            start, stop = epoch(hour["start_utc"]), epoch(hour["end_exclusive_utc"])
            yield from raw_rows(raw / hour["file"], start, stop)

    def manifest(rows):
        return {"schema": 1, "feed": "Dukascopy/JForex", "instrument": "XAU/USD", "day": label,
                "start_ms": day, "end_ms": day + DAY_MS, "rows": rows, "coverage_qualified": False,
                "hours": windows, "custody": artifacts,
                "partition": {"path": final.name, "bytes": final.stat().st_size, "sha256": digest(final)}}

    def compare(path):
        count = 0
        for actual, expected in zip(parquet_rows(path), source(), strict=True):
            if actual != expected:
                raise ValueError("Partition readback differs from raw")
            count += 1
        return count

    if manifest_path.exists():
        expected = manifest(compare(private_file(dest, final.name)))
        if manifest_path.is_symlink() or manifest_path.read_bytes() != canonical(expected):
            raise ValueError("Existing partition manifest conflict")
        return expected

    if not final.exists():
        if part.is_symlink():
            raise ValueError("Linked conversion partial")
        part.unlink(missing_ok=True)
        admission.check(peak, stage_used=staged)
        with part.open("xb", buffering=0) as stream, pq.ParquetWriter(
                LimitedOutput(stream, peak, admission, staged), SCHEMA, compression="zstd") as writer:
            batch = []
            for row in source():
                batch.append(row)
                if len(batch) == BATCH:
                    writer.write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
                    batch.clear()
            if batch:
                writer.write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
        if part.stat().st_size > peak:
            raise ValueError("Conversion exceeded admitted peak")
        with part.open("r+b") as stream:
            os.fsync(stream.fileno())
        compare(part)
        os.replace(part, final)
        sync_directory(dest)
    value = manifest(compare(private_file(dest, final.name)))
    if list(custody(roots)) != artifacts:
        raise ValueError("Custody changed during conversion")
    encoded = canonical(value)
    occupied = final.stat().st_size
    if occupied + len(encoded) > peak:
        raise ValueError("Manifest exceeds admitted conversion peak")
    admission.check(len(encoded), stage_used=staged + occupied)
    durable(manifest_path, encoded)
    return value


def read_manifest(root, entry):
    manifest_file = private_file(root, entry["path"])
    encoded = manifest_file.read_bytes()
    if drive_sha(encoded) != entry["sha256"]:
        raise ValueError("Partition manifest hash mismatch")
    manifest = json.loads(encoded)
    if (manifest["schema"] != 1 or manifest["feed"] != "Dukascopy/JForex"
            or manifest["instrument"] != "XAU/USD"):
        raise ValueError("Unexpected partition manifest identity")
    return manifest


def verify_partition(path, entry):
    if (path != path.resolve(strict=True) or not path.is_file()
            or path.stat().st_size != entry["bytes"] or digest(path) != entry["sha256"]):
        raise ValueError("Partition integrity check failed")


def load_partition(root, entry):
    manifest = read_manifest(root, entry)
    file = manifest["partition"]
    path = private_file(root, file["path"])
    verify_partition(path, file)
    return manifest, path


def ordered_ticks(root, entries, start, end, *, admission, resolver=None):
    if start % DAY_MS or end <= start or end % DAY_MS:
        raise ValueError("Full UTC days required for partition diagnostic")
    previous = None
    for day, entry in zip(range(start, end, DAY_MS), entries, strict=True):
        if resolver is None and Path(root).resolve(strict=True) != admission.cache.resolve(strict=True):
            raise ValueError("Replay root is not the admitted cache")
        used = sum(p.stat().st_size for p in admission.cache.iterdir() if p.is_file())
        admission.check(0, cache_used=used)
        manifest = read_manifest(root, entry)
        file = manifest["partition"]
        if (manifest["start_ms"], manifest["end_ms"]) != (day, day + DAY_MS):
            raise ValueError("Missing or disordered day")
        lease = nullcontext(private_file(root, file["path"])) if resolver is None else resolver(file)
        with lease as path:
            if path.parent.resolve(strict=True) != admission.cache.resolve(strict=True):
                raise ValueError("Resolved partition is outside the admitted cache")
            used = sum(p.stat().st_size for p in admission.cache.iterdir() if p.is_file())
            admission.check(0, cache_used=used)
            verify_partition(path, file)
            count = 0
            hour = ordinal = None
            for row in parquet_rows(path):
                stamp, owner, index = (row[key] for key in SCHEMA.names[:3])
                if (not day <= owner <= stamp < min(owner + 3_600_000, day + DAY_MS)
                        or owner % 3_600_000 or (hour is not None and hour > owner)
                        or index != (ordinal + 1 if hour == owner else 0)
                        or (previous is not None and stamp < previous)):
                    raise ValueError("Unordered or invalid source tick")
                bid, ask = Decimal(row["bid"]), Decimal(row["ask"])
                if not bid.is_finite() or not ask.is_finite() or bid <= 0 or ask < bid:
                    raise ValueError("Quarantined quote")
                previous, hour, ordinal = stamp, owner, index
                count += 1
                yield {"timestamp_utc": datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=stamp),
                       "bid": bid, "ask": ask, "spread": ask - bid, "quality_flags": [],
                       "source": row}
            if count != manifest["rows"]:
                raise ValueError("Partition row count mismatch")
