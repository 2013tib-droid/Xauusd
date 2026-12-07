"""Track B — data integrity of sealed HDR2 days produced by the actual exporter in stage Bounded."""
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil

import pyarrow.parquet as pq
import pytest

import lsiqa
from lsiqa import GB, Probe

from scripts.low_storage import partition as part_mod
from scripts.low_storage.partition import convert, load_partition
from scripts.low_storage.storage import Admission, StorageError

pytestmark = pytest.mark.skipif(not shutil.which("javac"), reason="JDK required")
DAY = "2020-01-15"


@pytest.fixture
def lab(tmp_path):
    for name in ("sys", "root", "cache", "out", "out2"):
        (tmp_path / name).mkdir()
    return tmp_path


def export(lab, folder, ticks=None, day=DAY, hour_bytes=8192, staging=10**8, **kw):
    result = lsiqa.run_bounded(lab / "root", folder, day, lab / "sys", lab / "cache", staging, 10**7, hour_bytes,
                               lsiqa.adversarial_day(day) if ticks is None else ticks, **kw)
    return lab / "root" / folder, result


def admit(lab, dest="out", free=500 * GB):
    return Admission(lab / "sys", lab / dest, lab / "cache", 10**9, 10**8, Probe({lab: ("v", free)}))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tree(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(Path(root).rglob("*"))
            if p.is_file() and p.name != ".capture.lock"}


# ---------------------------------------------------------------- receipt compatibility and exact parity

def test_exporter_receipts_accepted_and_parquet_is_exact(lab):
    raw, result = export(lab, "d1")
    assert result["calls"] == 24
    commitment = raw.with_name(raw.name + ".jforex-commitment")
    before = tree(lab / "root")
    manifest = convert(raw, lab / "out", admit(lab), 10**7)
    assert tree(lab / "root") == before                    # originals untouched
    source = lsiqa.raw_ticks(raw)
    assert manifest["rows"] == len(source) == len(lsiqa.adversarial_day(DAY))
    table = pq.read_table(lab / "out" / f"{DAY}.parquet")
    assert [str(f.type) for f in table.schema] == ["int64", "int64", "int64", "string", "string", "string", "string"]
    rows = table.to_pylist()
    # exact lexeme / order / multiplicity parity, independently of the candidate reader
    assert [(str(r["epoch_ms"]), r["bid"], r["ask"], r["bid_volume"], r["ask_volume"]) for r in rows] == source
    # millisecond precision survives (adjacent milliseconds and last ms of day)
    stamps = [r["epoch_ms"] for r in rows]
    base = lsiqa.ms(f"{DAY}T00:00:00+00:00")
    assert stamps[:4] == [base, base, base, base + 1] and stamps[-1] == base + lsiqa.DAY_MS - 1
    # hour ownership and per-hour ordinal
    for r in rows:
        assert r["hour_start_ms"] == r["epoch_ms"] - (r["epoch_ms"] % lsiqa.HOUR_MS)
    ordinals = {}
    for r in rows:
        ordinals.setdefault(r["hour_start_ms"], []).append(r["source_row"])
    assert all(v == list(range(len(v))) for v in ordinals.values())
    # bid/ask and volume lexemes as Java rendered them (no float reformatting)
    lexemes = {r["bid_volume"] for r in rows} | {r["ask_volume"] for r in rows} | {r["bid"] for r in rows}
    assert {"1.0E-4", "1234567.0", "1.0E-7", "1930.3000000000002", "0.0"} <= lexemes
    # manifest custody covers every original file with exact digests
    custody = {c["path"]: c["sha256"] for c in manifest["custody"]}
    expected = {f"{raw.name}/{k}": v for k, v in tree(raw).items()}
    expected |= {f"{commitment.name}/{k}": v for k, v in tree(commitment).items()}
    assert custody == expected
    assert manifest["partition"]["sha256"] == sha(lab / "out" / f"{DAY}.parquet")
    assert manifest["coverage_qualified"] is False
    assert [h["coverage_status"] for h in manifest["hours"]].count("OBSERVED") == 4
    assert all("\\" not in json.dumps(manifest) for _ in [0])


def test_utc_day_boundaries_owned_by_correct_day(lab):
    d1 = lsiqa.adversarial_day("2020-01-15")
    d2 = lsiqa.adversarial_day("2020-01-16")
    raw1, _ = export(lab, "a", ticks=d1 + d2, day="2020-01-15")     # vendor stream includes next day
    raw2, _ = export(lab, "b", ticks=d1 + d2, day="2020-01-16")
    m1 = convert(raw1, lab / "out", admit(lab), 10**7)
    m2 = convert(raw2, lab / "out", admit(lab), 10**7)
    assert (m1["rows"], m2["rows"]) == (len(d1), len(d2))
    t1 = pq.read_table(lab / "out" / "2020-01-15.parquet").column("epoch_ms").to_pylist()
    t2 = pq.read_table(lab / "out" / "2020-01-16.parquet").column("epoch_ms").to_pylist()
    assert max(t1) == lsiqa.ms("2020-01-16T00:00:00+00:00") - 1
    assert min(t2) == lsiqa.ms("2020-01-16T00:00:00+00:00")
    assert (m1["start_ms"], m1["end_ms"]) == (lsiqa.ms("2020-01-15T00:00:00+00:00"), min(t2))


# ---------------------------------------------------------------- sealed artifact validation

def _first_observed_csv(raw):
    return sorted(p for p in raw.glob("*.csv") if p.stat().st_size > 40)[0]


def _mutate_same_size(raw):
    path = _first_observed_csv(raw)
    data = bytearray(path.read_bytes())
    i = data.index(b"1930.01")
    data[i + 6] = ord("2")
    path.write_bytes(bytes(data))


def _receipt_count(raw):
    path = sorted(p for p in raw.glob("*.receipt"))[0]
    fields = path.read_text().strip().split(",")
    fields[2] = str(int(fields[2]) + 1)
    path.write_text(",".join(fields) + "\n")


def _drop_seal(raw):
    sorted(raw.glob("*.sealed"))[3].unlink()


def _drop_commit(raw):
    store = raw.with_name(raw.name + ".jforex-commitment")
    sorted(store.glob("*.committed"))[5].unlink()


def _extra(raw):
    (raw / "9999999999999_9999999999999.csv").write_text("epoch_ms,bid,ask,bid_volume,ask_volume\n")


def _symlink(raw):
    path = _first_observed_csv(raw)
    copy = raw.parent / "elsewhere.csv"
    shutil.copy2(path, copy)
    path.unlink()
    path.symlink_to(copy)


def _scope(raw):
    scope = raw.with_name(raw.name + ".jforex-commitment") / "scope"
    scope.write_bytes(scope.read_bytes().replace(b"stage=Bounded", b"stage=Pilot"))


def _no_store(raw):
    shutil.rmtree(raw.with_name(raw.name + ".jforex-commitment"))


def _reseal_forgery(raw):
    """Consistently rewrite one hour (csv, receipt, seal, intent) without fixing the hash chain."""
    path = _first_observed_csv(raw)
    data = path.read_bytes().replace(b"1930.01,", b"1930.02,")
    path.write_bytes(data)
    stem = path.stem
    receipt = raw / f"{stem}.receipt"
    fields = receipt.read_text().strip().split(",")
    fields[5], fields[6] = str(len(data)), hashlib.sha256(data).hexdigest()
    text = ",".join(fields) + "\n"
    for target in (receipt, raw / f"{stem}.sealed",
                   raw.with_name(raw.name + ".jforex-commitment") / f"{stem}.prepared"):
        target.write_text(text)


def _incomplete_day(raw):
    pass  # produced by stopping the exporter early (see parametrization)


@pytest.mark.parametrize("tamper", [_mutate_same_size, _receipt_count, _drop_seal, _drop_commit, _extra,
                                    _symlink, _scope, _no_store, _reseal_forgery])
def test_altered_custody_refused_without_output(lab, tamper):
    raw, _ = export(lab, "t")
    tamper(raw)
    with pytest.raises((ValueError, OSError, KeyError)):
        convert(raw, lab / "out", admit(lab), 10**7)
    assert not [p for p in (lab / "out").iterdir() if p.name != ".capture.lock"]


def test_missing_hours_refused(lab):
    raw, result = export(lab, "short", mode="stopafter=20")
    assert result["calls"] == 20
    with pytest.raises(ValueError, match="Complete sealed UTC day"):
        convert(raw, lab / "out", admit(lab), 10**7)


def test_out_of_window_vendor_rows_refused(lab):
    ticks = lsiqa.adversarial_day(DAY) + [(lsiqa.ms(f"{DAY}T01:00:00+00:00"), 1930.0, 1930.5, 1.0, 1.0)]
    raw, result = export(lab, "leak", ticks=ticks, mode="leak")
    receipt = sorted(raw.glob("*.receipt"))[0].read_text()
    assert "UNEXPECTED_OUT_OF_WINDOW_ROWS" in receipt
    with pytest.raises(ValueError, match="anomalous|Complete"):
        convert(raw, lab / "out", admit(lab), 10**7)


# ---------------------------------------------------------------- restart, duplicates, interrupted conversion

def test_idempotent_and_duplicate_day_conflict(lab):
    raw, _ = export(lab, "first")
    m = convert(raw, lab / "out", admit(lab), 10**7)
    assert convert(raw, lab / "out", admit(lab), 10**7) == m
    other, _ = export(lab, "second")                    # second capture of the same UTC day
    with pytest.raises(ValueError, match="conflict"):
        convert(other, lab / "out", admit(lab), 10**7)
    assert (lab / "out" / f"{DAY}.json").read_bytes() == part_mod.canonical(m)


def test_existing_manifest_or_partition_tamper_refused(lab):
    raw, _ = export(lab, "x")
    convert(raw, lab / "out", admit(lab), 10**7)
    manifest = lab / "out" / f"{DAY}.json"
    original = manifest.read_bytes()
    manifest.write_bytes(original.replace(b'"rows":14', b'"rows":13'))
    with pytest.raises(ValueError):
        convert(raw, lab / "out", admit(lab), 10**7)
    manifest.write_bytes(original)
    final = lab / "out" / f"{DAY}.parquet"
    good = final.read_bytes()
    # substitute a valid Parquet of different content
    other, _ = export(lab, "y", ticks=lsiqa.adversarial_day(DAY)[:3])
    convert(other, lab / "out2", admit(lab, "out2"), 10**7)
    final.write_bytes((lab / "out2" / f"{DAY}.parquet").read_bytes())
    with pytest.raises(ValueError):
        convert(raw, lab / "out", admit(lab), 10**7)
    final.write_bytes(good)
    convert(raw, lab / "out", admit(lab), 10**7)


class Crash(BaseException):
    pass


@pytest.mark.parametrize("after_bytes", [1, 4, 200, 2000])
def test_interrupted_conversion_restart_matches_clean(lab, monkeypatch, after_bytes):
    raw, _ = export(lab, "c")
    clean = convert(raw, lab / "out2", admit(lab, "out2"), 10**7)
    original = part_mod.LimitedOutput.write
    state = {"written": 0}

    def crashing(self, data):
        if state["written"] + len(data) >= after_bytes:
            raise Crash()
        state["written"] += len(data)
        return original(self, data)

    monkeypatch.setattr(part_mod.LimitedOutput, "write", crashing)
    with pytest.raises(Crash):
        convert(raw, lab / "out", admit(lab), 10**7)
    assert not (lab / "out" / f"{DAY}.json").exists() and not (lab / "out" / f"{DAY}.parquet").exists()
    monkeypatch.setattr(part_mod.LimitedOutput, "write", original)
    again = convert(raw, lab / "out", admit(lab), 10**7)
    assert again["rows"] == clean["rows"] and again["custody"] == clean["custody"]
    assert pq.read_table(lab / "out" / f"{DAY}.parquet") == pq.read_table(lab / "out2" / f"{DAY}.parquet")


def test_crash_between_partition_rename_and_manifest(lab, monkeypatch):
    raw, _ = export(lab, "r")
    calls = []
    original = part_mod.durable

    def crash(path, data):
        calls.append(path)
        raise Crash()

    monkeypatch.setattr(part_mod, "durable", crash)
    with pytest.raises(Crash):
        convert(raw, lab / "out", admit(lab), 10**7)
    assert (lab / "out" / f"{DAY}.parquet").exists() and not (lab / "out" / f"{DAY}.json").exists()
    # corrupt the orphan final partition: restart must refuse, never publish
    final = lab / "out" / f"{DAY}.parquet"
    good = final.read_bytes()
    final.write_bytes(good[:-10] + b"\0" * 10)
    monkeypatch.setattr(part_mod, "durable", original)
    with pytest.raises(Exception):
        convert(raw, lab / "out", admit(lab), 10**7)
    assert not (lab / "out" / f"{DAY}.json").exists()
    final.write_bytes(good)
    assert convert(raw, lab / "out", admit(lab), 10**7)["rows"] == 14


def test_falling_free_space_refuses_mid_write(lab):
    raw, _ = export(lab, "f", ticks=[(lsiqa.ms(f"{DAY}T03:00:00+00:00") + i, 1930 + i / 1000, 1931 + i / 1000,
                                       1.0, 1.0) for i in range(3000)], hour_bytes=10**6)
    # generous for the opening admission, then the volume fills (other writer)
    readings = {"n": 0}

    def falling(_):
        readings["n"] += 1
        return ("v", 500 * GB if readings["n"] <= 6 else 20 * GB + 1000)

    policy = Admission(lab / "sys", lab / "out", lab / "cache", 10**9, 10**8, falling)
    with pytest.raises(StorageError):
        convert(raw, lab / "out", policy, 10**7)
    assert not (lab / "out" / f"{DAY}.json").exists() and not (lab / "out" / f"{DAY}.parquet").exists()
    assert convert(raw, lab / "out", admit(lab), 10**7)["rows"] == 3000


def test_real_enospc_then_restart(tmp_path):
    """Actual disk exhaustion on a real tmpfs after admission; restart after space is freed."""
    import subprocess
    vol = tmp_path / "vol"
    vol.mkdir()
    if os.name != "posix" or subprocess.run(["mount", "-t", "tmpfs", "-o", "size=1m", "tmpfs", str(vol)],
                                           capture_output=True).returncode:
        pytest.skip("tmpfs mount unavailable")
    try:
        for name in ("sys", "root", "cache"):
            (tmp_path / name).mkdir()
        out = vol / "out"
        out.mkdir()
        ticks = [(lsiqa.ms(f"{DAY}T03:00:00+00:00") + i, 1930 + (i * 7919 % 1000) / 1000, 1931.5,
                  i % 97 + 0.5, 1.0) for i in range(40000)]
        raw, _ = export(tmp_path, "big", ticks=ticks, hour_bytes=2 * 10**6, staging=10**9)
        filler = vol / "filler"
        filler.write_bytes(b"\0" * (1024 * 1024 - 64 * 1024))     # leave ~64 KiB on the real volume
        # admission is deliberately generous here: this exercises the OS failure path, not admission
        policy = Admission(tmp_path / "sys", out, tmp_path / "cache", 10**9, 10**8,
                           Probe({tmp_path: ("v", 500 * GB)}))
        with pytest.raises(OSError):
            convert(raw, out, policy, 10**8)
        assert not (out / f"{DAY}.json").exists() and not (out / f"{DAY}.parquet").exists()
        filler.unlink()
        assert convert(raw, out, policy, 10**8)["rows"] == 40000
    finally:
        subprocess.run(["umount", str(vol)])


def test_parquet_peak_limit_enforced(lab):
    raw, _ = export(lab, "p")
    with pytest.raises(OSError, match="peak"):
        convert(raw, lab / "out", admit(lab), 300)
    assert not (lab / "out" / f"{DAY}.json").exists() and not (lab / "out" / f"{DAY}.parquet").exists()


def test_load_partition_detects_swapped_file(lab):
    raw, _ = export(lab, "s")
    convert(raw, lab / "out", admit(lab), 10**7)
    entry = {"path": f"{DAY}.json", "sha256": sha(lab / "out" / f"{DAY}.json")}
    load_partition(lab / "out", entry)
    with pytest.raises(ValueError):
        load_partition(lab / "out", {**entry, "sha256": "0" * 64})
    final = lab / "out" / f"{DAY}.parquet"
    data = final.read_bytes()
    final.write_bytes(data[:100] + bytes([data[100] ^ 1]) + data[101:])
    with pytest.raises(ValueError):
        load_partition(lab / "out", entry)


# ---------------------------------------------------------------- targeted tests added after mutation triage

def test_writer_corruption_caught_by_readback_compare(lab, monkeypatch):
    """P1: the Parquet readback comparison must catch a row altered on the write path only."""
    raw, _ = export(lab, "w")
    original = part_mod.raw_rows
    passes = {"n": 0}

    def altered(path, start, stop):
        rows = list(original(path, start, stop))
        if passes["n"] < 24 and rows:
            rows[0] = {**rows[0], "bid": rows[0]["bid"] + "1"}
        passes["n"] += 1
        yield from rows

    monkeypatch.setattr(part_mod, "raw_rows", altered)
    with pytest.raises(ValueError, match="differs from raw"):
        convert(raw, lab / "out", admit(lab), 10**7)
    assert not (lab / "out" / f"{DAY}.json").exists()


def test_custody_change_during_conversion_refused(lab, monkeypatch):
    """P5: a custody file changed while the partition is written must block the manifest."""
    raw, _ = export(lab, "m")
    original = part_mod.LimitedOutput.write
    session = raw / "session.txt"

    def touching(self, data):
        if session.read_bytes().endswith(b"\n"):
            session.write_bytes(session.read_bytes() + b"x")
        return original(self, data)

    monkeypatch.setattr(part_mod.LimitedOutput, "write", touching)
    with pytest.raises(ValueError, match="Custody changed"):
        convert(raw, lab / "out", admit(lab), 10**7)
    assert not (lab / "out" / f"{DAY}.json").exists()
