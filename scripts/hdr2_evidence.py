"""Validate private, owner-reviewed evidence used by the HDR2 R1 pilot."""

from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import re


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def utc(value):
    result = datetime.fromisoformat(value)
    if result.utcoffset() != timedelta(0) or result.second or result.microsecond:
        raise ValueError("Evidence bounds must be minute-aligned UTC")
    return result


def interval(entry):
    start, end = utc(entry["start"]), utc(entry["end"])
    if start >= end:
        raise ValueError("Evidence interval is empty")
    return start, end


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate evidence identifier or JSON key: {key}")
        result[key] = value
    return result


def load_evidence(path, identity):
    """Check artifact integrity. The owner and independent QA review its authority."""
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    if data["schema"] != 1 or data["identity"] != identity or not data["revision"].strip():
        raise ValueError("Evidence schema, revision or feed identity mismatch")
    references = data["artifacts"]
    mapped = set()
    for digest_value, name in references.items():
        if not digest(digest_value) or Path(name).name != name:
            raise ValueError("Invalid local evidence artifact reference")
        artifact = path.parent / name
        if artifact.is_symlink() or not artifact.is_file() or name.casefold() in mapped:
            raise ValueError("Missing evidence artifact or conflicting file mapping")
        mapped.add(name.casefold())
        with artifact.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest_value:
                raise ValueError("Evidence artifact fingerprint mismatch")
    clock = data.get("clock", [])
    previous = None
    for entry in clock:
        start, end = interval(entry)
        if previous is not None and start < previous:
            raise ValueError("Overlapping or unsorted UTC clock intervals")
        previous = end
        if entry["season"] not in {"summer", "winter"}:
            raise ValueError("Invalid clock season")
        for key in ("source_offset_minutes", "request_offset_minutes"):
            if type(entry[key]) is not int or abs(entry[key]) > 14 * 60:
                raise ValueError("Invalid clock offset")
    if clock and {entry["season"] for entry in clock} != {"summer", "winter"}:
        raise ValueError("Historical clock evidence requires summer and winter coverage")
    for state in ("closures", "active_sessions"):
        for entry in data.get(state, []):
            interval(entry)
    coverage = data.get("coverage", {})
    for entry in coverage.values():
        if type(entry["row_count"]) is not int or entry["row_count"] <= 0 or not digest(entry["sha256"]):
            raise ValueError("Invalid independently evidenced chunk extent")
    for entry in [*clock, *data.get("closures", []), *data.get("active_sessions", []), *coverage.values()]:
        if entry["evidence"] not in references:
            raise ValueError("Missing supporting artifact")
    return data


def contains(entry, start, end):
    lower, upper = interval(entry)
    return lower <= start and end <= upper


def clock_for(evidence, start, end):
    """Return a mapping only for a fully covered, unambiguous window."""
    clock = evidence.get("clock", [])
    for entry in clock:
        if not contains(entry, start, end):
            continue
        for other in clock:
            if other is entry:
                continue
            a, b = interval(other)
            for field in ("source_offset_minutes", "request_offset_minutes"):
                shift = timedelta(minutes=entry[field])
                other_shift = timedelta(minutes=other[field])
                if shift != other_shift and (
                        end == a or (start + shift < b + other_shift and a + other_shift <= end + shift)):
                    return None
        return entry
    return None
