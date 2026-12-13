"""Model sintetis D-01/D-02. Tidak ada loader berkas atau jalur produksi."""
import codecs
from datetime import datetime, timedelta
from hashlib import sha256
import re

import pytest

WINDOWS = {
    "development": ("2020-01-01", "2023-01-01"),
    "validation": ("2023-01-01", "2025-01-01"),
}
HEADER = "<DATE>\t<TIME>\t<OPEN>\t<HIGH>\t<LOW>\t<CLOSE>\t<TICKVOL>\t<VOL>\t<SPREAD>"
ROW = "\t1.010000000000000001\t2.00\t0.900\t1.1000\t3\t0\t5\r\n"
FORMATS = {
    "UTF-8": (b"", "utf-8"),
    "UTF-8-BOM": (codecs.BOM_UTF8, "utf-8"),
    "UTF-16LE-BOM": (codecs.BOM_UTF16_LE, "utf-16-le"),
    "UTF-16BE-BOM": (codecs.BOM_UTF16_BE, "utf-16-be"),
}


def fixture(purpose, encoding):
    start, end = WINDOWS[purpose]
    day = start.replace("-", ".")
    text = HEADER + "\r\n" + day + "\t00:00:00" + ROW + day + "\t00:15:00" + ROW
    bom, codec = FORMATS[encoding]
    raw = bom + text.encode(codec)
    manifest = dict(dataset_id="fixture-" + purpose, source="synthetic",
                    timezone="UTC", encoding=encoding, schema_version="mt5-tab-v1",
                    start_utc=start, end_exclusive_utc=end, sha256=sha256(raw).hexdigest(),
                    row_count=2, purpose=purpose, qualification="synthetic",
                    provenance="tests/test_cloud4.py", access_policy=purpose,
                    timeframe="M15")
    return manifest, raw, text


def normalize(raw, encoding, purpose):
    bom, codec = FORMATS[encoding]
    if not raw.startswith(bom):
        raise ValueError("BOM")
    text = raw[len(bom):].decode(codec, errors="strict")
    lines = text.split("\r\n")
    if lines[0] != HEADER or lines[-1] or len(lines) < 3:
        raise ValueError("schema")
    start, end = map(datetime.fromisoformat, WINDOWS[purpose])
    previous = None
    for line in lines[1:-1]:
        fields = line.split("\t")
        if len(fields) != 9 or not re.fullmatch(
                r"[0-9]{4}\.[0-9]{2}\.[0-9]{2}\t[0-9]{2}:[0-9]{2}:[0-9]{2}",
                "\t".join(fields[:2])):
            raise ValueError("timestamp/schema")
        stamp = datetime.strptime(" ".join(fields[:2]), "%Y.%m.%d %H:%M:%S")
        if not start <= stamp or stamp + timedelta(minutes=15) >= end:
            raise ValueError("partition/availability")
        if previous is not None and stamp <= previous:
            raise ValueError("order")
        previous = stamp
        for index, value in enumerate(fields[2:]):
            pattern = r"[0-9]+(?:\.[0-9]+)?" if index < 4 else r"[0-9]+"
            if not re.fullmatch(pattern, value):
                raise ValueError("numeric")
    return text.encode("utf-8"), len(lines) - 2


def admit(manifest, role, grant, raw):
    # Role dan grant mensimulasikan masukan tepercaya dari luar manifest.
    if role not in ("development", "validation") or grant is not True:
        raise PermissionError("authorization")
    if type(manifest) is not dict or not isinstance(manifest.get("encoding"), str):
        raise PermissionError("metadata")
    encoding = manifest["encoding"]
    if encoding not in FORMATS:
        raise PermissionError("encoding")
    pinned, _, _ = fixture(role, encoding)
    if manifest != pinned or type(manifest["row_count"]) is not int:
        raise PermissionError("manifest/policy")
    if sha256(raw).hexdigest() != pinned["sha256"]:
        raise PermissionError("digest")
    result, count = normalize(raw, encoding, role)
    if count != pinned["row_count"]:
        raise PermissionError("row count")
    return result


@pytest.mark.parametrize("purpose", WINDOWS)
@pytest.mark.parametrize("encoding", FORMATS)
def test_lossless(purpose, encoding):
    manifest, raw, text = fixture(purpose, encoding)
    before = sha256(raw).digest()
    assert admit(manifest, purpose, True, raw) == text.encode("utf-8")
    assert sha256(raw).digest() == before


def test_deny_before_bytes():
    manifest, raw, _ = fixture("validation", "UTF-8")
    for key in manifest:
        missing = manifest.copy()
        del missing[key]
        for bad in (missing, dict(manifest, **{key: "unknown"})):
            with pytest.raises(PermissionError):
                admit(bad, "validation", True, None)
    for role in ("development", "holdout", "quarantine", "unqualified", None):
        with pytest.raises(PermissionError):
            admit(manifest, role, True, None)
        with pytest.raises(PermissionError):
            admit(dict(manifest, purpose=role), "validation", True, None)
    for grant in (False, None, 1, "yes"):
        with pytest.raises(PermissionError):
            admit(manifest, "validation", grant, None)
    with pytest.raises(PermissionError, match="digest"):
        admit(manifest, "validation", True, raw + b"x")


@pytest.mark.parametrize("old,new", [
    ("<HIGH>", "<LOW>"), ("2023.01.01", "01/02/2023"),
    ("2023.01.01", "2023.02.30"), ("00:15:00", "00:00:00"),
    ("00:00:00", "00:30:00"), ("1.1000", "NaN"),
    ("2023.01.01\t00:15:00", "2025.01.01\t00:00:00"),
    ("2023.01.01\t00:15:00", "2024.12.31\t23:45:00"),
    ("2023.01.01", "2022.12.31"), ("2023.01.01", "2026.12.01"),
])
def test_reject_rows(old, new):
    _, _, text = fixture("validation", "UTF-8")
    with pytest.raises(ValueError):
        normalize(text.replace(old, new).encode(), "UTF-8", "validation")


@pytest.mark.parametrize("raw,encoding", [
    (b"\xff", "UTF-8"), (b"\xff\xfe\x01", "UTF-16LE-BOM"),
    (b"\xfe\xff", "UTF-16LE-BOM"), (b"", "UTF-8-BOM"),
    (codecs.BOM_UTF8 + HEADER.encode(), "UTF-8"),
    (HEADER.encode("utf-16-le"), "UTF-16LE-BOM"),
])
def test_invalid_encoding(raw, encoding):
    with pytest.raises(ValueError):
        normalize(raw, encoding, "development")


def test_schema():
    import json
    from pathlib import Path

    validator = pytest.importorskip("jsonschema").Draft202012Validator
    path = Path(__file__).resolve().parents[1] / "schemas/cloud4-bars.schema.json"
    schema = json.loads(path.read_text(encoding="utf-8"))
    validator.check_schema(schema)
    check = validator(schema)
    for purpose in WINDOWS:
        manifest, _, _ = fixture(purpose, "UTF-8")
        check.validate(manifest)
        for change in ({"start_utc": "2019-01-01"}, {"sha256": "x"},
                       {"access_policy": "holdout"}, {"path": "extra"}):
            assert not check.is_valid(dict(manifest, **change))
    for purpose in ("holdout", "quarantine", "unqualified"):
        locked = purpose == "holdout"
        denied = dict(manifest, purpose=purpose, access_policy="deny", row_count=None,
                      qualification="locked" if locked else purpose,
                      start_utc="2025-01-01" if locked else None,
                      end_exclusive_utc="2026-12-01" if locked else None)
        check.validate(denied)
        assert not check.is_valid(dict(denied, row_count=1))


@pytest.mark.parametrize("purpose", WINDOWS)
def test_m15_availability_cut(purpose):
    start, end = map(datetime.fromisoformat, WINDOWS[purpose])
    _, _, text = fixture(purpose, "UTF-8")
    original = start.strftime("%Y.%m.%d") + "\t00:15:00"

    def shifted(minutes):
        stamp = end - timedelta(minutes=minutes)
        return text.replace(original, stamp.strftime("%Y.%m.%d\t%H:%M:%S")).encode()

    assert normalize(shifted(30), "UTF-8", purpose) == (shifted(30), 2)
    with pytest.raises(ValueError, match="partition/availability"):
        normalize(shifted(15), "UTF-8", purpose)
