"""R3 expectations for the 11 unsuccessful outcomes of the unchanged R2 audit suites (independent QA).

The two R2 audit suites (``scripts/winprep_r2_iqa/test_independent_r2.py`` and
``test_continuation_r2.py`` from ``8a35bafe902ab7cce5657a471cf1f820d9592880``) are kept byte-for-byte.
This file does **not** edit them. It imports their fixtures (never their ``test_*`` functions) and
states, for each original outcome that does not succeed on R3, the expectation an R3 audit should
hold instead. Each test names the original case it replaces and the reason. See
``reports/PHASE_02B_HDR2_WINPREP_R3_CLOSURE_IQA.md`` section 4.

Synthetic fixtures and mocked providers only. No broker, network, credential or market data.
"""
from collections import defaultdict
import json
import os
from pathlib import Path
import sqlite3

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts.validate_broker_history import mt5_sources
from scripts.windows import inventory as inv
from scripts.windows import winprep as w
from scripts.winprep_r2_iqa import test_continuation_r2 as c2
from scripts.winprep_r2_iqa import test_independent_r2 as i2

UNREGISTERED = "Unregistered snapshot publication"


@pytest.fixture(autouse=True)
def no_backoff(monkeypatch):
    monkeypatch.setattr(mt.time, "sleep", lambda _seconds: None)


class Recorder:
    """Mocked provider that records every history request and serves the R2 audit's synthetic rows."""

    def __init__(self, stable=False):
        self.inner = i2.Provider(stable=stable)
        self.calls = self.inner.calls

    def __call__(self, request, timeout):
        return self.inner(request, timeout)


def ledger(root):
    with sqlite3.connect(mt.commitment_path(root)) as db:
        return (db.execute("SELECT generation, window, receipt FROM history ORDER BY generation").fetchall(),
                db.execute("SELECT window, digest FROM pending").fetchall())


def refused_everywhere_without_requests(root, plan, match=UNREGISTERED):
    """Resume refuses with ``match`` and issues no request; every other surface refuses; nothing changes."""
    before = i2.state(root)
    provider = Recorder()
    with pytest.raises(ValueError, match=match):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
    assert provider.calls == []
    assert i2.state(root) == before
    i2.assert_refused_everywhere(root, plan)


# --------------------------------------------------------------------------- NEW-06 (independent suite)

def forged_final_extension(tmp_path):
    root, plan, key = i2.observed_capture(tmp_path)
    marker = mt.checkpoint(root, key)
    final = mt.read_json(marker)
    forged = {k: v for k, v in final.items() if k != "file"}
    forged.update(status="TIMEOUT", attempts=final["attempts"] + [
        {"read_status": "TIMEOUT", "status": "TIMEOUT", "history_sync": "UNKNOWN"}])
    pending = marker.with_suffix(".pending")
    pending.write_text(json.dumps(forged))
    return root, plan, key, final, pending


def test_a01_new06_forged_final_extension_is_refused_preserved_and_never_requested(tmp_path):
    """Replaces the strict XPASS of ``test_forged_pending_cannot_reopen_a_final_committed_window``.

    The original passes on R3 only because ``provider.calls == []`` after a swallowed ValueError. This
    states why: refusal as unregistered publication, forged file preserved, ledger unchanged."""
    root, plan, key, final, pending = forged_final_extension(tmp_path)
    history_before, _ = ledger(root)
    refused_everywhere_without_requests(root, plan)
    assert pending.exists() and mt.read_json(mt.checkpoint(root, key)) == final
    assert ledger(root) == (history_before, [])


def test_a02_new06_impact_final_evidence_unchanged_and_resumable_after_manual_review(tmp_path):
    """Replaces ``test_new06_impact_bound_final_evidence_survives_and_forgery_is_recorded``, which
    characterized R2 accepting the forgery and recording a TIMEOUT generation. On R3 nothing is recorded;
    after the operator removes the reviewed artifact, resume accepts with zero requests (window FINAL)."""
    root, plan, key, final, pending = forged_final_extension(tmp_path)
    history_before, _ = ledger(root)
    with pytest.raises(ValueError, match=UNREGISTERED):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=i2.refuse_provider)
    statuses = [json.loads(r)["status"] for _, k, r in ledger(root)[0] if k == key]
    assert "TIMEOUT" not in statuses and statuses[-1] == "OBSERVED"
    pending.unlink()  # manual review outcome: forged artifact removed from the operation folder
    provider = Recorder(stable=True)
    report = mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
    assert provider.calls == [] and report["statuses"] == {"OBSERVED": 1}
    assert ledger(root) == (history_before, [])
    mt.verify_chain(root, plan)


# --------------------------------------------------------------------------- NEW-08 (continuation suite)

def forged_empty(tmp_path):
    root, plan = c2.partial_capture(tmp_path, ok=1)
    key, entry = c2.forged_entry(plan, 2, status="SDK_NO_HISTORY", attempts=[
        {"read_status": "SDK_NO_HISTORY", "status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN"}] * 2)
    pending = mt.checkpoint(root, key).with_suffix(".pending")
    pending.write_text(json.dumps(entry))
    return root, plan, key, pending


def test_a03_new08_forged_empty_reads_are_refused_before_any_request(tmp_path):
    """Replaces the strict XPASS of ``test_forged_empty_reads_for_uncommitted_window_do_not_suppress_the_request``.

    The original returns early on any ValueError. This requires the specific refusal, zero requests for
    every window (not only the forged one), the forged file preserved and no forged generation."""
    root, plan, key, pending = forged_empty(tmp_path)
    refused_everywhere_without_requests(root, plan)
    assert pending.exists() and key not in {k for _, k, _ in ledger(root)[0]}


def test_a04_new08_empty_impact_no_forged_generation_and_genuine_resume_after_review(tmp_path):
    """Replaces ``test_new08_empty_forgery_impact_bound`` (R2 committed the forgery). After review removes
    the artifact, the forged window is requested normally and the empty-read cap counts only real reads."""
    root, plan, key, pending = forged_empty(tmp_path)
    with pytest.raises(ValueError, match=UNREGISTERED):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=i2.refuse_provider)
    assert not any(json.loads(r).get("status") == "SDK_NO_HISTORY" for _, k, r in ledger(root)[0] if k == key)
    pending.unlink()
    provider = Recorder()
    mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
    assert c2.window(plan, 2)[2].isoformat() in provider.calls
    mt.verify_chain(root, plan)


def fabricated_stable_pending(tmp_path):
    """The original ``fabricate_stable_window`` state, stopped before its resume (which now refuses)."""
    root, plan = c2.partial_capture(tmp_path, ok=0, evidence=c2.CLOCK)
    key, kind, start, end = c2.window(plan, 1)
    mapping = mt.clock_for(plan["evidence"], start, end)
    rows = np.array([(mt.epoch_ms(start) // 1000, 9990, 9999, 9980, 9995, 7, 1, 0)], dtype=i2.DTYPE)
    stage = root / "raw" / (key + ".fabricated.part")
    response = mt.save_rows(rows, kind, start, end, stage, mapping)
    snapshot = root / "raw" / f"{key}.{response['sha256']}.csv"
    os.replace(stage, snapshot)
    attempt = {"read_status": "HISTORY_UNKNOWN", "status": "STABLE_COVERAGE_UNKNOWN",
               "history_sync": "VERIFIED_STABLE",
               **{f: response[f] for f in ("sha256", "bytes", "returned_rows") if f in response}}
    _, entry = c2.forged_entry(plan, 1, **{**response, "status": "STABLE_COVERAGE_UNKNOWN",
                                           "history_sync": "VERIFIED_STABLE", "clock_basis": "EVIDENCE_MAPPED",
                                           "clock_evidence": mapping["evidence"], "file": snapshot.name,
                                           "attempts": [{**attempt, "history_sync": "UNKNOWN",
                                                         "status": "HISTORY_UNKNOWN"}, attempt]})
    pending = mt.checkpoint(root, key).with_suffix(".pending")
    pending.write_text(json.dumps(entry))
    return root, plan, key, snapshot, pending


def test_a05_new08_fabricated_rows_never_reach_replay(tmp_path):
    """Replaces ``test_fabricated_rows_for_uncommitted_window_never_reach_replay``. On R3 the original
    fixture's own resume raises ValueError, which ``xfail(raises=AssertionError)`` reports as an ordinary
    failure (not XPASS). The intent of the case is asserted directly here."""
    root, plan, key, snapshot, pending = fabricated_stable_pending(tmp_path)
    with pytest.raises(ValueError, match=UNREGISTERED):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=c2.Disconnecting(0))
    with pytest.raises(ValueError):
        list(mt5_sources(root, "m1", defaultdict(int)))
    assert snapshot.exists() and pending.exists()


def test_a06_new08_fabrication_impact_every_surface_refuses_and_ledger_is_clean(tmp_path):
    """Replaces ``test_new08_fabrication_impact_bound`` (R2: every surface accepted the forgery)."""
    root, plan, key, snapshot, pending = fabricated_stable_pending(tmp_path)
    refused_everywhere_without_requests(root, plan)
    assert not any(k == key for _, k, _ in ledger(root)[0])


def test_a07_new08_out_of_order_forgery_is_refused_before_it_can_enter_the_ledger(tmp_path):
    """Replaces ``test_out_of_order_forged_pending_is_refused_by_the_local_gap_check``.

    The original expected the forgery to be committed and then caught by the M12 gap check (message
    "missing an earlier checkpoint"). R3 refuses it earlier as unregistered, so no non-prefix ledger
    is ever created. The same out-of-order publication with a forged ledger registration is refused
    by the plan-order rule (R3 IQA ``test_new08_registered_intent_is_validated_before_commit``)."""
    root, plan = c2.partial_capture(tmp_path, ok=1)
    key, entry = c2.forged_entry(plan, 4, status="TIMEOUT", attempts=[
        {"read_status": "TIMEOUT", "status": "TIMEOUT", "history_sync": "UNKNOWN"}])
    mt.checkpoint(root, key).with_suffix(".pending").write_text(json.dumps(entry))
    refused_everywhere_without_requests(root, plan)
    committed = [k for _, k, _ in ledger(root)[0]]
    assert key not in committed
    assert set(committed) == set(i2.keys(plan)[:2])  # still the genuine plan-order prefix
    with sqlite3.connect(mt.commitment_path(root)) as db:
        db.execute("INSERT INTO pending VALUES (1, ?, ?)", (key, mt.plan_digest(entry)))
    with pytest.raises(ValueError, match="missing an earlier checkpoint"):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=i2.refuse_provider)


# --------------------------------------------------------------------------- NEW-07 (continuation suite)

def test_a08_new07_emulated_junction_refused_before_any_move(tmp_path, monkeypatch):
    """Replaces the strict XPASS of ``test_junction_like_mt5_interruption_archive_is_refused``; the original
    swallowed ValueError. This requires the specific refusal, staging intact and outside untouched."""
    root, plan, stage, outside, link = c2.interrupted_stage(tmp_path)
    c2.emulate_junction(monkeypatch, link)
    provider = Recorder()
    with pytest.raises(ValueError, match="Linked interruption archive"):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=provider)
    assert provider.calls == []
    assert stage.read_bytes() == b"uncommitted staging bytes\n" and not any(outside.iterdir())


def test_a09_new07_impact_resolution_check_also_catches_reparse_points_hidden_from_is_junction(tmp_path, monkeypatch):
    """Replaces ``test_new07_emulated_impact`` (R2 moved the bytes and every later surface accepted).
    Also hides ``is_junction()``: R3's ``resolve() != absolute()`` check alone must refuse."""
    root, plan, stage, outside, link = c2.interrupted_stage(tmp_path)
    c2.emulate_junction(monkeypatch, link)
    original = Path.is_junction
    monkeypatch.setattr(Path, "is_junction", lambda self: False if self == link else original(self))
    with pytest.raises(ValueError, match="Linked"):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=i2.refuse_provider)
    assert stage.exists() and not any(outside.iterdir())


# --------------------------------------------------------------------------- LIM-2 (continuation suite)

def test_a10_lim2_wildcard_loss_requires_manual_review_with_zero_requests(tmp_path, monkeypatch):
    """Replaces the strict XPASS of ``test_launcher_resume_after_wildcard_deletion_of_window_and_ledger``;
    the original returned on any ValueError. This requires the launcher's manual-review refusal and
    zero requests. (LIM-2 is reduced, not removed: without finish records the case is a first run.)"""
    args = c2.xm_launcher(tmp_path, monkeypatch, i2.Provider())
    w.xm(args, tmp_path)
    for victim in sorted(tmp_path.glob("trial-20200115*")):
        if victim.is_dir():
            for path in sorted(victim.rglob("*"), reverse=True):
                path.rmdir() if path.is_dir() else path.unlink()
            victim.rmdir()
        else:
            victim.unlink()
    args.resume = True
    second = Recorder()
    c2.xm_launcher(tmp_path, monkeypatch, second)
    with pytest.raises(ValueError, match="Manual review required"):
        w.xm(args, tmp_path)
    assert second.calls == []


# --------------------------------------------------------------------------- durable-boundary sweep

def first_window_csvs(root, window):
    """Classify every CSV of ``window``: referenced by the committed ledger, or only by the open intent."""
    history, pending = ledger(root)
    committed = set()
    for _, key, payload in history:
        if key == window:
            receipt = json.loads(payload)
            committed.add(receipt.get("file"))
            committed.update(f"{window}.{a['sha256']}.csv" for a in receipt["attempts"] if "sha256" in a)
    intended = None
    if pending and pending[0][0] == window:
        for suffix in (".pending", ".pending.part"):
            path = mt.checkpoint(root, window).with_suffix(suffix)
            if path.is_file():
                intended = mt.read_json(path).get("file")
                break
    names = sorted(p.name for p in (root / "raw").glob(window + ".*.csv"))
    return [n for n in names if n in committed], [n for n in names if n == intended and n not in committed]


def test_a11_durable_boundary_loss_selects_victims_deterministically(tmp_path, monkeypatch):
    """Replaces the environment-dependent loss half of
    ``test_every_durable_boundary_recovers_and_refuses_lost_evidence``.

    The original deletes ``next(glob(first + ".*.csv"))``: directory order. At the cut between
    ``os.link(stage, snapshot)`` and ``stage.unlink()`` (R3 cut 44, R2 cut 38) the window has two CSVs:
    the committed snapshot and the open intent's published hard link. Deleting the committed snapshot is
    lost evidence and must be refused. Deleting the hard link is not lost evidence: the registered
    staging file still holds the same bytes, and recovery may restore it and continue the open window.
    The R2 baseline behaves identically at cut 38, so this is a fixture ambiguity, not an R3 change."""
    events = i2.total_events(tmp_path, monkeypatch)
    refused = restored = 0
    for fail_at in range(1, events + 1):
        root, plan, _, _ = i2.interrupted(tmp_path, monkeypatch, f"probe-{fail_at}", fail_at)
        committed = i2.committed_windows(root)
        if not committed:
            continue
        first = committed[0][0]
        lost, intended = first_window_csvs(root, first)
        for index, name in enumerate(lost + intended):
            root, plan, _, _ = i2.interrupted(tmp_path, monkeypatch, f"loss-{fail_at}-{index}", fail_at)
            stage = mt.raw_path(root, first).with_suffix(".csv.part")
            staged = stage.is_file() and mt.sha256(stage) == mt.sha256(root / "raw" / name)
            (root / "raw" / name).unlink()
            survivors = i2.state(root)
            if name in lost or not staged:
                with pytest.raises(ValueError):
                    mt.acquire(root, plan, {}, 60, 2, True, {}, runner=i2.refuse_provider)
                assert i2.state(root) == survivors, f"refusal at cut {fail_at} changed surviving evidence"
                refused += 1
            else:
                mt.acquire(root, plan, {}, 60, 2, True, {}, runner=i2.Provider())
                assert (root / "raw" / name).is_file(), f"cut {fail_at}: registered bytes were not restored"
                assert name in {json.loads(r).get("file") for _, k, r in ledger(root)[0] if k == first}
                mt.verify_chain(root, plan)
                inv.inventory(root, "mt5")
                restored += 1
    print(f"durable events={events} committed-loss refusals={refused} registered-link restorations={restored}")
    assert refused > 30 and restored >= 1
