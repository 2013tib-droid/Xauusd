"""Canonical JSON hashing, atomic local writes and Parquet manifests."""

import hashlib
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from ..durable import fsync_file

import pyarrow as pa
import pyarrow.parquet as pq


def json_default(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value).__name__)


def json_bytes(value):
    return json.dumps(value, default=json_default, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode()


def digest(value):
    return hashlib.sha256(json_bytes(value)).hexdigest()


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def atomic(path, *, immutable=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    os.close(fd)
    temp = Path(name)
    try:
        yield temp
        # W-NAT-01: handle baca-saja gagal di FlushFileBuffers Windows (EBADF).
        fsync_file(temp)
        if immutable:
            # Never overwrite, including when two processes publish concurrently.
            try:
                os.link(temp, path)
            except FileExistsError:
                if sha256(temp) != sha256(path):
                    raise ValueError(f"conflicting immutable file: {path}")
        else:
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def write_json(path, value, *, immutable=False):
    with atomic(path, immutable=immutable) as temp:
        temp.write_bytes(json_bytes(value) + b"\n")


def read_json(path):
    return json.loads(path.read_bytes())


def logical_table_hash(table):
    digest_rows = hashlib.sha256()
    digest_rows.update(json_bytes([(f.name, str(f.type)) for f in table.schema]) + b"\n")
    for batch in table.to_batches(max_chunksize=8192):
        for row in batch.to_pylist():
            digest_rows.update(json_bytes(row) + b"\n")
    return digest_rows.hexdigest()


def parquet(path, root, rows, schema):
    table = pa.Table.from_pylist(rows, schema=schema)
    with atomic(path) as temp:
        pq.write_table(table, temp, compression="zstd", version="2.6")
    return {
        "path": path.relative_to(root).as_posix(), "rows": len(table),
        "bytes": path.stat().st_size, "sha256": sha256(path),
        "logical_sha256": logical_table_hash(table),
    }


def read_table(root, entry, deep=False):
    path = root / entry["path"]
    if sha256(path) != entry["sha256"]:
        raise ValueError(f"file checksum mismatch: {path}")
    table = pq.ParquetFile(path).read()
    if deep and logical_table_hash(table) != entry["logical_sha256"]:
        raise ValueError(f"logical checksum mismatch: {path}")
    return table


def logical_manifest_hash(entries):
    return digest([(entry["path"], entry["rows"], entry["logical_sha256"])
                   for entry in entries])


def pipeline_version():
    package = Path(__file__).parent
    return digest([(p.relative_to(package).as_posix(), sha256(p))
                   for p in sorted(package.rglob("*.py"))])
