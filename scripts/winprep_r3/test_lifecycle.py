"""Synthetic MT5 acquisition lifecycle regressions."""
import os
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from scripts import mt5_history_export as mt
from scripts.validate_broker_history import mt5_sources, validate
from scripts.winprep_r1_iqa import test_independent_r1 as qa


def initialize(root, plan):
    def interrupted(*_):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        mt.acquire(root, plan, {}, 60, 2, False, {}, runner=interrupted)


@pytest.mark.parametrize("scenario", ["empty", "fabricated_rows", "out_of_order", "final"])
def test_unregistered_pending_never_changes_retained_history(tmp_path, scenario):
    root = tmp_path / "input"
    root.mkdir()
    plan = qa.m1_plan(1)
    first, second, *_ = qa.keys(plan)
    if scenario == "final":
        plan["evidence"] = {"closures": [{"start": plan["start"], "end": plan["end"], "evidence": "c" * 64}]}
        mt.acquire(root, plan, {}, 60, 2, False, {}, runner=qa.forbid)
    else:
        initialize(root, plan)
    key = second if scenario == "out_of_order" else first
    kind, start, end = next(job[1:] for job in mt.jobs(plan) if job[0] == key)
    attempt = {"status": "SDK_NO_HISTORY", "read_status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN"}
    entry = {**attempt, "kind": kind, "start": start.isoformat(), "end": end.isoformat(),
             "plan_sha256": mt.plan_digest(plan), "attempts": [attempt, attempt] if scenario == "empty" else [attempt]}
    if scenario == "fabricated_rows":
        stage = mt.raw_path(root, key).with_suffix(".csv.part")
        stage.write_text("fabricated data\n")
        digest = mt.sha256(stage)
        entry.update(status="STABLE_COVERAGE_UNKNOWN", history_sync="VERIFIED_STABLE", sha256=digest,
                     file=f"{key}.{digest}.csv", bytes=stage.stat().st_size)
    pending = mt.checkpoint(root, key).with_suffix(".pending")
    mt.atomic_json(pending, entry)
    with mt.commitment(root, plan) as db:
        history = db.execute("SELECT * FROM history").fetchall()
    for check in (
        lambda: qa.inv.inventory(root, "mt5"),
        lambda: list(mt5_sources(root, "m1", {})),
        lambda: validate(SimpleNamespace(input=root, output=tmp_path / "out", source="mt5",
                                         cutoff=None, reference=None)),
        lambda: mt.acquire(root, plan, {}, 60, 2, True, {}, runner=qa.forbid),
    ):
        with pytest.raises(ValueError):
            check()
    assert pending.exists()
    assert not list((tmp_path / "out").rglob("*.csv"))
    with mt.commitment(root, plan) as db:
        assert db.execute("SELECT * FROM history").fetchall() == history
        assert db.execute("SELECT * FROM pending").fetchall() == []


@pytest.mark.parametrize("scenario", ["out_of_order", "history", "stability", "identity"])
def test_registered_pending_is_validated_before_publication(tmp_path, scenario):
    plan = qa.m1_plan(1)
    initialize(tmp_path, plan)
    key, kind, start, end = list(mt.jobs(plan))[scenario == "out_of_order"]
    attempt = {"status": "SDK_NO_HISTORY", "read_status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN"}
    entry = {**attempt, "kind": kind, "start": start.isoformat(), "end": end.isoformat(),
             "plan_sha256": mt.plan_digest(plan), "attempts": [attempt]}
    message = "earlier checkpoint"
    if scenario == "history":
        entry["attempts"] *= 2
        message = "acquisition history"
    elif scenario == "stability":
        entry["status"] = "STABLE_COVERAGE_UNKNOWN"
        message = "stability"
    elif scenario == "identity":
        entry["end"] = start.isoformat()
        message = "window mismatch"
    marker = mt.checkpoint(tmp_path, key)
    mt.atomic_json(marker.with_suffix(".pending.part"), entry)
    with mt.commitment(tmp_path, plan) as db, db:
        db.execute("INSERT INTO pending VALUES (1, ?, ?)", (key, mt.plan_digest(entry)))
    with pytest.raises(ValueError, match=message):
        mt.acquire(tmp_path, plan, {}, 60, 2, True, {}, runner=qa.forbid)
    assert not marker.exists()
    with mt.commitment(tmp_path, plan) as db:
        assert db.execute("SELECT * FROM history").fetchall() == []


def make_redirect(path, outside):
    if os.name == "nt":
        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(path), str(outside)], check=True)
        assert path.is_junction()
    else:
        path.symlink_to(outside, target_is_directory=True)


@pytest.mark.parametrize("relative", ["interrupted", "raw/interrupted", "checkpoints/interrupted",
                                     "raw", "checkpoints"])
def test_interruption_storage_cannot_be_redirected(tmp_path, monkeypatch, relative):
    root = tmp_path / "input"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    plan = qa.m1_plan(1)
    initialize(root, plan)
    redirect = root / relative
    directory = redirect.parent if redirect.name == "interrupted" else redirect
    stage = directory / "staged.part"
    if directory == redirect:
        directory.rmdir()
    make_redirect(redirect, outside)
    try:
        stage.write_bytes(b"staging")
        if os.name != "nt":
            original = Path.is_symlink
            monkeypatch.setattr(Path, "is_symlink", lambda path: path != redirect and original(path))
        with pytest.raises(ValueError, match="Linked"):
            mt.acquire(root, plan, {}, 60, 2, True, {}, runner=qa.forbid)
        assert stage.read_bytes() == b"staging"
        assert list(outside.iterdir()) == ([outside / "staged.part"] if directory == redirect else [])
    finally:
        redirect.rmdir() if os.name == "nt" else redirect.unlink()


def test_finished_launcher_window_with_both_stores_missing_requires_manual_review(tmp_path, monkeypatch):
    launcher = qa.w
    meta = {"account_environment": "demo"}
    monkeypatch.setattr(launcher, "xm_dependencies", lambda: None)
    monkeypatch.setattr(launcher, "terminal", lambda _: tmp_path / "terminal.exe")
    monkeypatch.setattr(launcher, "storage", lambda *_: None)
    monkeypatch.setattr(launcher, "repository", lambda _: {})
    monkeypatch.setattr(mt, "stable_identity", lambda _: {})
    feed = qa.Feed()

    def worker(request, timeout):
        if request["action"] == "preflight":
            return {"status": "READY", "preflight": meta}
        return feed(request, timeout)

    monkeypatch.setattr(mt, "call_worker", worker)
    args = SimpleNamespace(stage="Pilot", window="2020-01-15", ticks=False, symbol="GOLD", terminal=None,
                           server="XMGlobal-Demo", run="trial", resume=False, evidence=None,
                           authorize_full=None, approve_history=qa.PILOT)
    launcher.xm(args, tmp_path)
    target = tmp_path / "trial-20200115"
    shutil.rmtree(target)
    mt.commitment_path(target).unlink()
    feed = qa.forbid
    args.resume = True
    with pytest.raises(ValueError, match="Manual review required"):
        launcher.xm(args, tmp_path)
    assert not target.exists()
