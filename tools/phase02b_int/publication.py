"""Content-addressed publication for cooperating writers on a local POSIX filesystem."""
import fcntl
import json
import os
import platform
import re
import shutil
import tempfile
from dataclasses import asdict
from importlib.metadata import version as package_version
from pathlib import Path

from xauusd.data_pipeline.schema import MINUTE, floor, utc
from xauusd.data_pipeline.storage import digest, json_bytes

from .adapters import digest as sha256
from .adapters import read_source
from .aggregate import aggregate

QUARANTINE = "research-quarantine"
PRODUCTION = "production-eligible"
UNQUALIFIED = "NO QUALIFIED PROVIDER"
OUTPUTS = {"observations.jsonl", "M1.jsonl", "M5.jsonl", "M15.jsonl"}
SCHEMA = "phase02b-int/v1"


def jsonl(rows):
    return b"".join(json_bytes(row) + b"\n" for row in rows)


def build(inputs, start, as_of, commit):
    """Build one feed/kind per publication from nonoverlapping immutable partitions."""
    start, as_of = utc(start), utc(as_of)
    if not re.fullmatch("[0-9a-f]{40}", commit) or not start < as_of or not inputs:
        raise ValueError("explicit code commit, inputs and valid UTC coverage required")
    first = inputs[0][1]
    identity_keys = ("provider", "feed", "original_symbol", "kind", "precision",
                     "tick_size", "synthetic", "format")
    identity = {key: getattr(first, key) for key in identity_keys} | {"instrument": "XAUUSD"}
    checksums = set()
    partitions = []
    all_records = []
    for path, source in inputs:
        if any(getattr(source, key) != identity[key] for key in identity_keys):
            raise ValueError("mixed source identity or format")
        if source.sha256 in checksums:
            raise ValueError("repeated source checksum")
        checksums.add(source.sha256)
        rows, duplicates = read_source(path, source)
        if rows:
            all_records.append(rows)
        partitions.append({**asdict(source), "source_rows": len(rows) + duplicates,
                           "identical_duplicates_dropped": duplicates})
    all_records.sort(key=lambda rows: rows[0]["timestamp_utc"])
    for left, right in zip(all_records, all_records[1:]):
        if left[-1]["timestamp_utc"] >= right[0]["timestamp_utc"]:
            raise ValueError("overlapping or conflicting source partitions")
    kind = first.kind
    records = [row for partition in all_records for row in partition
               if start <= row["timestamp_utc"] < as_of
               and (kind == "tick" or row["timestamp_utc"] + MINUTE <= as_of)]
    if not records:
        raise ValueError("no observations in requested window")
    output = {"observations.jsonl": jsonl(records)}
    metrics = {}
    for frame in (1, 5, 15):
        bars = aggregate(records, kind, start, as_of, frame)
        label = f"M{frame}"
        output[f"{label}.jsonl"] = jsonl(bars)
        step = frame * MINUTE
        aligned_start = floor(start, frame)
        if aligned_start < start:
            aligned_start += step
        expected = max(0, (floor(as_of, frame) - aligned_start) // step)
        metrics[label] = {"closed_bars": len(bars),
                          "missing_utc_grid_bars": expected - len(bars),
                          "partial_grid_bars": sum(not b["grid_complete"] for b in bars),
                          "verified_complete_bars": 0}
    details = {
        "schema_version": SCHEMA, "identity": identity, "code_commit_sha": commit,
        "runtime": {"python": platform.python_version(), "tzdata": package_version("tzdata")},
        "sources": sorted(partitions, key=lambda item: item["sha256"]),
        "transformation": {"frames": [1, 5, 15], "interval": "[start,end)",
                           "calendar": "unverified", "availability_latency_seconds": 0},
        "requested_coverage": {"start_inclusive": start, "as_of_exclusive": as_of},
        "observed_coverage": {"first_timestamp": records[0]["timestamp_utc"],
                              "last_timestamp": records[-1]["timestamp_utc"]},
        "quality": {"observations": len(records), "bars": metrics},
        "output_checksums": {name: sha256(data) for name, data in output.items()},
        "reproduce": "Run python -m tools.phase02b_int with the pinned commit, matching "
                     "runtime, requested coverage, source receipts and checksum-matched inputs. "
                     "See reports/PHASE_02B_INT_ARCHITECTURE.md for arguments.",
    }
    return details, output


def eligibility(details, evidence, trusted_sha256):
    """Trust is configured outside the dataset by the authority operating publication."""
    if evidence is None and trusted_sha256 is None:
        return QUARANTINE, UNQUALIFIED
    expected = {"decision": "QUALIFIED", "dataset_content_sha256": digest(details),
                "provider": details["identity"]["provider"], "feed": details["identity"]["feed"],
                "instrument": details["identity"]["instrument"]}
    if (details["identity"]["synthetic"] is not False or not isinstance(evidence, dict)
            or evidence.keys() != expected.keys() | {"qualification_record"}
            or any(evidence.get(key) != value for key, value in expected.items())
            or not isinstance(evidence.get("qualification_record"), str)
            or not evidence["qualification_record"].strip()
            or digest(evidence) != trusted_sha256):
        raise ValueError("missing, invalid or inconsistent trusted qualification evidence")
    return PRODUCTION, "QUALIFIED"


def verify(path, *, trusted_sha256=None, expected_version=None):
    manifest = json.loads((path / "manifest.json").read_bytes())
    details, evidence = manifest["dataset"], manifest["qualification_evidence"]
    namespace, status = eligibility(details, evidence, trusted_sha256)
    payload = {"dataset": details, "qualification_evidence": evidence,
               "namespace": namespace, "provider_qualification": status,
               "dataset_eligibility": namespace}
    version = digest(payload)
    if (manifest != {**payload, "version": version} or path.name != version
            or (expected_version is not None and expected_version != version)
            or path.parent.name != namespace or details["schema_version"] != SCHEMA
            or set(details["output_checksums"]) != OUTPUTS
            or {item.name for item in path.iterdir()} != OUTPUTS | {"manifest.json"}):
        raise ValueError("invalid manifest, version, namespace or file inventory")
    for name, checksum in details["output_checksums"].items():
        if sha256((path / name).read_bytes()) != checksum:
            raise ValueError(f"output checksum mismatch: {name}")
    return manifest


def fsync_directory(path):
    fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(root, inputs, start, as_of, commit, *, evidence=None, trusted_sha256=None):
    details, output = build(inputs, start, as_of, commit)
    namespace, status = eligibility(details, evidence, trusted_sha256)
    payload = {"dataset": details, "qualification_evidence": evidence,
               "namespace": namespace, "provider_qualification": status,
               "dataset_eligibility": namespace}
    version = digest(payload)
    parent = root / namespace
    parent.mkdir(parents=True, exist_ok=True)
    fsync_directory(root)
    destination = parent / version
    output["manifest.json"] = json_bytes({**payload, "version": version}) + b"\n"
    with (parent / ".publication.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for stale in parent.glob(".partial-*"):
            if stale.is_dir() and not stale.is_symlink():
                shutil.rmtree(stale)
        if destination.exists():
            verify(destination, trusted_sha256=trusted_sha256)
            fsync_directory(parent)
            return destination
        staged = Path(tempfile.mkdtemp(dir=parent, prefix=".partial-"))
        try:
            for name, data in output.items():
                with (staged / name).open("xb") as stream:
                    stream.write(data)
                    stream.flush()
                    os.fsync(stream.fileno())
            fsync_directory(staged)
            staged.rename(destination)
            fsync_directory(parent)
        finally:
            if staged.exists():
                shutil.rmtree(staged)
    return destination
