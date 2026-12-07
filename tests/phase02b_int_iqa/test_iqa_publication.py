"""IQA: atomisitas publikasi, fingerprint deterministik, partisi, dan gerbang kualifikasi."""
import json
import multiprocessing
import os
import shutil
from datetime import timedelta
from pathlib import Path

import pytest
from _iqa_common import SHA, START, make_receipt
from _reference import random_ticks, tick_csv

from tools.phase02b_int import publication
from tools.phase02b_int.adapters import digest as sha256
from tools.phase02b_int.publication import (PRODUCTION, QUARANTINE, build, publish, verify)
from xauusd.data_pipeline.storage import digest, json_bytes

MIN = timedelta(minutes=1)
END = START + 30 * MIN


def partitions(directory, *, synthetic=True, seed=0):
    directory.mkdir(parents=True, exist_ok=True)
    ticks = random_ticks(seed, START, 30, gap_prob=0)
    half = int((START + 15 * MIN).timestamp() * 1000)
    out = []
    for name, part in (("a.csv", [t for t in ticks if t[0] < half]),
                       ("b.csv", [t for t in ticks if t[0] >= half])):
        path = directory / name
        path.write_text(tick_csv(part))
        out.append((path, make_receipt(path, "jforex", "dukascopy", "tick", synthetic=synthetic)))
    return out


def tree(path):
    return {p.name: p.read_bytes() for p in sorted(path.iterdir())}


def test_fingerprint_independent_of_paths_and_input_order(tmp_path):
    a = publish(tmp_path / "r1", partitions(tmp_path / "x"), START, END, SHA)
    b = publish(tmp_path / "r2", partitions(tmp_path / "y")[::-1], START, END, SHA)
    assert a.name == b.name and tree(a) == tree(b)


def test_fingerprint_changes_with_any_input_byte(tmp_path):
    base = publish(tmp_path / "r", partitions(tmp_path / "x"), START, END, SHA)
    inputs = partitions(tmp_path / "y")
    path = inputs[0][0]
    path.write_text(path.read_text().replace("\n", "\r\n", 1))  # hanya akhir baris header
    changed = [(path, make_receipt(path, "jforex", "dukascopy", "tick")), inputs[1]]
    other = publish(tmp_path / "r", changed, START, END, SHA)
    assert other.name != base.name
    strip = lambda d: [{k: v for k, v in json.loads(line).items() if k != "constituents"}
                       for line in (d / "M15.jsonl").read_text().splitlines()]
    assert strip(base) == strip(other)  # harga sama; hanya lineage (raw_file_id) yang berubah


def test_limitation_fingerprint_is_runtime_bound(tmp_path, monkeypatch):
    """IQA-F05: versi dataset memuat versi Python dan tzdata. Data identik di
    runtime berbeda (mis. 3.12.3 vs 3.12.14) menghasilkan versi berbeda."""
    first, _ = build(partitions(tmp_path / "x"), START, END, SHA)
    monkeypatch.setattr(publication.platform, "python_version", lambda: "3.12.99")
    second, _ = build(partitions(tmp_path / "x"), START, END, SHA)
    assert first["output_checksums"] == second["output_checksums"]
    assert digest(first) != digest(second)


def _publish_worker(args):
    root, directory = args
    return str(publish(Path(root), partitions(Path(directory)), START, END, SHA))


def test_concurrent_identical_publishers_converge(tmp_path):
    root = tmp_path / "root"
    jobs = [(str(root), str(tmp_path / f"in{i}")) for i in range(6)]
    with multiprocessing.get_context("spawn").Pool(6) as pool:
        results = pool.map(_publish_worker, jobs)
    assert len(set(results)) == 1
    parent = root / QUARANTINE
    assert sorted(p.name for p in parent.iterdir()) == sorted(
        [Path(results[0]).name, ".publication.lock"])
    verify(Path(results[0]))


def _crash_worker(root, directory):
    def die(self, target):
        os._exit(17)  # crash tepat sebelum rename atomik
    Path.rename = die
    publish(Path(root), partitions(Path(directory)), START, END, SHA)


def test_crash_before_rename_leaves_no_visible_dataset_and_recovers(tmp_path):
    root = tmp_path / "root"
    ctx = multiprocessing.get_context("spawn")
    proc = ctx.Process(target=_crash_worker, args=(str(root), str(tmp_path / "in")))
    proc.start()
    proc.join()
    assert proc.exitcode == 17
    parent = root / QUARANTINE
    leftovers = [p.name for p in parent.iterdir() if p.name != ".publication.lock"]
    assert leftovers and all(name.startswith(".partial-") for name in leftovers)
    out = publish(root, partitions(tmp_path / "in"), START, END, SHA)
    assert sorted(p.name for p in parent.iterdir()) == sorted([out.name, ".publication.lock"])
    verify(out)


def test_tampered_publication_fails_closed_and_is_not_repaired(tmp_path):
    out = publish(tmp_path / "r", partitions(tmp_path / "x"), START, END, SHA)
    data = (out / "M15.jsonl").read_bytes()
    (out / "M15.jsonl").write_bytes(data.replace(b"2", b"3", 1))
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify(out)
    with pytest.raises(ValueError, match="checksum mismatch"):
        publish(tmp_path / "r", partitions(tmp_path / "x"), START, END, SHA)
    (out / "extra.txt").write_text("x")
    with pytest.raises(ValueError, match="inventory"):
        verify(out)


def test_limitation_quarantine_integrity_is_self_consistency_only(tmp_path):
    """IQA-F07: tanpa pin eksternal (expected_version), dataset karantina yang
    diubah lalu dihitung ulang checksum + versinya lolos verify()."""
    out = publish(tmp_path / "r", partitions(tmp_path / "x"), START, END, SHA)
    manifest = json.loads((out / "manifest.json").read_bytes())
    forged = (out / "M15.jsonl").read_bytes().replace(b"2", b"3", 1)
    (out / "M15.jsonl").write_bytes(forged)
    manifest["dataset"]["output_checksums"]["M15.jsonl"] = sha256(forged)
    payload = {k: v for k, v in manifest.items() if k != "version"}
    version = digest(payload)
    (out / "manifest.json").write_bytes(json_bytes({**payload, "version": version}) + b"\n")
    moved = out.parent / version
    shutil.move(out, moved)
    verify(moved)  # lolos
    with pytest.raises(ValueError):
        verify(moved, expected_version=out.name)  # pin eksternal menangkapnya


def evidence_for(details, **overrides):
    ev = {"decision": "QUALIFIED", "dataset_content_sha256": digest(details),
          "provider": details["identity"]["provider"], "feed": details["identity"]["feed"],
          "instrument": "XAUUSD", "qualification_record": "IQA mock review"} | overrides
    return ev, digest(ev)


def test_qualification_gate(tmp_path):
    real = partitions(tmp_path / "x", synthetic=False)
    details, _ = build(real, START, END, SHA)
    ev, pin = evidence_for(details)
    out = publish(tmp_path / "r", real, START, END, SHA, evidence=ev, trusted_sha256=pin)
    assert out.parent.name == PRODUCTION
    verify(out, trusted_sha256=pin)
    with pytest.raises(ValueError):
        verify(out)  # tanpa pin tepercaya
    for bad in ({"decision": "PROVISIONAL"}, {"feed": "other"},
                {"dataset_content_sha256": "0" * 64}):
        ev2, pin2 = evidence_for(details, **bad)
        with pytest.raises(ValueError):
            publish(tmp_path / "r2", real, START, END, SHA, evidence=ev2, trusted_sha256=pin2)
    with pytest.raises(ValueError):
        publish(tmp_path / "r3", real, START, END, SHA, evidence=ev, trusted_sha256="0" * 64)
    synth = partitions(tmp_path / "s")
    sd, _ = build(synth, START, END, SHA)
    ev3, pin3 = evidence_for(sd)
    with pytest.raises(ValueError):
        publish(tmp_path / "r4", synth, START, END, SHA, evidence=ev3, trusted_sha256=pin3)


def test_partition_overlap_touching_and_repeats(tmp_path):
    inputs = partitions(tmp_path / "x")
    build(inputs, START, END, SHA)  # bersentuhan (t_last < t_first berikutnya) → diterima
    with pytest.raises(ValueError, match="repeated source checksum"):
        build(inputs + inputs[:1], START, END, SHA)
    crlf = tmp_path / "x" / "a_crlf.csv"
    crlf.write_bytes(inputs[0][0].read_bytes().replace(b"\n", b"\r\n"))
    dup = (crlf, make_receipt(crlf, "jforex", "dukascopy", "tick"))
    with pytest.raises(ValueError, match="overlapping"):
        build(inputs + [dup], START, END, SHA)
    # Partisi yang terkandung (bukan bersebelahan) juga harus tertangkap.
    whole = tmp_path / "x" / "whole.csv"
    whole.write_text(tick_csv(random_ticks(0, START, 30, gap_prob=0)))
    inner = tmp_path / "x" / "inner.csv"
    inner.write_text(tick_csv(random_ticks(4, START + 10 * MIN, 2, gap_prob=0)))
    nested = [(p, make_receipt(p, "jforex", "dukascopy", "tick")) for p in (whole, inner)]
    with pytest.raises(ValueError, match="overlapping"):
        build(nested, START, END, SHA)


def test_window_bounds_and_empty_window(tmp_path):
    inputs = partitions(tmp_path / "x")
    with pytest.raises(ValueError, match="no observations"):
        build(inputs, END + 60 * MIN, END + 120 * MIN, SHA)
    with pytest.raises(ValueError):
        build(inputs, START, START, SHA)
    with pytest.raises(ValueError):
        build(inputs, START, END, "not-a-sha")
    with pytest.raises(ValueError):
        build(inputs, "2024-01-01T03:00:00+03:00", END, SHA)  # bukan UTC eksplisit
