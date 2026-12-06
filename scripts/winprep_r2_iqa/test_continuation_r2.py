"""Continuation probes for the interrupted independent R2 audit (synthetic fixtures, mocked providers only).

Adds the adversarial probes that were outstanding when the first R2 audit session stopped:

* forged ``.pending`` recovery for windows that have **no** committed receipt (NEW-08), including an
  out-of-order forgery that leaves a non-prefix committed set (relevant to the M12 equivalence claim);
* retained-commitment reconciliation after single-window and ledger-only rollback;
* interruption-archive redirection with Windows-junction semantics emulated on Linux (NEW-07);
* launcher ``-Resume`` after a single wildcard deletion removes a window and its sibling ledger;
* a static sweep of retired legacy history entry points.

Every assertion states the secure behaviour. ``xfail(strict=True)`` records a confirmed gap and turns
into a failure once the gap is closed. No broker, network, credential or market data is used.
"""
import ast
from collections import defaultdict
import json
import os
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts.validate_broker_history import mt5_sources
from scripts.windows import inventory as inv
from scripts.windows import winprep as w
from scripts.winprep_r2_iqa.test_independent_r2 import (
    DTYPE, PILOT, Provider, assert_refused_everywhere, keys, plan_for, refuse_provider, state)

REPO = Path(__file__).resolve().parents[2]
CLOCK = {"clock": [{"start": "2020-01-01T00:00:00Z", "end": "2020-02-01T00:00:00Z", "season": "winter",
                    "source_offset_minutes": 0, "request_offset_minutes": 0, "evidence": "synthetic"}]}


class Disconnecting:
    """Mocked SDK worker: serves the first ``ok`` distinct windows, then reports DISCONNECTED (aborts)."""

    def __init__(self, ok=0):
        self.inner, self.ok, self.calls, self.windows = Provider(), ok, [], []

    def __call__(self, request, timeout):
        self.calls.append(request["start"])
        if request["start"] not in self.windows:
            self.windows.append(request["start"])
        if len(self.windows) > self.ok:
            return {"status": "DISCONNECTED"}
        return self.inner(request, timeout)


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch):
    monkeypatch.setattr(mt.time, "sleep", lambda _seconds: None)


def window(plan, index):
    key, kind, start, end = list(mt.jobs(plan))[index]
    return key, kind, start, end


def partial_capture(tmp_path, ok, evidence=None):
    """Windows before ``ok`` are captured, window ``ok`` is DISCONNECTED, later windows have no receipt."""
    root = tmp_path / "capture"
    root.mkdir()
    plan = plan_for(1)
    if evidence:
        plan["evidence"] = evidence
    report = mt.acquire(root, plan, {}, 60, 2, False, {}, runner=Disconnecting(ok))
    assert report["outcome"] == "CAPTURE_FAILED"
    return root, plan


def forged_entry(plan, index, **fields):
    key, kind, start, end = window(plan, index)
    entry = {"kind": kind, "start": start.isoformat(), "end": end.isoformat(), "missing_ratio": None,
             "plan_sha256": mt.plan_digest(plan), "history_sync": "UNKNOWN", "clock_basis": "UNVERIFIED",
             "clock_evidence": None, "coverage_verified": False}
    entry.update(fields)
    return key, entry


def ledger_rows(root):
    with sqlite3.connect(mt.commitment_path(root)) as db:
        return db.execute("SELECT generation, window, receipt FROM history ORDER BY generation").fetchall()


# --------------------------------------------------------------------------- legitimate pending shape (control)

def test_control_genuine_pending_for_a_new_window_has_one_unconfirmed_attempt(tmp_path, monkeypatch):
    """A crash between the local .pending and intent registration is the only legitimate unregistered pending.
    For a window with no receipt it always carries exactly one attempt with no stability claim; recovery
    of that genuine state must keep working (guards the remedy proposed for NEW-08)."""
    root = tmp_path / "capture"
    root.mkdir()
    plan = plan_for(1)
    original = mt.commit_attempt

    def cut(*_args, **_kwargs):
        raise KeyboardInterrupt("cut before intent registration")

    monkeypatch.setattr(mt, "commit_attempt", cut)
    with pytest.raises(KeyboardInterrupt):
        mt.acquire(root, plan, {}, 60, 2, False, {}, runner=Provider(stable=True))
    pending, = (root / "checkpoints").glob("*.pending")
    entry = mt.read_json(pending)
    assert not mt.checkpoint(root, pending.stem).exists()
    assert len(entry["attempts"]) == 1 and entry["history_sync"] == "UNKNOWN"
    assert entry["status"] not in {"OBSERVED", "STABLE_COVERAGE_UNKNOWN", "HISTORY_UNSTABLE"}
    monkeypatch.setattr(mt, "commit_attempt", original)
    provider = Provider(stable=True)
    mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
    mt.verify_chain(root, plan)


# --------------------------------------------------------------------------- NEW-08 forged pending, no receipt

@pytest.mark.xfail(strict=True, raises=AssertionError, reason="NEW-08: an artifact-only .pending for a window with no committed receipt "
                                       "may carry fabricated EMPTY reads; recovery commits them and resume never "
                                       "asks the provider for that window")
def test_forged_empty_reads_for_uncommitted_window_do_not_suppress_the_request(tmp_path):
    root, plan = partial_capture(tmp_path, ok=1)
    key, entry = forged_entry(plan, 2, status="SDK_NO_HISTORY", attempts=[
        {"read_status": "SDK_NO_HISTORY", "status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN"}] * 2)
    assert not mt.checkpoint(root, key).exists()
    mt.checkpoint(root, key).with_suffix(".pending").write_text(json.dumps(entry))
    provider = Provider()
    try:
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
    except ValueError:
        return  # refusal is secure
    assert window(plan, 2)[2].isoformat() in provider.calls, "forged empty reads replaced a provider request"


def test_new08_empty_forgery_impact_bound(tmp_path):
    """Characterizes NEW-08 (empty variant): the outcome is never COMPLETE and the forgery stays retained."""
    root, plan = partial_capture(tmp_path, ok=1)
    key, entry = forged_entry(plan, 2, status="SDK_NO_HISTORY", attempts=[
        {"read_status": "SDK_NO_HISTORY", "status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN"}] * 2)
    mt.checkpoint(root, key).with_suffix(".pending").write_text(json.dumps(entry))
    provider = Provider()
    summary = mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
    assert window(plan, 2)[2].isoformat() not in provider.calls  # the window was never requested
    assert summary["outcome"] != "COMPLETE" and summary["coverage_verified"] is False
    assert summary["statuses"].get("SDK_NO_HISTORY") == 1
    assert any(k == key and json.loads(r)["status"] == "SDK_NO_HISTORY" for _, k, r in ledger_rows(root))
    mt.verify_chain(root, plan)  # the forged generation is indistinguishable from a provider response


def fabricate_stable_window(tmp_path):
    root, plan = partial_capture(tmp_path, ok=0, evidence=CLOCK)
    key, kind, start, end = window(plan, 1)
    mapping = mt.clock_for(plan["evidence"], start, end)
    assert mapping
    rows = np.array([(mt.epoch_ms(start) // 1000, 9990, 9999, 9980, 9995, 7, 1, 0)], dtype=DTYPE)
    stage = root / "raw" / (key + ".fabricated.part")
    response = mt.save_rows(rows, kind, start, end, stage, mapping)
    assert response["status"] == "HISTORY_UNKNOWN"
    snapshot = root / "raw" / f"{key}.{response['sha256']}.csv"
    os.replace(stage, snapshot)
    attempt = {"read_status": "HISTORY_UNKNOWN", "status": "STABLE_COVERAGE_UNKNOWN",
               "history_sync": "VERIFIED_STABLE",
               **{f: response[f] for f in ("sha256", "bytes", "returned_rows") if f in response}}
    _, entry = forged_entry(plan, 1, **{**response, "status": "STABLE_COVERAGE_UNKNOWN",
                                        "history_sync": "VERIFIED_STABLE", "clock_basis": "EVIDENCE_MAPPED",
                                        "clock_evidence": mapping["evidence"], "file": snapshot.name,
                                        "attempts": [{**attempt, "history_sync": "UNKNOWN",
                                                      "status": "HISTORY_UNKNOWN"}, attempt]})
    mt.checkpoint(root, key).with_suffix(".pending").write_text(json.dumps(entry))
    # The resume that recovers the forgery loses its connection again on the first window and aborts.
    summary = mt.acquire(root, plan, {}, 60, 2, True, {}, runner=Disconnecting(0))
    return root, plan, key, snapshot, summary


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="NEW-08: an artifact-only .pending for a window with no committed receipt "
                                       "is committed with a stability claim one read cannot produce, and replay "
                                       "yields its fabricated rows")
def test_fabricated_rows_for_uncommitted_window_never_reach_replay(tmp_path):
    root, plan, key, snapshot, _ = fabricate_stable_window(tmp_path)
    yielded = [str(item[0]) for item in mt5_sources(root, "m1", defaultdict(int))]
    assert str(snapshot) not in yielded, "fabricated, never-requested rows were yielded by replay"


def test_new08_fabrication_impact_bound(tmp_path):
    """Characterizes NEW-08 (fabrication variant): every surface accepts, replay yields the bytes, but the
    chunk is counted as non-observed (a 'serious' diagnostic flag) and the forgery is retained."""
    root, plan, key, snapshot, summary = fabricate_stable_window(tmp_path)
    assert summary["outcome"] == "CAPTURE_FAILED"
    mt.verify_chain(root, plan)
    inv.inventory(root, "mt5")
    stats = defaultdict(int)
    yielded = list(mt5_sources(root, "m1", stats))
    assert [str(item[0]) for item in yielded] == [str(snapshot)]
    assert yielded[0][-1]["status"] == "STABLE_COVERAGE_UNKNOWN"
    assert stats["non_observed_chunks"] >= 1 and stats["unattempted_chunks"] >= 1
    assert any(k == key and json.loads(r)["history_sync"] == "VERIFIED_STABLE" for _, k, r in ledger_rows(root))


def test_out_of_order_forged_pending_is_refused_by_the_local_gap_check(tmp_path):
    """A forged first-attempt pending for a later window is committed during recovery, producing a
    non-prefix committed set that verify_retained alone accepts. Only the R1 local gap check (M12) refuses
    it, so M12 is not behaviourally equivalent. The forgery is retained and the operation stays refused."""
    root, plan = partial_capture(tmp_path, ok=1)
    key, entry = forged_entry(plan, 4, status="TIMEOUT", attempts=[
        {"read_status": "TIMEOUT", "status": "TIMEOUT", "history_sync": "UNKNOWN"}])
    mt.checkpoint(root, key).with_suffix(".pending").write_text(json.dumps(entry))
    with pytest.raises(ValueError, match="missing an earlier checkpoint"):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=refuse_provider)
    committed = {k for _, k, _ in ledger_rows(root)}
    assert key in committed and window(plan, 2)[0] not in committed  # non-prefix committed set retained
    mt.verify_retained(root, plan)  # the retained comparison alone accepts the gapped chain
    assert_refused_everywhere(root, plan)


# --------------------------------------------------------------------------- retained reconciliation

def full_capture(tmp_path):
    root = tmp_path / "capture"
    root.mkdir()
    plan = plan_for(1)
    mt.acquire(root, plan, {}, 60, 2, False, {}, runner=Provider())
    return root, plan


def test_single_window_rolled_back_to_its_previous_generation_is_refused(tmp_path):
    root, plan = full_capture(tmp_path)
    key = keys(plan)[2]
    generations = [json.loads(r) for _, k, r in ledger_rows(root) if k == key]
    assert len(generations) >= 2
    older, newer = generations[-2], generations[-1]
    marker = mt.checkpoint(root, key)
    mt.atomic_json(marker, older)
    mt.atomic_json(marker.with_suffix(".chain"), {"sha256": mt.plan_digest(older)})
    kept = {a["sha256"] for a in older["attempts"] if "sha256" in a}
    for attempt in newer["attempts"]:
        if "sha256" in attempt and attempt["sha256"] not in kept:
            (root / "raw" / f"{key}.{attempt['sha256']}.csv").unlink()
    assert_refused_everywhere(root, plan)


@pytest.mark.parametrize("dropped", [1, 3])
def test_ledger_restored_from_an_older_backup_without_recomputed_heads_is_refused(tmp_path, dropped):
    root, plan = full_capture(tmp_path)
    with sqlite3.connect(mt.commitment_path(root)) as db:
        last, = db.execute("SELECT MAX(generation) FROM history").fetchone()
        db.execute("DELETE FROM history WHERE generation > ?", (last - dropped,))
    assert_refused_everywhere(root, plan)


def test_ledger_with_a_second_operation_scope_is_refused(tmp_path):
    root, plan = full_capture(tmp_path)
    with sqlite3.connect(mt.commitment_path(root)) as db:
        scope, = db.execute("SELECT scope FROM operation").fetchone()
        db.execute("INSERT INTO operation VALUES (?)", (scope,))
    assert_refused_everywhere(root, plan)


# --------------------------------------------------------------------------- NEW-07 archive redirection

def interrupted_stage(tmp_path):
    root, plan = partial_capture(tmp_path, ok=1)
    key = keys(plan)[2]
    stage = mt.raw_path(root, key).with_suffix(".csv.part")
    stage.write_bytes(b"uncommitted staging bytes\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "raw" / "interrupted"
    link.symlink_to(outside, target_is_directory=True)
    return root, plan, stage, outside, link


def test_control_symlinked_mt5_interruption_archive_is_refused(tmp_path):
    root, plan, stage, outside, _ = interrupted_stage(tmp_path)
    with pytest.raises(ValueError, match="Linked interruption archive"):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=refuse_provider)
    assert stage.read_bytes() == b"uncommitted staging bytes\n" and not any(outside.iterdir())


def emulate_junction(monkeypatch, link):
    """CPython on Windows reports a directory junction as not a symlink (only IO_REPARSE_TAG_SYMLINK sets
    S_IFLNK). Emulate that for one planted link; path resolution still follows it, as on NTFS."""
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda self: False if self == link else original(self))


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="NEW-07 (emulated junction semantics, not verified on Windows): the MT5 "
                                       "interruption archive checks is_symlink() only, so staging bytes are moved "
                                       "through a junction out of the private operation folder")
def test_junction_like_mt5_interruption_archive_is_refused(tmp_path, monkeypatch):
    root, plan, stage, outside, link = interrupted_stage(tmp_path)
    emulate_junction(monkeypatch, link)
    try:
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=Provider())
    except ValueError:
        pass
    assert not any(outside.iterdir()), "staging bytes left the private folder through the junction"


def test_new07_emulated_impact(tmp_path, monkeypatch):
    """Characterizes NEW-07 under emulation: the move happens before any refusal, and later surfaces do
    not notice the redirected archive (the interrupted directory is not part of the chain)."""
    root, plan, stage, outside, link = interrupted_stage(tmp_path)
    emulate_junction(monkeypatch, link)
    mt.acquire(root, plan, {}, 60, 2, True, {}, runner=Provider())
    moved = list(outside.iterdir())
    assert len(moved) == 1 and moved[0].read_bytes() == b"uncommitted staging bytes\n"
    assert not stage.exists()
    mt.verify_chain(root, plan)
    inv.inventory(root, "mt5")


# --------------------------------------------------------------------------- launcher safety

def xm_launcher(tmp_path, monkeypatch, provider):
    meta = {"account_environment": "demo", "gold_candidates": ["GOLD"]}
    monkeypatch.setattr(w, "xm_dependencies", lambda: None)
    monkeypatch.setattr(w, "terminal", lambda _explicit: Path("C:/XM/terminal64.exe"))
    monkeypatch.setattr(w, "storage", lambda root, _minimum=None: (root, 10 ** 12))
    monkeypatch.setattr(w.mt5, "stable_identity", lambda _meta: {"server": "XMGlobal-Demo"})
    monkeypatch.setattr(w, "emit", lambda _value: None)
    # Pinned so a mutated exporter in a disposable mutation worktree is not refused for being dirty;
    # checkout cleanliness is covered by the developer and R1 suites, not probed here.
    monkeypatch.setattr(w, "repository", lambda _source: {"repository_sha": "0" * 40, "exporter_sha256": "0" * 64})

    def worker(request, timeout):
        if request["action"] == "preflight":
            return {"status": "READY", "preflight": meta}
        return provider(request, timeout)

    monkeypatch.setattr(w.mt5, "call_worker", worker)
    return SimpleNamespace(server="XMGlobal-Demo", terminal=None, symbol="GOLD", run="trial", stage="Pilot",
                           window="2020-01-15", ticks=False, resume=False, authorize_full=None, evidence=None,
                           approve_history=PILOT)


def test_launcher_resume_refuses_window_folder_deleted_with_ledger_retained(tmp_path, monkeypatch):
    first = Provider()
    args = xm_launcher(tmp_path, monkeypatch, first)
    w.xm(args, tmp_path)
    assert first.calls
    target, = [p for p in tmp_path.iterdir() if p.is_dir() and p.name.startswith("trial-2020")]
    for path in sorted(target.rglob("*"), reverse=True):
        path.rmdir() if path.is_dir() else path.unlink()
    target.rmdir()
    args.resume = True
    xm_launcher(tmp_path, monkeypatch, refuse_provider)
    with pytest.raises(ValueError, match="retained committed"):
        w.xm(args, tmp_path)


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="LIMITATION (documented loss of both stores, not an implementation defect): "
                                       "one wildcard deletion removes a window folder and its same-prefix sibling "
                                       "ledger; launcher -Resume re-requests the window although its own operation "
                                       "event records show the window finished")
def test_launcher_resume_after_wildcard_deletion_of_window_and_ledger(tmp_path, monkeypatch):
    args = xm_launcher(tmp_path, monkeypatch, Provider())
    w.xm(args, tmp_path)
    operation = tmp_path / "trial-operation"
    finished = [mt.read_json(p) for p in operation.glob("*.result.json")]
    assert finished and all(item["event"] for item in finished)
    victims = sorted(tmp_path.glob("trial-20200115*"))
    assert {p.name for p in victims} == {"trial-20200115", "trial-20200115.mt5-commitment.sqlite"}
    for victim in victims:
        if victim.is_dir():
            for path in sorted(victim.rglob("*"), reverse=True):
                path.rmdir() if path.is_dir() else path.unlink()
            victim.rmdir()
        else:
            victim.unlink()
    args.resume = True
    second = Provider()
    xm_launcher(tmp_path, monkeypatch, second)
    try:
        w.xm(args, tmp_path)
    except ValueError:
        return
    assert second.calls == [], "a window the operation log records as finished was silently re-acquired"


# --------------------------------------------------------------------------- retired legacy entry points

HISTORY_CALLS = {"copy_rates_range", "copy_ticks_range", "copy_rates_from", "copy_rates_from_pos",
                 "copy_ticks_from"}


def test_only_the_authorized_mt5_exporter_calls_history_apis():
    callers = set()
    for path in (REPO / "scripts").rglob("*.py"):
        if "test" in path.name or "winprep_r" in str(path.parent) or path.parent.name == "__pycache__":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if any(isinstance(node, ast.Attribute) and node.attr in HISTORY_CALLS for node in ast.walk(tree)):
            callers.add(path.relative_to(REPO).as_posix())
    assert callers == {"scripts/mt5_history_export.py"}


def test_only_the_authorized_jforex_exporter_reads_history():
    readers = {path.relative_to(REPO).as_posix() for path in (REPO / "scripts").rglob("*.java")
               if "getHistory()" in path.read_text(encoding="utf-8")
               and "Proxy.newProxyInstance" not in path.read_text(encoding="utf-8")}
    assert readers == {"scripts/JForexHistoryExport.java"}
    legacy = (REPO / "scripts/JForexHistoryProbe.java").read_text(encoding="utf-8")
    assert "getHistory" not in legacy and "AUTHORIZATION_REQUIRED" in legacy


def test_retired_mt5_entry_point_has_no_sdk_surface():
    from scripts import probe_mt5_history as legacy
    source = (REPO / "scripts/probe_mt5_history.py").read_text(encoding="utf-8")
    assert "MetaTrader5" not in source and "initialize" not in source
    with pytest.raises(ValueError, match="disabled"):
        legacy.probe(object(), None, [], None)
