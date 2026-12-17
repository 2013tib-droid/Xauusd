"""Local fold checkpoints for synthetic software rehearsals, never historical evidence."""

import hashlib
import json
import os
from pathlib import Path
import tempfile


SCHEMA = "quantlab-synthetic-fold-checkpoint/v1"


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


def _strict_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate checkpoint key: {key}")
        obj[key] = value
    return obj


def _no_constant(value):
    raise ValueError(f"invalid checkpoint JSON constant: {value}")


def checkpoint(path, identity, compute, validate):
    """Reuse a validated fold after an interruption, or compute and commit it.

    Local single-writer directory only. SHA-256 detects accidental corruption;
    it is not an authentication mechanism for data from untrusted producers.
    """
    path = Path(path)
    if path.is_symlink():
        raise ValueError("symlink checkpoint refused")
    if path.exists():
        envelope = json.loads(path.read_text(encoding="utf-8"),
                              object_pairs_hook=_strict_object,
                              parse_constant=_no_constant)
        if (not isinstance(envelope, dict)
                or set(envelope) != {"schema", "identity", "record", "record_sha256"}
                or envelope["schema"] != SCHEMA
                or _canonical(envelope["identity"]) != _canonical(identity)
                or envelope["record_sha256"] != _digest(envelope["record"])):
            raise ValueError(f"checkpoint identity or digest mismatch: {path.name}")
        validate(envelope["record"])
        return envelope["record"]

    record = compute()
    validate(record)
    envelope = dict(schema=SCHEMA, identity=identity, record=record, record_sha256=_digest(record))
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         prefix=f".{path.name}-", suffix=".tmp",
                                         dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(_canonical(envelope) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return record
