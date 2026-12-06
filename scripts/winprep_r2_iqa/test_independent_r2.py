"""Independent R2 delta-audit probes (synthetic fixtures, mocked providers only).

Scope: NEW-01 / IQA-04 retained commitment for MT5, receipt rewriting (NEW-02), crash recovery at
every durable boundary including the new SQLite transactions, and retired legacy entry points
(NEW-05). JForex exporter behaviour is probed in IndependentR2Probe.java (run_r2_probes.py).

Every assertion states the secure behaviour. ``xfail(strict=True)`` records a confirmed gap; it
turns into a failure once the gap is closed. No broker, network, credential or market data is used.
"""
import hashlib
from collections import defaultdict
import json
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts.validate_broker_history import mt5_sources
from scripts.windows import inventory as inv
from scripts.windows import winprep as w

REPO = Path(__file__).resolve().parents[2]
DTYPE = [(name, "i8") for name in ("time", "open", "high", "low", "close", "tick_volume", "spread",
                                   "real_volume")]
PILOT = "ACQUIRE-BOUNDED-PILOT"


# --------------------------------------------------------------------------- fixtures

class Provider:
    """Mocked SDK worker. ``stable`` returns identical reads so a window can become OBSERVED."""

    def __init__(self, stable=False):
        self.calls = []
        self.stable = stable

    def __call__(self, request, _timeout):
        lower, upper = (datetime.fromisoformat(request[key]) for key in ("start", "end"))
        self.calls.append(request["start"])
        close = 2005 if self.stable else 2000 + len(self.calls)
        rows = np.array([(mt.epoch_ms(lower) // 1000, 2000, 2010, 1990, close, 1, 1, 0)], dtype=DTYPE)
        response = mt.save_rows(rows, "m1", lower, upper, Path(request["stage"]))
        if self.stable:
            response["status"] = "HISTORY_UNKNOWN"
        return response


def refuse_provider(*_args, **_kwargs):
    pytest.fail("A mocked provider history request was issued after an integrity failure")


def plan_for(chunk):
    start, end = w.bounds("2020-01-15", True)  # five one-minute windows at chunk=1
    return {"schema": mt.SCHEMA, "action": "acquire", "start": start.isoformat(), "end": end.isoformat(),
            "chunk_minutes": chunk, "kinds": ["m1"], "identity": {}, "evidence": {}}


def keys(plan):
    return [key for key, *_ in mt.jobs(plan)]


def capture(tmp_path, chunk=1, runner=None):
    root = tmp_path / "capture"
    root.mkdir()
    plan = plan_for(chunk)
    mt.acquire(root, plan, {}, 60, 2, False, {}, runner=runner or Provider())
    return root, plan


def state(root):
    """Digest of every artifact byte plus the retained ledger rows (not the SQLite page layout)."""
    files = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in sorted(root.rglob("*")) if p.is_file() and p.name != ".capture.lock"}
    ledger = None
    locate = getattr(mt, "commitment_path", None)  # absent on the R1 baseline
    database = locate(root) if locate else None
    if database and database.exists():
        with sqlite3.connect(database) as db:
            ledger = [db.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()
                      for table in ("operation", "history", "pending")]
    return files, ledger


def surfaces(root, plan):
    """Resume (launcher and CLI share acquire), inventory, replay/validation and verify_chain."""
    return {
        "verify_chain": lambda: mt.verify_chain(root, plan),
        "inventory": lambda: inv.inventory(root, "mt5"),
        "replay": lambda: list(mt5_sources(root, "m1", defaultdict(int))),
        "resume": lambda: mt.acquire(root, plan, {}, 60, 2, True, {}, runner=refuse_provider),
    }


def assert_refused_everywhere(root, plan):
    before = state(root)
    for name, check in surfaces(root, plan).items():
        with pytest.raises(ValueError):
            check()
        assert state(root) == before, f"{name} changed surviving evidence while refusing"


def drop(root, key):
    marker = mt.checkpoint(root, key)
    marker.unlink()
    marker.with_suffix(".chain").unlink()
    for snapshot in (root / "raw").glob(key + ".*.csv"):
        snapshot.unlink()


# --------------------------------------------------------------------------- NEW-01 / IQA-04

def test_control_completed_capture_is_accepted_everywhere(tmp_path):
    root, plan = capture(tmp_path)
    assert (root / "acquisition_summary.json").exists()
    for name, check in surfaces(root, plan).items():
        if name != "resume":
            check()


@pytest.mark.parametrize("removed", [1, 2, 4, 5])
def test_trailing_committed_windows_deleted_after_completion(tmp_path, removed):
    root, plan = capture(tmp_path)
    for key in keys(plan)[-removed:]:
        drop(root, key)
    assert_refused_everywhere(root, plan)


def test_one_chunk_pilot_all_receipts_deleted(tmp_path):
    root, plan = capture(tmp_path, chunk=5)
    assert len(keys(plan)) == 1
    for path in list((root / "checkpoints").iterdir()) + list((root / "raw").iterdir()):
        path.unlink()
    assert_refused_everywhere(root, plan)


def test_whole_acquisition_folder_deleted_but_commitment_retained(tmp_path):
    root, plan = capture(tmp_path)
    ledger = state(root)[1]
    shutil.rmtree(root)
    root.mkdir()
    for resume in (False, True):
        with pytest.raises(ValueError, match="retained"):
            mt.acquire(root, plan, {}, 60, 2, resume, {}, runner=refuse_provider)
    assert state(root)[1] == ledger
    assert not (root / "plan.json").exists()


def test_missing_commitment_refused_and_never_recreated(tmp_path):
    root, plan = capture(tmp_path)
    database = mt.commitment_path(root)
    database.unlink()
    for name, check in surfaces(root, plan).items():
        with pytest.raises(ValueError):
            check()
        assert not database.exists(), f"{name} re-created the retained commitment from artifacts"


def test_missing_commitment_and_plan_cannot_reinitialize_from_receipts(tmp_path):
    root, plan = capture(tmp_path)
    mt.commitment_path(root).unlink()
    for name in ("plan.json", "initialization.json"):
        (root / name).unlink()
    with pytest.raises(ValueError):
        mt.acquire(root, plan, {}, 60, 2, False, {}, runner=refuse_provider)
    assert not mt.commitment_path(root).exists()


def test_stale_commitment_carrying_an_old_pending_intent(tmp_path, monkeypatch):
    root = tmp_path / "capture"
    root.mkdir()
    plan = plan_for(1)
    target = mt.checkpoint(root, keys(plan)[2])
    original = mt.atomic_json

    def cut(path, value):
        if path == target:
            raise KeyboardInterrupt("after intent registration")
        original(path, value)

    with monkeypatch.context() as patch:
        patch.setattr(mt, "atomic_json", cut)
        with pytest.raises(KeyboardInterrupt):
            mt.acquire(root, plan, {}, 60, 2, False, {}, runner=Provider())
    saved = tmp_path / "stale.sqlite"
    shutil.copyfile(mt.commitment_path(root), saved)
    mt.acquire(root, plan, {}, 60, 2, True, {}, runner=Provider())
    inv.inventory(root, "mt5")
    shutil.copyfile(saved, mt.commitment_path(root))
    assert_refused_everywhere(root, plan)


def test_pending_rewritten_after_intent_registration_is_refused(tmp_path, monkeypatch):
    """The registered intent digest pins the exact receipt that recovery may publish."""
    root = tmp_path / "capture"
    root.mkdir()
    plan = plan_for(1)
    target = mt.checkpoint(root, keys(plan)[2])
    original = mt.atomic_json

    def cut(path, value):
        if path == target:
            raise KeyboardInterrupt("after intent registration")
        original(path, value)

    with monkeypatch.context() as patch:
        patch.setattr(mt, "atomic_json", cut)
        with pytest.raises(KeyboardInterrupt):
            mt.acquire(root, plan, {}, 60, 2, False, {}, runner=Provider())
    pending = target.with_suffix(".pending")
    entry = mt.read_json(pending)
    entry["returned_rows"] = 99
    pending.write_text(json.dumps(entry))
    before = state(root)
    with pytest.raises(ValueError):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=refuse_provider)
    assert state(root) == before
    assert not target.exists()


def test_stale_artifacts_with_current_commitment(tmp_path):
    root, plan = capture(tmp_path)
    saved = tmp_path / "saved"
    shutil.copytree(root, saved)
    mt.acquire(root, plan, {}, 60, 2, True, {}, runner=Provider())  # non-final windows add generations
    shutil.rmtree(root)
    shutil.copytree(saved, root)
    assert_refused_everywhere(root, plan)


def test_snapshot_and_receipt_rewritten_with_recomputed_checksums(tmp_path):
    root, plan = capture(tmp_path)
    key = keys(plan)[1]
    marker = mt.checkpoint(root, key)
    entry = mt.read_json(marker)
    old = root / "raw" / entry["file"]
    forged = old.read_bytes().replace(b"2010", b"2999")
    assert forged != old.read_bytes()
    digest = hashlib.sha256(forged).hexdigest()
    new = root / "raw" / f"{key}.{digest}.csv"
    new.write_bytes(forged)
    old.unlink()
    for item in [entry] + [entry["attempts"][-1]]:
        item.update(sha256=digest, bytes=len(forged))
    entry["file"] = new.name
    marker.write_text(json.dumps(entry))
    marker.with_suffix(".chain").write_text(json.dumps({"sha256": mt.plan_digest(entry)}))
    assert_refused_everywhere(root, plan)


def test_orphan_chain_anchor_without_receipt_is_refused(tmp_path):
    """Kills R1 mutant M14 on its own: the retained check does not look at anchors lacking a receipt."""
    root, plan = capture(tmp_path)
    (root / "checkpoints" / "20200115T1500Z_20200115T1501Z_m1.chain").write_text(json.dumps({"sha256": "0" * 64}))
    for name, check in surfaces(root, plan).items():
        with pytest.raises(ValueError):
            check()


def rewrite_ledger(root, change):
    """Rewrite the retained store alone and recompute every chain head consistently."""
    with sqlite3.connect(mt.commitment_path(root)) as db:
        rows = db.execute("SELECT generation, window, receipt FROM history ORDER BY generation").fetchall()
        rows = change(rows)
        previous, = db.execute("SELECT scope FROM operation").fetchone()
        db.execute("DELETE FROM history")
        for generation, (_, key, payload) in enumerate(rows, 1):
            head = mt.plan_digest([generation, key, payload, previous])
            db.execute("INSERT INTO history VALUES (?, ?, ?, ?)", (generation, key, payload, head))
            previous = head


def test_substituted_chain_head_is_refused(tmp_path):
    root, plan = capture(tmp_path)
    with sqlite3.connect(mt.commitment_path(root)) as db:
        db.execute("UPDATE history SET head=? WHERE generation=3", ("0" * 64,))
    assert_refused_everywhere(root, plan)


def test_retained_store_rewritten_alone_with_consistent_heads_is_refused(tmp_path):
    root, plan = capture(tmp_path)

    def truncate_tail(rows):
        last = rows[-1][1]
        return [row for row in rows if row[1] != last]

    rewrite_ledger(root, truncate_tail)
    assert_refused_everywhere(root, plan)


def test_retained_receipt_payload_rewritten_alone_is_refused(tmp_path):
    root, plan = capture(tmp_path)

    def edit(rows):
        generation, key, payload = rows[-1]
        receipt = json.loads(payload)
        receipt["returned_rows"] = 99
        return rows[:-1] + [(generation, key, json.dumps(receipt, sort_keys=True))]

    rewrite_ledger(root, edit)
    assert_refused_everywhere(root, plan)


def test_commitment_scope_bound_to_destination_and_plan(tmp_path):
    root, plan = capture(tmp_path)
    moved = tmp_path / "moved"
    shutil.copytree(root, moved)
    shutil.copyfile(mt.commitment_path(root), mt.commitment_path(moved))
    with pytest.raises(ValueError, match="scope"):
        mt.verify_chain(moved, plan)
    # Artifact-store plan rewrite (plan.json and initialization.json) cannot re-scope the commitment.
    widened = dict(plan, end="2020-01-15T14:10:00+00:00")
    for name in ("plan.json", "initialization.json"):
        (root / name).write_text(json.dumps(widened))
    with pytest.raises(ValueError, match="scope"):
        mt.acquire(root, widened, {}, 60, 2, True, {}, runner=refuse_provider)


def test_commitment_path_symlink_is_refused(tmp_path):
    root, plan = capture(tmp_path)
    database = mt.commitment_path(root)
    elsewhere = tmp_path / "elsewhere.sqlite"
    database.rename(elsewhere)
    database.symlink_to(elsewhere)
    with pytest.raises(ValueError, match="commitment path"):
        mt.verify_chain(root, plan)


# --------------------------------------------------------------------------- NEW-06 (this audit)

def observed_capture(tmp_path):
    """A plan whose single window is FINAL (OBSERVED) with independent coverage evidence."""
    probe = tmp_path / "probe"
    probe.mkdir()
    plan = plan_for(5)
    mt.acquire(probe, plan, {}, 60, 2, False, {}, runner=Provider(stable=True))
    key, = keys(plan)
    entry = mt.read_json(mt.checkpoint(probe, key))
    plan["evidence"] = {"coverage": {key: {"row_count": entry["row_count"], "sha256": entry["sha256"]}}}
    root = tmp_path / "capture"
    root.mkdir()
    report = mt.acquire(root, plan, {}, 60, 2, False, {}, runner=Provider(stable=True))
    assert report["statuses"] == {"OBSERVED": 1}
    return root, plan, key


@pytest.mark.xfail(strict=True, reason="NEW-06: an artifact-only .pending that appends a forged attempt to a "
                                       "FINAL committed MT5 window is committed during recovery and the window "
                                       "is re-requested from the provider")
def test_forged_pending_cannot_reopen_a_final_committed_window(tmp_path):
    root, plan, key = observed_capture(tmp_path)
    marker = mt.checkpoint(root, key)
    final = mt.read_json(marker)
    forged = {k: v for k, v in final.items() if k != "file"}
    forged.update(status="TIMEOUT", attempts=final["attempts"] + [
        {"read_status": "TIMEOUT", "status": "TIMEOUT", "history_sync": "UNKNOWN"}])
    marker.with_suffix(".pending").write_text(json.dumps(forged))
    provider = Provider(stable=True)
    try:
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
    except ValueError:
        pass
    assert provider.calls == [], "a FINAL committed window was reacquired after an artifact-only forgery"


def test_new06_impact_bound_final_evidence_survives_and_forgery_is_recorded(tmp_path):
    """Characterizes NEW-06: nothing committed is lost and the forged generation stays in the ledger."""
    root, plan, key = observed_capture(tmp_path)
    marker = mt.checkpoint(root, key)
    final = mt.read_json(marker)
    forged = {k: v for k, v in final.items() if k != "file"}
    forged.update(status="TIMEOUT", attempts=final["attempts"] + [
        {"read_status": "TIMEOUT", "status": "TIMEOUT", "history_sync": "UNKNOWN"}])
    marker.with_suffix(".pending").write_text(json.dumps(forged))
    mt.acquire(root, plan, {}, 60, 2, True, {}, runner=Provider(stable=True))
    current = mt.read_json(marker)
    assert current["attempts"][:len(final["attempts"])] == final["attempts"]
    assert current["status"] == "OBSERVED"  # can only be re-certified by matching independent coverage
    with mt.commitment(root, plan) as db:
        statuses = [json.loads(row[0])["status"] for row in db.execute(
            "SELECT receipt FROM history WHERE window=? ORDER BY generation", (key,))]
    assert "OBSERVED" in statuses[:-1] and "TIMEOUT" in statuses
    mt.verify_chain(root, plan)


# --------------------------------------------------------------------------- crash recovery sweep

class Cut(Exception):
    pass


def durable_counter(monkeypatch, fail_at):
    """Interrupt at the n-th durable event: os.replace/link/fsync, Path.unlink, SQLite commit before/after."""
    count = [0]

    def tick(label):
        count[0] += 1
        if count[0] == fail_at:
            raise KeyboardInterrupt(label)

    for name in ("replace", "link", "fsync"):
        original = getattr(mt.os, name)

        def wrapped(*args, _original=original, _name=name, **kwargs):
            tick(_name)
            return _original(*args, **kwargs)

        monkeypatch.setattr(mt.os, name, wrapped)
    unlink = Path.unlink

    def path_unlink(self, *args, **kwargs):
        tick("unlink")
        return unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", path_unlink)
    connect = sqlite3.connect

    class Database:
        def __init__(self, *args, **kwargs):
            self.db = connect(*args, **kwargs)

        def execute(self, *args):
            return self.db.execute(*args)

        def __enter__(self):
            self.db.__enter__()
            return self

        def __exit__(self, kind, value, traceback):
            if kind is None and self.db.in_transaction:
                try:
                    tick("sqlite-commit-before")
                except KeyboardInterrupt:
                    self.db.rollback()
                    raise
                self.db.__exit__(None, None, None)
                tick("sqlite-commit-after")
                return False
            return self.db.__exit__(kind, value, traceback)

        def close(self):
            self.db.close()

    monkeypatch.setattr(mt.sqlite3, "connect", Database)
    return count


def total_events(tmp_path, monkeypatch):
    root = tmp_path / "reference"
    root.mkdir()
    with monkeypatch.context() as patch:
        count = durable_counter(patch, fail_at=-1)
        mt.acquire(root, plan_for(2), {}, 60, 2, False, {}, runner=Provider())
    return count[0]


def interrupted(tmp_path, monkeypatch, name, fail_at):
    root = tmp_path / name
    root.mkdir()
    plan = plan_for(2)
    provider = Provider()
    with monkeypatch.context() as patch:
        durable_counter(patch, fail_at)
        try:
            mt.acquire(root, plan, {}, 60, 2, False, {}, runner=provider)
        except KeyboardInterrupt:
            return root, plan, provider, True
    return root, plan, provider, False


def test_every_durable_boundary_recovers_and_refuses_lost_evidence(tmp_path, monkeypatch):
    events = total_events(tmp_path, monkeypatch)
    assert events > 40  # includes SQLite transactions, not only filesystem calls
    exercised = loss_cases = 0
    for fail_at in range(1, events + 1):
        # (a) legitimate interrupted publication: resume completes, keeps every byte, reviews cleanly
        root, plan, provider, cut = interrupted(tmp_path, monkeypatch, f"legit-{fail_at}", fail_at)
        assert cut
        exercised += 1
        raw_before = raw_bytes(root)
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
        assert raw_before <= raw_bytes(root), f"recovery after cut {fail_at} lost raw evidence bytes"
        inv.inventory(root, "mt5")
        mt.verify_chain(root, plan)

        # (b) same cut, then the first committed snapshot disappears while a publication may be pending
        root, plan, provider, _ = interrupted(tmp_path, monkeypatch, f"loss-{fail_at}", fail_at)
        committed = committed_windows(root)
        if not committed:
            continue
        first = committed[0][0]
        victim = next((root / "raw").glob(first + ".*.csv"))
        victim.unlink()
        survivors = state(root)
        with pytest.raises(ValueError):
            mt.acquire(root, plan, {}, 60, 2, True, {}, runner=refuse_provider)
        assert state(root) == survivors, f"refusal at cut {fail_at} changed surviving evidence"
        loss_cases += 1
    print(f"durable events={events} legit recoveries={exercised} loss refusals={loss_cases}")
    assert exercised == events and loss_cases > 30


def raw_bytes(root):
    """Every raw byte sequence: published snapshots, staging and the interruption archive."""
    return {hashlib.sha256(p.read_bytes()).hexdigest() for p in (root / "raw").rglob("*") if p.is_file()} \
        if (root / "raw").exists() else set()


def committed_windows(root):
    database = mt.commitment_path(root)
    if not database.exists():
        return []
    db = sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)
    try:
        return db.execute("SELECT window FROM history ORDER BY generation").fetchall()
    except sqlite3.OperationalError:  # interrupted before the ledger tables were committed
        return []
    finally:
        db.close()


# --------------------------------------------------------------------------- NEW-05

def test_retired_mt5_legacy_entry_never_loads_sdk(tmp_path):
    trap = tmp_path / "trap"
    trap.mkdir()
    marker = tmp_path / "sdk-imported"
    (trap / "MetaTrader5.py").write_text(f"open({str(marker)!r}, 'w').write('imported')\n")
    for argv in ([], ["--approval", PILOT, "--day", "2021-11-08"], ["--approval", PILOT]):
        result = subprocess.run([sys.executable, str(REPO / "scripts" / "probe_mt5_history.py"), *argv],
                                cwd=tmp_path, env={"PYTHONPATH": f"{trap}:{REPO}"}, capture_output=True, text=True)
        assert result.returncode != 0 and "disabled" in result.stderr
    assert not marker.exists()


def test_legacy_module_import_bypass_exposes_no_history_path(monkeypatch):
    from scripts import probe_mt5_history as legacy

    calls = []

    class SDK:
        def __getattr__(self, name):
            calls.append(name)
            raise AssertionError(name)

    with pytest.raises(ValueError, match="disabled"):
        legacy.probe(SDK(), None, [("2020-01-15T14:00:00Z", "2020-01-15T15:00:00Z")], None)
    assert calls == []
    assert not any(name.startswith(("copy_", "capture")) for name in vars(legacy))


def test_discovery_only_remains_available_and_history_free(tmp_path, monkeypatch):
    requests = []

    def worker(request, _timeout):
        requests.append(request["action"])
        return {"status": "READY", "preflight": {"account_environment": "demo", "gold_candidates": ["GOLD"]}}

    monkeypatch.setattr(w.mt5, "call_worker", worker)
    monkeypatch.setattr(w, "xm_dependencies", lambda: None)
    terminal = tmp_path / "terminal64.exe"
    terminal.touch()
    monkeypatch.setattr(w, "terminal", lambda path: terminal)
    args = type("Args", (), dict(symbol=None, run=None, stage="Probe", approve_history=None, resume=False,
                                 server="XMGlobal-Demo", terminal=str(terminal), ticks=False, evidence=None,
                                 date="2020-01-15", authorize_full=None))()
    monkeypatch.setattr(w, "plans", lambda _args: [])
    assert w.xm(args, tmp_path) == 2
    assert requests == ["preflight"]


# --------------------------------------------------------------------------- launcher (NEW-01)

def test_launcher_refuses_retained_store_without_its_export(tmp_path, monkeypatch):
    """A JForex export deleted after capture, with its retained store kept, stops the launcher."""
    from scripts.winprep_r1_iqa import test_independent_r1 as qa

    monkeypatch.setattr(w, "repository", lambda _source: {"repository_sha": "c" * 40, "exporter_sha256": "d" * 64})
    qa.prepare(tmp_path, monkeypatch)
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    target = qa.desktop_export(tmp_path, window)  # writes the export and its retained scope
    shutil.rmtree(target)
    store = target.with_name(target.name + ".jforex-commitment")
    before = sorted((p.name, p.read_bytes()) for p in store.iterdir())
    with pytest.raises(ValueError, match="Retained desktop commitment"):
        qa.prepare(tmp_path, monkeypatch, resume=True)
    assert sorted((p.name, p.read_bytes()) for p in store.iterdir()) == before
    assert not target.exists()
