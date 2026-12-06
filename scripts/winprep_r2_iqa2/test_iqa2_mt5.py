"""Second independent adversarial suite for HDR2 WINPREP R2 (MT5 side).

Written for the Phase 02B-HDR2-WINPREP-R2 independent delta QA. It imports no
candidate-authored or earlier-QA test helper. Every fixture here is synthetic:
the provider is a Python callable standing in for the worker, no MT5 SDK is
loaded, no broker is contacted and no credential exists.

The fixture is a realistic completed Pilot: stage Pilot, 2023-03-13 14:00-15:00
UTC, four 15-minute m1 windows, each OBSERVED (two identical reads, clock evidence
and independent coverage evidence), so the operation outcome is COMPLETE.

Refusal contract checked by ``assert_refused`` for every tamper case:
  * verify_chain, inventory, replay (mt5_sources) and resume each raise;
  * the mocked provider is never called;
  * every artifact byte and every retained ledger row is unchanged.
"""

from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import types

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts import validate_broker_history as vb
from scripts.windows import inventory as inv

START = datetime(2023, 3, 13, 14, 0, tzinfo=UTC)
CHUNK = 15
WINDOWS = 4
COMMON = {"terminal": "C:/synthetic/terminal64.exe", "server": "Synthetic-Demo",
          "symbol": "GOLD", "approval": "ACQUIRE-BOUNDED-PILOT"}
DTYPE = np.dtype([("time", "<i8"), ("open", "<f8"), ("high", "<f8"), ("low", "<f8"),
                  ("close", "<f8"), ("tick_volume", "<u8"), ("spread", "<i4"), ("real_volume", "<u8")])
CLOCK = {"start": START.isoformat(), "end": (START + timedelta(hours=1)).isoformat(),
         "source_offset_minutes": 0, "request_offset_minutes": 0, "evidence": "iqa2-synthetic-clock"}
REFUSAL = (ValueError, KeyError, OSError)


# --------------------------------------------------------------------------- fixtures

def synthetic_rows(lower, upper, bump=0):
    minutes = int((upper - lower).total_seconds() // 60)
    rows = []
    for index in range(minutes):
        price = 1900.0 + index * 0.25 + bump
        rows.append((int(lower.timestamp()) + 60 * index, price, price + 1, price - 1, price + 0.5,
                     10 + index, 20, 0))
    return np.array(rows, dtype=DTYPE)


class Feed:
    """Stand-in for the worker. Deterministic per window unless ``drift``."""

    def __init__(self, drift=False):
        self.calls = []
        self.drift = drift

    def __call__(self, request, _timeout):
        assert request["action"] == "capture"
        lower = datetime.fromisoformat(request["start"])
        upper = datetime.fromisoformat(request["end"])
        self.calls.append(request["start"])
        rows = synthetic_rows(lower, upper, len(self.calls) if self.drift else 0)
        return mt.save_rows(rows, request["kind"], lower, upper, Path(request["stage"]), request.get("mapping"))


class Recorder:
    """Provider that must never be reached. Records instead of raising so the
    exporter's own refusal, not this stub, decides the outcome."""

    def __init__(self):
        self.calls = []

    def __call__(self, request, _timeout):
        self.calls.append(request.get("start"))
        return {"status": "DISCONNECTED"}


def pilot_plan(root, scratch):
    end = START + timedelta(minutes=CHUNK * WINDOWS)
    coverage = {}
    probe = Path(scratch) / "coverage.csv.part"
    for index in range(WINDOWS):
        lower = START + timedelta(minutes=CHUNK * index)
        upper = lower + timedelta(minutes=CHUNK)
        key = f"{lower:%Y%m%dT%H%MZ}_{upper:%Y%m%dT%H%MZ}_m1"
        result = mt.save_rows(synthetic_rows(lower, upper), "m1", lower, upper, probe, CLOCK)
        coverage[key] = {"row_count": result["row_count"], "sha256": result["sha256"]}
        probe.unlink()
    return {"schema": mt.SCHEMA, "action": "acquire", "stage": "Pilot", "start": START.isoformat(),
            "end": end.isoformat(), "chunk_minutes": CHUNK, "kinds": ["m1"],
            "destination": str(root), "terminal": COMMON["terminal"],
            "identity": {"symbol": "GOLD", "server": "Synthetic-Demo"},
            "evidence": {"revision": "iqa2", "clock": [CLOCK], "coverage": coverage}}


def ledger_path(root):
    """R2 retained ledger path; computed locally so this suite also runs on R1."""
    return root.with_name(root.name + ".mt5-commitment.sqlite")


def keys(plan):
    return [key for key, *_ in mt.jobs(plan)]


def run(root, plan, runner, resume):
    return mt.acquire(root, plan, COMMON, 60, 2, resume, {"synthetic": True}, runner=runner)


@pytest.fixture
def pilot(tmp_path):
    root = tmp_path / "pilot"
    root.mkdir()
    plan = pilot_plan(root, tmp_path)
    feed = Feed()
    summary = run(root, plan, feed, False)
    assert summary["outcome"] == "COMPLETE", summary
    assert len(feed.calls) == 2 * WINDOWS
    return root, plan


def ledger_rows(root):
    path = ledger_path(root)
    if not path.is_file() or path.is_symlink():
        return None
    try:
        with sqlite3.connect(path.absolute().as_uri() + "?mode=ro", uri=True) as db:
            return tuple(tuple(db.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall())
                         for table in ("operation", "history", "pending"))
    except sqlite3.Error:
        return ("unreadable", hashlib.sha256(path.read_bytes()).hexdigest())


def tree(root):
    found = {}
    if root.exists():
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.name != ".capture.lock":
                found[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    ledger = ledger_path(root)
    found["<ledger-file>"] = (hashlib.sha256(ledger.read_bytes()).hexdigest()
                              if ledger.is_file() and not ledger.is_symlink() else None)
    return found


def surfaces(root, plan, recorder):
    return {
        "verify_chain": lambda: mt.verify_chain(root, plan),
        "inventory": lambda: inv.inventory(root, "mt5"),
        "replay": lambda: list(vb.mt5_sources(root, "m1", Counter())),
        "resume": lambda: run(root, plan, recorder, True),
    }


def assert_refused(root, plan, skip=()):
    before, rows = tree(root), ledger_rows(root)
    recorder = Recorder()
    for name, check in surfaces(root, plan, recorder).items():
        if name in skip:
            continue
        with pytest.raises(REFUSAL):
            check()
        assert recorder.calls == [], f"{name} reached the provider"
        assert tree(root) == before, f"{name} changed artifact or ledger bytes"
        assert ledger_rows(root) == rows, f"{name} changed retained rows"


def drop_window(root, key, receipt=True, anchor=True, snapshots=True):
    marker = mt.checkpoint(root, key)
    if receipt:
        marker.unlink()
    if anchor:
        marker.with_suffix(".chain").unlink()
    if snapshots:
        for path in (root / "raw").glob(key + ".*.csv"):
            path.unlink()


def rewrite_ledger(root, transform):
    """Store-only rewrite with the chain recomputed exactly as the exporter does."""
    path = ledger_path(root)
    with sqlite3.connect(path) as db:
        scope, = db.execute("SELECT scope FROM operation").fetchone()
        history = [list(row[1:3]) for row in db.execute(
            "SELECT generation, window, receipt FROM history ORDER BY generation")]
        history = transform(history)
        db.execute("DELETE FROM history")
        previous = scope
        for generation, (window, receipt) in enumerate(history, 1):
            head = mt.plan_digest([generation, window, receipt, previous])
            db.execute("INSERT INTO history VALUES (?, ?, ?, ?)", (generation, window, receipt, head))
            previous = head


# --------------------------------------------------------------------------- control

def test_control_completed_pilot_is_accepted_everywhere(pilot):
    root, plan = pilot
    mt.verify_chain(root, plan)
    windows, files = inv.inventory(root, "mt5")
    assert [w["coverage_status"] for w in windows] == ["OBSERVED"] * WINDOWS
    assert len(list(vb.mt5_sources(root, "m1", Counter()))) == WINDOWS
    recorder = Recorder()
    assert run(root, plan, recorder, True)["outcome"] == "COMPLETE"
    assert recorder.calls == [], "a completed Pilot must not be re-requested"
    rows = ledger_rows(root)
    # One retained generation per committed read: two stable reads per OBSERVED window.
    assert [row[1] for row in rows[1]] == [key for key in keys(plan) for _ in range(2)] and rows[2] == ()


# --------------------------------------------------------------------------- missing / truncated evidence

@pytest.mark.parametrize("count", [1, 2, WINDOWS])
def test_committed_tail_deletion_is_refused(pilot, count):
    root, plan = pilot
    for key in keys(plan)[-count:]:
        drop_window(root, key)
    assert_refused(root, plan)


@pytest.mark.parametrize("part", ["receipt", "anchor", "snapshots"])
def test_partial_tail_deletion_is_refused(pilot, part):
    root, plan = pilot
    drop_window(root, keys(plan)[-1], receipt=part == "receipt", anchor=part == "anchor",
                snapshots=part == "snapshots")
    assert_refused(root, plan)


def test_middle_window_deletion_is_refused(pilot):
    root, plan = pilot
    drop_window(root, keys(plan)[1])
    assert_refused(root, plan)


@pytest.mark.parametrize("damage", ["truncate", "zero", "append", "flip"])
def test_partially_persisted_or_corrupted_snapshot_is_refused(pilot, damage):
    root, plan = pilot
    snapshot = sorted((root / "raw").glob(keys(plan)[-1] + ".*.csv"))[0]
    data = snapshot.read_bytes()
    snapshot.write_bytes({"truncate": data[:-7], "zero": b"", "append": data + b"1,2,3\n",
                          "flip": data[:40] + bytes([data[40] ^ 1]) + data[41:]}[damage])
    assert_refused(root, plan)


@pytest.mark.parametrize("damage", ["truncate", "empty", "not-json"])
def test_partially_persisted_receipt_is_refused(pilot, damage):
    root, plan = pilot
    marker = mt.checkpoint(root, keys(plan)[-1])
    text = marker.read_text()
    marker.write_text({"truncate": text[: len(text) // 2], "empty": "", "not-json": "\x00\x01"}[damage])
    assert_refused(root, plan)


def test_receipts_and_anchors_reordered_between_windows_are_refused(pilot):
    root, plan = pilot
    a, b = (mt.checkpoint(root, key) for key in keys(plan)[:2])
    for suffix in (".json", ".chain"):
        x, y = a.with_suffix(suffix), b.with_suffix(suffix)
        xb, yb = x.read_bytes(), y.read_bytes()
        x.write_bytes(yb)
        y.write_bytes(xb)
    assert_refused(root, plan)


def test_snapshot_bytes_swapped_between_windows_are_refused(pilot):
    root, plan = pilot
    first = sorted((root / "raw").glob(keys(plan)[0] + ".*.csv"))[0]
    second = sorted((root / "raw").glob(keys(plan)[1] + ".*.csv"))[0]
    fb, sb = first.read_bytes(), second.read_bytes()
    first.write_bytes(sb)
    second.write_bytes(fb)
    assert_refused(root, plan)


# --------------------------------------------------------------------------- artifact-only forgery

def test_artifact_only_receipt_rewrite_with_recomputed_digests_is_refused(pilot):
    """NEW-02 shape: drop an attempt, delete its snapshot, recompute the local anchor."""
    root, plan = pilot
    key = keys(plan)[0]
    marker = mt.checkpoint(root, key)
    entry = mt.read_json(marker)
    entry["attempts"] = entry["attempts"][1:]
    marker.write_text(json.dumps(entry))
    marker.with_suffix(".chain").write_text(json.dumps({"sha256": mt.plan_digest(entry)}))
    assert_refused(root, plan)


def test_artifact_only_fabricated_data_with_consistent_digests_is_refused(pilot):
    root, plan = pilot
    key = keys(plan)[-1]
    marker = mt.checkpoint(root, key)
    entry = mt.read_json(marker)
    old = root / "raw" / entry["file"]
    fake = old.read_bytes().replace(b"1900.", b"1999.")
    assert fake != old.read_bytes()
    digest = hashlib.sha256(fake).hexdigest()
    for snapshot in (root / "raw").glob(key + ".*.csv"):
        snapshot.unlink()
    (root / "raw" / f"{key}.{digest}.csv").write_bytes(fake)
    for attempt in entry["attempts"]:
        attempt.update(sha256=digest, bytes=len(fake))
    entry.update(sha256=digest, bytes=len(fake), file=f"{key}.{digest}.csv")
    marker.write_text(json.dumps(entry))
    marker.with_suffix(".chain").write_text(json.dumps({"sha256": mt.plan_digest(entry)}))
    assert_refused(root, plan)


def test_artifact_plan_widened_is_refused(pilot):
    root, plan = pilot
    widened = dict(plan, end=(START + timedelta(hours=2)).isoformat())
    mt.atomic_json(root / "plan.json", widened)
    before, recorder = tree(root), Recorder()
    for check in (lambda: mt.verify_chain(root, mt.read_json(root / "plan.json")),
                  lambda: inv.inventory(root, "mt5"), lambda: list(vb.mt5_sources(root, "m1", Counter())),
                  lambda: run(root, plan, recorder, True), lambda: run(root, widened, recorder, True)):
        with pytest.raises(REFUSAL):
            check()
    assert recorder.calls == [] and tree(root) == before


# --------------------------------------------------------------------------- retained-store damage

@pytest.mark.parametrize("damage", ["deleted", "zero", "truncated", "garbage", "symlink", "directory"])
def test_damaged_or_missing_ledger_is_refused_and_never_recreated(pilot, damage, tmp_path):
    root, plan = pilot
    ledger = ledger_path(root)
    data = ledger.read_bytes()
    ledger.unlink()
    if damage == "zero":
        ledger.write_bytes(b"")
    elif damage == "truncated":
        ledger.write_bytes(data[: len(data) // 2])
    elif damage == "garbage":
        ledger.write_bytes(b"\x00" * 100 + data[100:])
    elif damage == "symlink":
        target = tmp_path / "elsewhere.sqlite"
        target.write_bytes(data)
        ledger.symlink_to(target)
    elif damage == "directory":
        ledger.mkdir()
    assert_refused(root, plan)
    if damage == "deleted":
        assert not ledger.exists(), "the retained ledger was recreated from artifacts"


class StopAfter:
    """Answers the first ``limit`` reads, then reports a disconnect (aborts the run)."""

    def __init__(self, limit):
        self.limit = limit
        self.feed = Feed()
        self.calls = []

    def __call__(self, request, timeout):
        self.calls.append(request["start"])
        if len(self.calls) > self.limit:
            return {"status": "DISCONNECTED"}
        return self.feed(request, timeout)


def partial_then_complete(tmp_path):
    root = tmp_path / "pilot"
    root.mkdir()
    plan = pilot_plan(root, tmp_path)
    run(root, plan, StopAfter(4), False)  # windows 1-2 OBSERVED, window 3 DISCONNECTED
    early_tree, early_ledger = tmp_path / "early-tree", tmp_path / "early.sqlite"
    shutil.copytree(root, early_tree)
    shutil.copyfile(ledger_path(root), early_ledger)
    assert run(root, plan, Feed(), True)["outcome"] == "COMPLETE"
    return root, plan, early_tree, early_ledger


def test_ledger_rollback_to_earlier_generation_is_refused(tmp_path):
    root, plan, _, early_ledger = partial_then_complete(tmp_path)
    shutil.copyfile(early_ledger, ledger_path(root))
    assert_refused(root, plan)


def test_stale_artifacts_against_current_ledger_are_refused(tmp_path):
    root, plan, early_tree, _ = partial_then_complete(tmp_path)
    shutil.rmtree(root)
    shutil.copytree(early_tree, root)
    assert_refused(root, plan)


def test_observation_coordinated_rollback_of_both_stores_is_accepted(tmp_path):
    """Documented out-of-model limitation, reproduced: restoring BOTH the artifact tree
    and the ledger to a consistent earlier state is indistinguishable from that state,
    so later windows are requested again."""
    root, plan, early_tree, early_ledger = partial_then_complete(tmp_path)
    shutil.rmtree(root)
    shutil.copytree(early_tree, root)
    shutil.copyfile(early_ledger, ledger_path(root))
    feed = Feed()
    assert run(root, plan, feed, True)["outcome"] == "COMPLETE"
    assert len(feed.calls) == 2 * 2  # windows 3 and 4 re-requested


@pytest.mark.parametrize("change", ["drop-last", "drop-latest-of-first-window", "swap", "edit-receipt"])
def test_store_only_rewrite_with_recomputed_heads_is_refused(pilot, change):
    root, plan = pilot

    def transform(history):
        if change == "drop-last":
            return history[:-1]
        if change == "drop-latest-of-first-window":
            return history[:1] + history[2:]
        if change == "swap":
            history[0], history[1] = history[1], history[0]
            return history
        entry = json.loads(history[-1][1])
        entry["row_count"] += 1
        history[-1][1] = json.dumps(entry, sort_keys=True)
        return history

    rewrite_ledger(root, transform)
    assert_refused(root, plan)


def test_observation_superseded_generation_removed_with_recomputed_heads(pilot):
    """Removing a superseded (non-latest) generation and recomputing every head is a
    store-only rewrite that no reader can see. Nothing is lost: each receipt carries its
    full attempt history and the latest generation per window is unchanged."""
    root, plan = pilot
    rewrite_ledger(root, lambda history: history[1:])
    mt.verify_chain(root, plan)
    recorder = Recorder()
    assert run(root, plan, recorder, True)["outcome"] == "COMPLETE" and recorder.calls == []


def test_substituted_head_is_refused(pilot):
    root, plan = pilot
    with sqlite3.connect(ledger_path(root)) as db:
        db.execute("UPDATE history SET head=? WHERE generation=2", ("0" * 64,))
    assert_refused(root, plan)


def test_ledger_scope_bound_to_destination(pilot, tmp_path):
    """A copy of the folder and its ledger at another path is refused (scope binds the
    absolute destination), so a review copy cannot be silently treated as the original."""
    root, plan = pilot
    moved = tmp_path / "moved"
    shutil.copytree(root, moved)
    shutil.copyfile(ledger_path(root), ledger_path(moved))
    with pytest.raises(ValueError, match="scope"):
        mt.verify_chain(moved, plan)
    with pytest.raises(ValueError, match="scope"):
        inv.inventory(moved, "mt5")


# --------------------------------------------------------------------------- missing evidence never re-acquires

def test_deleted_export_folder_with_retained_ledger_never_reacquires(pilot):
    root, plan = pilot
    rows = ledger_rows(root)
    shutil.rmtree(root)
    root.mkdir()
    for resume in (False, True):
        recorder = Recorder()
        with pytest.raises(ValueError, match="retained committed"):
            run(root, plan, recorder, resume)
        assert recorder.calls == []
        assert ledger_rows(root) == rows
        assert not (root / "plan.json").exists()


def test_pre_r2_folder_without_ledger_is_not_adopted(pilot):
    root, plan = pilot
    ledger_path(root).unlink()
    assert_refused(root, plan)
    assert not ledger_path(root).exists()


# --------------------------------------------------------------------------- forged recovery state

def write_pending(root, key, entry):
    mt.checkpoint(root, key).with_suffix(".pending").write_text(json.dumps(entry))


def test_forged_pending_rewriting_committed_history_is_refused(pilot):
    root, plan = pilot
    key = keys(plan)[0]
    entry = mt.read_json(mt.checkpoint(root, key))
    forged = dict(entry, attempts=list(reversed(entry["attempts"])))
    write_pending(root, key, forged)
    assert_refused(root, plan, skip=())


def test_forged_pending_with_foreign_plan_digest_is_refused(pilot):
    root, plan = pilot
    key = keys(plan)[-1]
    entry = mt.read_json(mt.checkpoint(root, key))
    forged = dict(entry, plan_sha256="0" * 64,
                  attempts=entry["attempts"] + [{"read_status": "TIMEOUT", "status": "TIMEOUT",
                                                  "history_sync": "UNKNOWN"}])
    write_pending(root, key, forged)
    assert_refused(root, plan)


def test_registered_intent_with_deleted_pending_is_refused(pilot, monkeypatch):
    """Cut after the intent row commits and before the receipt publishes; then the
    local pending is deleted. Recovery must refuse, not re-request the window."""
    root, plan = pilot
    key = keys(plan)[-1]
    entry = mt.read_json(mt.checkpoint(root, key))
    extended = dict(entry, attempts=entry["attempts"] + [{"read_status": "TIMEOUT", "status": "TIMEOUT",
                                                          "history_sync": "UNKNOWN"}], status="TIMEOUT")
    with sqlite3.connect(ledger_path(root)) as db:
        db.execute("INSERT INTO pending VALUES (1, ?, ?)", (key, mt.plan_digest(extended)))
    assert_refused(root, plan)


@pytest.mark.parametrize("loss", ["window", "snapshot-only"])
@pytest.mark.parametrize("registered", [True, False])
def test_pending_present_while_committed_evidence_missing_is_refused(pilot, registered, loss):
    """State left by a cut after the pending receipt is written (and, if ``registered``,
    after its intent row commits) and before publication. Earlier committed evidence is
    then lost. The writer must refuse without completing the pending: no new generation,
    intent untouched, no provider call, no byte changed."""
    root, plan = pilot
    key = keys(plan)[-1]
    entry = mt.read_json(mt.checkpoint(root, key))
    extended = dict(entry, status="TIMEOUT", attempts=entry["attempts"] + [
        {"read_status": "TIMEOUT", "status": "TIMEOUT", "history_sync": "UNKNOWN"}])
    for field in ("file", "sha256", "bytes"):
        extended.pop(field)
    write_pending(root, key, extended)
    if registered:
        with sqlite3.connect(ledger_path(root)) as db:
            db.execute("INSERT INTO pending VALUES (1, ?, ?)", (key, mt.plan_digest(extended)))
    if loss == "window":
        drop_window(root, keys(plan)[0])
    else:  # receipt and anchor intact, only the earlier snapshot bytes are gone
        drop_window(root, keys(plan)[0], receipt=False, anchor=False)
    assert_refused(root, plan)


# --------------------------------------------------------------------------- NEW-06 (independent reproduction)

def test_pending_rewritten_after_its_intent_was_registered_is_refused(pilot):
    """The ledger registered intent D1 for a window; the artifact pending is then
    replaced by a different, otherwise plausible extension D2. Recovery must not
    publish D2 (it would commit a generation the ledger never promised)."""
    root, plan = pilot
    key = keys(plan)[-1]
    entry = mt.read_json(mt.checkpoint(root, key))

    def extension(status):
        value = dict(entry, status=status, attempts=entry["attempts"] + [
            {"read_status": status, "status": status, "history_sync": "UNKNOWN"}])
        for field in ("file", "sha256", "bytes"):
            value.pop(field)
        return value
    registered, swapped = extension("TIMEOUT"), extension("DISCONNECTED")
    assert mt.plan_digest(registered) != mt.plan_digest(swapped)
    write_pending(root, key, swapped)
    with sqlite3.connect(ledger_path(root)) as db:
        db.execute("INSERT INTO pending VALUES (1, ?, ?)", (key, mt.plan_digest(registered)))
    assert_refused(root, plan)


def forged_reopen(root, plan, key):
    entry = mt.read_json(mt.checkpoint(root, key))
    assert entry["status"] == "OBSERVED"
    forged = dict(entry, status="TIMEOUT", history_sync="UNKNOWN", coverage_verified=False,
                  attempts=entry["attempts"] + [{"read_status": "TIMEOUT", "status": "TIMEOUT",
                                                 "history_sync": "UNKNOWN"}])
    for field in ("file", "sha256", "bytes"):
        forged.pop(field)
    write_pending(root, key, forged)
    return entry


def test_new06_observed_impact_of_forged_pending_on_final_window(pilot):
    """Records what R2 does today (this is the reproduction, not the desired behaviour)."""
    root, plan = pilot
    key = keys(plan)[0]
    before = ledger_rows(root)
    original = forged_reopen(root, plan, key)
    feed = Feed()
    summary = run(root, plan, feed, True)
    rows = ledger_rows(root)
    # The completed (OBSERVED) window is requested from the provider twice more ...
    assert feed.calls == [START.isoformat()] * 2
    # ... the forged generation is committed, followed by the two new reads ...
    assert len(rows[1]) == len(before[1]) + 3 and {row[1] for row in rows[1][-3:]} == {key}
    assert json.loads(rows[1][len(before[1])][2])["status"] == "TIMEOUT"
    # ... the window returns to OBSERVED only because the data still matches the plan's
    # independent coverage evidence ...
    assert summary["outcome"] == "COMPLETE"
    # ... and no committed attempt or snapshot is lost.
    assert mt.read_json(mt.checkpoint(root, key))["attempts"][: len(original["attempts"])] == original["attempts"]
    for attempt in original["attempts"]:
        assert (root / "raw" / f"{key}.{attempt['sha256']}.csv").is_file()
    mt.verify_chain(root, plan)


@pytest.mark.xfail(strict=True, reason="NEW-06: an unregistered forged pending reopens a FINAL window")
def test_new06_forged_pending_on_final_window_should_be_refused(pilot):
    root, plan = pilot
    forged_reopen(root, plan, keys(plan)[0])
    assert_refused(root, plan, skip=("verify_chain", "inventory", "replay"))


def test_new06_variant_forged_pending_for_unattempted_later_window(tmp_path):
    """A forged pending for a later, never-attempted window. Measures whether the
    forged state reaches the retained ledger before the gap is refused."""
    root = tmp_path / "pilot"
    root.mkdir()
    plan = pilot_plan(root, tmp_path)
    run(root, plan, StopAfter(2), False)
    last = keys(plan)[-1]
    lower = START + timedelta(minutes=CHUNK * (WINDOWS - 1))
    forged = {"kind": "m1", "start": lower.isoformat(), "end": (lower + timedelta(minutes=CHUNK)).isoformat(),
              "missing_ratio": None, "plan_sha256": mt.plan_digest(plan), "status": "TIMEOUT",
              "attempts": [{"read_status": "TIMEOUT", "status": "TIMEOUT", "history_sync": "UNKNOWN"}]}
    write_pending(root, last, forged)
    before = ledger_rows(root)
    recorder = Recorder()
    with pytest.raises(ValueError, match="earlier checkpoint"):
        run(root, plan, recorder, True)
    after = ledger_rows(root)
    assert recorder.calls == []
    # Observation recorded in the report: the forged window is committed before the refusal.
    assert len(after[1]) == len(before[1]) + 1 and after[1][-1][1] == last
    # The committed forgery now blocks the operation on every later resume (fail closed).
    with pytest.raises(ValueError, match="earlier checkpoint"):
        run(root, plan, recorder, True)
    assert recorder.calls == [] and ledger_rows(root) == after


# --------------------------------------------------------------------------- interruption sweep incl. SQLite commits

class Cut(BaseException):
    pass


class Injector:
    def __init__(self, fail_at):
        self.fail_at = fail_at
        self.count = 0
        self.events = []

    def tick(self, name):
        self.count += 1
        self.events.append(name)
        if self.count == self.fail_at:
            raise Cut(name)


class ConnectionProxy:
    def __init__(self, connection, injector):
        self._c = connection
        self._i = injector

    def __getattr__(self, name):
        return getattr(self._c, name)

    def __enter__(self):
        self._c.__enter__()
        return self

    def __exit__(self, kind, value, traceback):
        if kind is None:
            self._i.tick("sqlite-before-commit")
        result = self._c.__exit__(kind, value, traceback)
        if kind is None:
            self._i.tick("sqlite-after-commit")
        return result


@contextmanager
def injected(monkeypatch, injector):
    real = {"replace": os.replace, "link": os.link, "fsync": os.fsync}
    real_unlink, real_connect = Path.unlink, sqlite3.connect

    def wrap(name):
        def call(*args, **kwargs):
            injector.tick(name)
            return real[name](*args, **kwargs)
        return call

    def unlink(self, *args, **kwargs):
        injector.tick("unlink")
        return real_unlink(self, *args, **kwargs)

    fake_sqlite = types.SimpleNamespace(connect=lambda *a, **k: ConnectionProxy(real_connect(*a, **k), injector),
                                        Error=sqlite3.Error)
    with monkeypatch.context() as patch:
        for name in real:
            patch.setattr(mt.os, name, wrap(name))
        patch.setattr(Path, "unlink", unlink)
        patch.setattr(mt, "sqlite3", fake_sqlite)
        yield


def raw_digests(root):
    return {hashlib.sha256(p.read_bytes()).hexdigest() for p in (root / "raw").rglob("*") if p.is_file()} \
        if (root / "raw").exists() else set()


def reference_events(tmp_path, monkeypatch):
    root = tmp_path / "reference"
    root.mkdir()
    plan = pilot_plan(root, tmp_path)
    injector = Injector(-1)
    with injected(monkeypatch, injector):
        run(root, plan, Feed(), False)
    return injector.events


def test_interruption_sweep_including_sqlite_commit_boundaries(tmp_path, monkeypatch):
    events = reference_events(tmp_path, monkeypatch)
    assert events.count("sqlite-before-commit") >= 2 * WINDOWS * 2
    outcomes = {"recovered": 0, "refused_after_damage": 0, "damage_cases": 0}
    for fail_at in range(1, len(events) + 1):
        root = tmp_path / f"cut{fail_at:04d}"
        root.mkdir()
        plan = pilot_plan(root, tmp_path)
        feed = Feed()
        with injected(monkeypatch, Injector(fail_at)):
            with pytest.raises(Cut):
                run(root, plan, feed, False)
        before = raw_digests(root)
        rows = ledger_rows(root)
        committed = {}
        if rows is not None and rows[0] == "unreadable":
            outcomes["ledger_unreadable_read_only"] = outcomes.get("ledger_unreadable_read_only", 0) + 1
        elif rows is not None and rows[0]:
            for _, window, receipt, _ in rows[1]:
                committed[window] = json.loads(receipt)["attempts"]
        twin = tmp_path / f"twin{fail_at:04d}"
        shutil.copytree(root, twin)
        if ledger_path(root).exists():
            shutil.copyfile(ledger_path(root), ledger_path(twin))
        # 1) Legitimate recovery completes, loses no byte and keeps committed history as a prefix.
        calls_before = len(feed.calls)
        summary = run(root, plan, feed, True)
        assert summary["outcome"] == "COMPLETE", (fail_at, events[fail_at - 1], summary)
        assert before <= raw_digests(root), f"bytes lost at cut {fail_at} ({events[fail_at - 1]})"
        for window, attempts in committed.items():
            assert mt.read_json(mt.checkpoint(root, window))["attempts"][: len(attempts)] == attempts
        inv.inventory(root, "mt5")
        assert len(feed.calls) - calls_before <= 2 * WINDOWS
        outcomes["recovered"] += 1
        # 2) The same cut plus loss of the first committed window's evidence is refused.
        if committed:
            twin_plan = dict(plan, destination=str(twin))
            first = keys(plan)[0]
            if first in committed and mt.checkpoint(twin, first).exists():
                outcomes["damage_cases"] += 1
                drop_window(twin, first)
                recorder = Recorder()
                twin_rows = ledger_rows(twin)
                with pytest.raises(REFUSAL):
                    mt.acquire(twin, twin_plan, COMMON, 60, 2, True, {}, runner=recorder)
                assert recorder.calls == []
                assert ledger_rows(twin) == twin_rows
                outcomes["refused_after_damage"] += 1
    assert outcomes["recovered"] == len(events)
    assert outcomes["refused_after_damage"] == outcomes["damage_cases"] > 0
    print("IQA2-SWEEP", json.dumps({"events": len(events), **outcomes,
                                    "kinds": {k: events.count(k) for k in sorted(set(events))}}))


# --------------------------------------------------------------------------- NEW-07 (simulated junction)

def test_new07_archive_relies_only_on_is_symlink(tmp_path, monkeypatch):
    """Linux cannot create an NTFS junction. CPython on Windows reports a junction as
    *not* a symlink (Path.is_symlink() is False; Path.is_junction() is True). This
    simulates exactly that predicate on a POSIX link: if archive_partial trusts only
    is_symlink(), staged bytes leave the private folder. The real Windows check is in
    junction_probe.py and the QA workflow."""
    raw = tmp_path / "op" / "raw"
    raw.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (raw / "interrupted").symlink_to(outside, target_is_directory=True)
    stage = raw / "20230313T1400Z_20230313T1415Z_m1.csv.part"
    stage.write_bytes(b"uncommitted synthetic staging")
    real = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: False if self.name == "interrupted" else real(self))
    mt.archive_partial(stage)
    moved = list(outside.iterdir())
    assert not stage.exists() and len(moved) == 1 and moved[0].read_bytes() == b"uncommitted synthetic staging"


# --------------------------------------------------------------------------- M14 strictness / NEW-05 Python side

def test_orphan_anchor_for_uncommitted_window_is_refused(tmp_path):
    """Strictness, not evidence: an anchor with no receipt and no commitment. Only the
    local anchor-set check (mutant M14) refuses it; the retained check iterates receipts."""
    root = tmp_path / "pilot"
    root.mkdir()
    plan = pilot_plan(root, tmp_path)
    run(root, plan, StopAfter(2), False)
    orphan = mt.checkpoint(root, keys(plan)[-1]).with_suffix(".chain")
    orphan.write_text(json.dumps({"sha256": "0" * 64}))
    assert_refused(root, plan)


def test_legacy_mt5_cli_and_import_bypass_never_load_the_sdk(tmp_path):
    import subprocess
    import sys
    trap = tmp_path / "trap"
    trap.mkdir()
    marker = tmp_path / "sdk-imported"
    (trap / "MetaTrader5.py").write_text(f"open({str(marker)!r}, 'w').write('imported')\n")
    repo = Path(mt.__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(trap), str(repo)]))
    for argv in (["--approval", "ACQUIRE-BOUNDED-PILOT", "--terminal", "t.exe", "--server", "S",
                  "--symbol", "GOLD", "--output", str(tmp_path / "o"),
                  "--start", "2023-03-13T14:00:00Z", "--end", "2023-03-13T15:00:00Z"],
                 ["--approval", "ACQUIRE-BOUNDED-PILOT", "--terminal", "t.exe", "--server", "S",
                  "--symbol", "GOLD", "--output", str(tmp_path / "o")], []):
        result = subprocess.run([sys.executable, "-m", "scripts.probe_mt5_history", *argv], cwd=repo,
                                env=env, capture_output=True, text=True, timeout=60)
        assert result.returncode == 2 and "disabled" in result.stderr, result.stderr
    from scripts import probe_mt5_history as legacy

    class Trap:
        def __getattr__(self, name):
            raise AssertionError("legacy probe touched the SDK: " + name)

    with pytest.raises(ValueError, match="disabled"):
        legacy.probe(Trap(), None, [(START, START + timedelta(hours=1))], tmp_path)
    assert not marker.exists() and not (tmp_path / "o").exists()
