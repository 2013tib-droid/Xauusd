"""Independent R3 closure probes for NEW-06, NEW-07 and NEW-08 (Phase 02B HDR2 WINPREP).

Synthetic fixtures and a mocked provider only. No broker, network, credential or real
historical data is used. Every test asserts the secure behaviour, except the tests named
``test_characterize_*``: those pin a documented limitation so that a change is noticed.

The fixtures here are written for this audit and do not import the candidate's own R3
tests or the earlier QA helpers. The suite runs on Linux and on native Windows; the
junction cases use ``mklink /J`` on Windows and an emulation of junction path semantics
on POSIX (see ``make_link``).
"""
import collections
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import importlib.util
from contextlib import contextmanager
from uuid import uuid4
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts.validate_broker_history import mt5_sources, validate
from scripts.windows import inventory as inv
from scripts.windows import winprep as w

UTC = timezone.utc
START = datetime(2020, 1, 15, 14, tzinfo=UTC)
CLOCK = {"start": "2020-01-01T00:00:00Z", "end": "2020-02-01T00:00:00Z", "season": "winter",
         "source_offset_minutes": 0, "request_offset_minutes": 0, "evidence": "iqa-r3-synthetic"}
DTYPE = [(name, "i8") for name in ("time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume")]
NATIVE_WINDOWS = os.name == "nt"


# --------------------------------------------------------------------------- fixtures

@pytest.fixture(autouse=True)
def no_backoff(monkeypatch):
    monkeypatch.setattr(mt.time, "sleep", lambda _seconds: None)


def plan_for(windows=4, coverage=(), closures=()):
    """``windows`` one-minute m1 windows from 2020-01-15T14:00Z; optional OBSERVED coverage or closures."""
    end = START + timedelta(minutes=windows)
    evidence = {"clock": [dict(CLOCK)]}
    plan = {"schema": mt.SCHEMA, "action": "acquire", "start": START.isoformat(), "end": end.isoformat(),
            "chunk_minutes": 1, "kinds": ["m1"], "identity": {}, "evidence": evidence}
    if coverage:
        evidence["coverage"] = {}
        for index in coverage:
            key, _, lo, hi = list(mt.jobs(plan))[index]
            evidence["coverage"][key] = stable_fingerprint(lo, hi)
    if closures:
        evidence["closures"] = []
        for index in closures:
            _, _, lo, hi = list(mt.jobs(plan))[index]
            evidence["closures"].append({"start": lo.isoformat().replace("+00:00", "Z"),
                                         "end": hi.isoformat().replace("+00:00", "Z"), "evidence": "d" * 64})
    return plan


def rows_for(lower, price=2000):
    return np.array([(int(lower.timestamp()), price, price + 5, price - 5, price, 1, 1, 0)], dtype=DTYPE)


def stable_fingerprint(lower, upper):
    with tempfile.TemporaryDirectory() as scratch:
        result = mt.save_rows(rows_for(lower), "m1", lower, upper, Path(scratch) / "fingerprint.csv", CLOCK)
    return {"row_count": result["row_count"], "sha256": result["sha256"]}


class Provider:
    """Mocked SDK worker. ``script`` maps window index to a list of read behaviours.

    Behaviours: ``stable`` (identical rows every read), ``drift`` (different rows every
    read), ``empty`` (no rows), ``disconnect``. The last behaviour repeats.
    """

    def __init__(self, plan, script=None, default="stable"):
        self.index = {key: n for n, (key, *_rest) in enumerate(mt.jobs(plan))}
        self.script = script or {}
        self.default = default
        self.calls = []

    def __call__(self, request, _timeout):
        lower = datetime.fromisoformat(request["start"])
        upper = datetime.fromisoformat(request["end"])
        key = f"{lower:%Y%m%dT%H%MZ}_{upper:%Y%m%dT%H%MZ}_{request['kind']}"
        n = self.index[key]
        seen = sum(1 for item in self.calls if item == key)
        self.calls.append(key)
        plan = self.script.get(n, [self.default])
        behaviour = plan[min(seen, len(plan) - 1)]
        if behaviour == "disconnect":
            return {"status": "DISCONNECTED"}
        if behaviour == "empty":
            rows = np.array([], dtype=DTYPE)
        elif behaviour == "drift":
            rows = rows_for(lower, 2000 + len(self.calls))
        else:
            rows = rows_for(lower)
        return mt.save_rows(rows, "m1", lower, upper, Path(request["stage"]), request.get("mapping"))


def forbid(*_args, **_kwargs):
    pytest.fail("Provider history surface was reached")


def keys(plan):
    return [key for key, *_ in mt.jobs(plan)]


def window(plan, index):
    return list(mt.jobs(plan))[index]


def run(root, plan, provider, resume=False):
    return mt.acquire(root, plan, {}, 60, 2, resume, {"account_environment": "demo"}, runner=provider)


def ledger(root):
    db = sqlite3.connect(mt.commitment_path(root).absolute().as_uri() + "?mode=ro", uri=True)
    try:  # closed explicitly: an open handle blocks deletion on Windows
        return (db.execute("SELECT * FROM history ORDER BY generation").fetchall(),
                db.execute("SELECT * FROM pending").fetchall())
    finally:
        db.close()


def ledger_write(root, sql, params=()):
    db = sqlite3.connect(mt.commitment_path(root))
    try:
        with db:
            db.execute(sql, params)
    finally:
        db.close()


def tree(*roots):
    """Byte-level snapshot of every file under the given roots (lock files excluded)."""
    found = {}
    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if path.name == ".capture.lock" or path.is_dir():
                continue
            found[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def state(root):
    return tree(root), ledger(root)


def surfaces(root, tmp_path, plan):
    """Every consumer of MT5 evidence: recovery/resume, inventory, replay and dataset validation."""
    out = tmp_path / f"validator-out-{uuid4().hex}"
    return {
        "resume": lambda: run(root, plan, forbid, resume=True),
        "inventory": lambda: inv.inventory(root, "mt5"),
        "replay": lambda: list(mt5_sources(root, "m1", collections.defaultdict(int))),
        "validate": lambda: validate(NS(input=root, output=out, source="mt5", cutoff=None, reference=None)),
    }


def assert_refused_everywhere(root, tmp_path, plan, match=None):
    before = state(root)
    messages = {}
    for name, call in surfaces(root, tmp_path, plan).items():
        with pytest.raises(ValueError) as error:
            call()
        messages[name] = str(error.value)
        assert state(root) == before, f"{name} changed evidence while refusing"
    assert not [p for p in tmp_path.glob("validator-out-*/**/*.csv")]
    if match:
        assert match in messages["resume"], messages
    return messages


def assert_accepted_everywhere(root, tmp_path, plan):
    for name, call in surfaces(root, tmp_path, plan).items():
        if name != "resume":
            call()


def forge(root, plan, index, attempts, status="SDK_NO_HISTORY", history_sync="UNKNOWN", **extra):
    key, kind, lo, hi = window(plan, index)
    entry = {"kind": kind, "start": lo.isoformat(), "end": hi.isoformat(), "plan_sha256": mt.plan_digest(plan),
             "missing_ratio": None, "status": status, "history_sync": history_sync, "attempts": attempts,
             "clock_basis": "EVIDENCE_MAPPED", "clock_evidence": CLOCK["evidence"], "coverage_verified": False,
             **extra}
    return key, entry


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


class Crash(BaseException):
    """Stands in for process termination (Ctrl+C or kill) at a chosen persistence boundary."""


def crash_injector(monkeypatch, at, log=None, module=mt):
    """Raise ``Crash`` at the ``at``-th persistence boundary.

    Boundaries are: every os.replace/os.link/os.fsync/Path.unlink, and both sides of each
    SQLite commitment transaction (before the body runs and after it committed).
    """
    count = [0]
    originals = {"replace": os.replace, "link": os.link, "fsync": os.fsync}
    real_unlink = Path.unlink
    real_commitment = module.commitment

    def tick(label):
        count[0] += 1
        if log is not None:
            log.append(label)
        if count[0] == at:
            raise Crash(label)

    def wrap(name):
        def call(*args, **kwargs):
            tick(name)
            return originals[name](*args, **kwargs)
        return call

    for name in originals:
        monkeypatch.setattr(os, name, wrap(name))

    def unlink(self, *args, **kwargs):
        tick("unlink")
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", unlink)

    @contextmanager
    def commitment(root, plan, initialize=False):
        tick("sqlite-enter")
        with real_commitment(root, plan, initialize) as db:
            yield db
        tick("sqlite-exit")

    monkeypatch.setattr(module, "commitment", commitment)

    def restore():
        for name, function in originals.items():
            monkeypatch.setattr(os, name, function)
        monkeypatch.setattr(Path, "unlink", real_unlink)
        monkeypatch.setattr(module, "commitment", real_commitment)

    return count, restore


# --------------------------------------------------------------------------- controls

def test_control_clean_acquisition_is_accepted_everywhere(tmp_path):
    plan = plan_for(4, coverage=(0, 1), closures=(3,))
    root = tmp_path / "w"
    root.mkdir()
    provider = Provider(plan, {2: ["empty"]})
    summary = run(root, plan, provider)
    statuses = {k: mt.read_json(mt.checkpoint(root, k))["status"] for k in keys(plan)}
    assert list(statuses.values()) == ["OBSERVED", "OBSERVED", "EMPTY_UNCLASSIFIED", "CALENDAR_CLOSED"]
    assert summary["statuses"]
    history, pending = ledger(root)
    assert pending == [] and [row[1] for row in history] == [keys(plan)[i] for i in (0, 0, 1, 1, 2, 2, 3)]
    assert_accepted_everywhere(root, tmp_path, plan)
    # A further resume asks only for the unfinished window and only up to the empty-read cap.
    again = Provider(plan, {2: ["empty"]})
    run(root, plan, again, resume=True)
    assert again.calls == []


# --------------------------------------------------------------------------- NEW-06

@pytest.fixture
def final_window(tmp_path):
    plan = plan_for(3, coverage=(0, 1, 2))
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan))
    assert all(mt.read_json(mt.checkpoint(root, k))["status"] == "OBSERVED" for k in keys(plan))
    return root, plan


@pytest.mark.parametrize("variant", ["append-empty", "append-drift", "replace-with-empty", "exact-copy-plus-flag"])
def test_new06_unregistered_pending_cannot_reopen_final_window(final_window, tmp_path, variant):
    root, plan = final_window
    key = keys(plan)[1]
    committed = mt.read_json(mt.checkpoint(root, key))
    empty = {"read_status": "SDK_NO_HISTORY", "status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN"}
    if variant == "append-empty":
        entry = {**committed, "status": "SDK_NO_HISTORY", "attempts": committed["attempts"] + [empty]}
        for field in ("file", "sha256", "bytes", "returned_rows"):
            entry.pop(field, None)
        entry["history_sync"] = "UNKNOWN"
    elif variant == "append-drift":
        entry = {**committed, "status": "HISTORY_UNSTABLE", "history_sync": "UNSTABLE",
                 "attempts": committed["attempts"] + [{**committed["attempts"][-1], "status": "HISTORY_UNSTABLE",
                                                         "history_sync": "UNSTABLE"}]}
    elif variant == "replace-with-empty":
        _, entry = forge(root, plan, 1, [empty])
    else:
        entry = {**committed, "coverage_verified": False}
    write_json(mt.checkpoint(root, key).with_suffix(".pending"), entry)
    for _ in range(3):  # repeated restart attempts stay refused and change nothing
        assert_refused_everywhere(root, tmp_path, plan)
    assert mt.checkpoint(root, key).with_suffix(".pending").exists()


def test_new06_exact_leftover_is_removed_without_new_generation_or_request(final_window, tmp_path):
    root, plan = final_window
    key = keys(plan)[2]
    before = ledger(root)
    shutil.copyfile(mt.checkpoint(root, key), mt.checkpoint(root, key).with_suffix(".pending"))
    run(root, plan, forbid, resume=True)
    assert ledger(root) == before
    assert not mt.checkpoint(root, key).with_suffix(".pending").exists()
    assert_accepted_everywhere(root, tmp_path, plan)


def test_new06_leftover_equal_to_an_older_generation_is_refused(tmp_path):
    plan = plan_for(2)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {0: ["drift"]}))
    key = keys(plan)[0]
    history, _ = ledger(root)
    generations = [json.loads(row[2]) for row in history if row[1] == key]
    assert len(generations) >= 2
    write_json(mt.checkpoint(root, key).with_suffix(".pending"), generations[0])
    assert_refused_everywhere(root, tmp_path, plan, match="manual review")


def test_new06_registered_intent_that_reopens_final_window_is_refused(final_window, tmp_path):
    """Defence in depth: even a ledger-registered intent cannot reopen a FINAL window."""
    root, plan = final_window
    key = keys(plan)[0]
    committed = mt.read_json(mt.checkpoint(root, key))
    entry = {**committed, "attempts": committed["attempts"] + [committed["attempts"][-1]]}
    pending = mt.checkpoint(root, key).with_suffix(".pending")
    write_json(pending, entry)
    ledger_write(root, "INSERT INTO pending VALUES (1, ?, ?)", (key, mt.plan_digest(entry)))
    with pytest.raises(ValueError, match="reopens a final window"):
        run(root, plan, forbid, resume=True)
    assert pending.exists()


def launcher(tmp_path, monkeypatch, provider_box):
    monkeypatch.setattr(w, "repository", lambda source: {"repository_sha": "c" * 40, "exporter_sha256": "d" * 64})
    monkeypatch.setattr(w, "xm_dependencies", lambda: None)
    monkeypatch.setattr(w, "terminal", lambda _: tmp_path / "terminal64.exe")
    monkeypatch.setattr(w, "storage", lambda *_: None)
    monkeypatch.setattr(mt, "stable_identity", lambda _: {})

    def worker(request, timeout):
        if request["action"] == "preflight":
            return {"status": "READY", "preflight": {"account_environment": "demo"}}
        return provider_box[0](request, timeout)

    monkeypatch.setattr(mt, "call_worker", worker)
    return NS(stage="Pilot", window="2020-01-15", ticks=False, symbol="GOLD", terminal=None, server="XMGlobal-Demo",
              run="iqa", resume=False, evidence=None, authorize_full=None, approve_history="ACQUIRE-BOUNDED-PILOT")


class Counting:
    def __init__(self):
        self.calls = 0

    def __call__(self, request, _timeout):
        self.calls += 1
        lower = datetime.fromisoformat(request["start"])
        upper = datetime.fromisoformat(request["end"])
        return mt.save_rows(rows_for(lower), "m1", lower, upper, Path(request["stage"]), request.get("mapping"))


@pytest.mark.parametrize("loss", ["plan-only", "ledger-only", "window-and-ledger", "window-only",
                                  "window-plan-and-ledger-renamed"])
def test_new06_launcher_never_reacquires_a_finished_window_after_record_loss(tmp_path, monkeypatch, loss):
    box = [Counting()]
    args = launcher(tmp_path, monkeypatch, box)
    w.xm(args, tmp_path)
    target = tmp_path / "iqa-20200115"
    store = mt.commitment_path(target)
    assert box[0].calls > 0 and store.is_file()
    if loss == "plan-only":
        (target / "plan.json").unlink()
    elif loss == "ledger-only":
        store.unlink()
    elif loss == "window-and-ledger":
        shutil.rmtree(target)
        store.unlink()
    elif loss == "window-only":
        shutil.rmtree(target)
    else:
        (target / "plan.json").rename(target / "plan.json.bak")
        store.rename(store.with_name(store.name + ".bak"))
    outside = tree(tmp_path)
    box[0] = Counting()
    args.resume = True
    for _ in range(2):
        with pytest.raises(ValueError):
            w.xm(args, tmp_path)
    assert box[0].calls == 0
    after = tree(tmp_path)
    # Only new launcher event records may appear; no window or ledger evidence is created or changed.
    assert {k: v for k, v in after.items() if "iqa-operation" not in k} == \
        {k: v for k, v in outside.items() if "iqa-operation" not in k}


def test_characterize_launcher_started_but_unfinished_window_with_both_stores_lost_is_requested(tmp_path, monkeypatch):
    """Documented residual: with no finish record the launcher cannot tell a first interruption apart."""
    box = [Counting()]
    args = launcher(tmp_path, monkeypatch, box)
    w.xm(args, tmp_path)
    target = tmp_path / "iqa-20200115"
    operation = tmp_path / "iqa-operation"
    for result in operation.glob("*.result.json"):
        result.unlink()
    shutil.rmtree(target)
    mt.commitment_path(target).unlink()
    box[0] = Counting()
    args.resume = True
    w.xm(args, tmp_path)
    assert box[0].calls > 0


# --------------------------------------------------------------------------- NEW-08

EMPTY_READ = {"read_status": "SDK_NO_HISTORY", "status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN"}


@pytest.fixture
def interrupted(tmp_path):
    """A genuine operation where window 0 is committed (non-final) and windows 1.. are untouched."""
    plan = plan_for(4)
    root = tmp_path / "w"
    root.mkdir()
    provider = Provider(plan, {0: ["drift"], 1: ["disconnect"]})
    # DISCONNECTED aborts the remaining windows after window 1 is published.
    run(root, plan, provider)
    k0, k1 = keys(plan)[:2]
    assert mt.read_json(mt.checkpoint(root, k0))["status"] == "HISTORY_UNSTABLE"
    assert mt.read_json(mt.checkpoint(root, k1))["status"] == "DISCONNECTED"
    assert not mt.checkpoint(root, keys(plan)[2]).exists()
    return root, plan


def stage_rows(root, key, lower, text="time,open\n1,2\n"):
    stage = mt.raw_path(root, key).with_suffix(".csv.part")
    stage.write_text(text)
    return {"sha256": mt.sha256(stage), "bytes": stage.stat().st_size, "file": f"{key}.{mt.sha256(stage)}.csv"}


@pytest.mark.parametrize("variant", [
    "single-legit-looking-empty", "two-empty-reads", "fabricated-stable-rows", "fabricated-observed-claim",
    "out-of-order-window-3", "calendar-closed-claim", "wrong-plan-fingerprint",
])
def test_new08_unregistered_pending_for_uncommitted_window_is_refused_and_preserved(interrupted, tmp_path, variant):
    root, plan = interrupted
    index = 3 if variant == "out-of-order-window-3" else 2
    key, entry = forge(root, plan, index, [EMPTY_READ])
    if variant == "two-empty-reads":
        entry["attempts"] = [EMPTY_READ, EMPTY_READ]
    elif variant in {"fabricated-stable-rows", "fabricated-observed-claim"}:
        lo = window(plan, index)[2]
        digest = stage_rows(root, key, lo)
        read = {"read_status": "HISTORY_UNKNOWN", "status": "HISTORY_UNKNOWN", "history_sync": "UNKNOWN",
                "returned_rows": 1, **{k: digest[k] for k in ("sha256", "bytes")}}
        status = "OBSERVED" if variant == "fabricated-observed-claim" else "STABLE_COVERAGE_UNKNOWN"
        entry.update(status=status, history_sync="VERIFIED_STABLE", returned_rows=1, row_count=1, **digest,
                     attempts=[read, {**read, "status": status, "history_sync": "VERIFIED_STABLE"}])
    elif variant == "calendar-closed-claim":
        entry.update(status="CALENDAR_CLOSED", attempts=[], calendar_evidence="d" * 64)
    elif variant == "wrong-plan-fingerprint":
        entry["plan_sha256"] = "0" * 64
    pending = mt.checkpoint(root, key).with_suffix(".pending")
    write_json(pending, entry)
    before = state(root)
    assert_refused_everywhere(root, tmp_path, plan)
    assert state(root) == before and pending.exists()
    assert ledger(root)[1] == []


def test_characterize_null_pending_for_uncommitted_window_is_deleted_without_review(interrupted, tmp_path):
    """IQA-R3-01 (INFO): ``null`` compares equal to "no committed receipt", so the leftover branch deletes it.

    No evidence is lost or fabricated and the window is requested normally afterwards; recorded only
    because every other unregistered pending is preserved for manual review.
    """
    root, plan = interrupted
    key = keys(plan)[2]
    pending = mt.checkpoint(root, key).with_suffix(".pending")
    pending.write_text("null\n")
    for name in ("inventory", "replay", "validate"):
        with pytest.raises(ValueError):
            surfaces(root, tmp_path, plan)[name]()
    provider = Provider(plan)
    run(root, plan, provider, resume=True)
    assert not pending.exists() and key in provider.calls
    assert ledger(root)[0][-1][1] == keys(plan)[-1]


@pytest.mark.parametrize("variant", ["extends-committed-by-one", "rewrites-earlier-attempt", "drops-attempt"])
def test_new08_unregistered_pending_for_committed_nonfinal_window_is_refused(interrupted, tmp_path, variant):
    root, plan = interrupted
    key = keys(plan)[0]
    committed = mt.read_json(mt.checkpoint(root, key))
    if variant == "extends-committed-by-one":
        entry = {**committed, "status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN",
                 "attempts": committed["attempts"] + [EMPTY_READ]}
        for field in ("file", "sha256", "bytes", "returned_rows"):
            entry.pop(field, None)
    elif variant == "rewrites-earlier-attempt":
        entry = json.loads(json.dumps(committed))
        entry["attempts"][0]["read_status"] = "SDK_NO_HISTORY"
    else:
        entry = {**committed, "attempts": committed["attempts"][:-1]}
    write_json(mt.checkpoint(root, key).with_suffix(".pending"), entry)
    assert_refused_everywhere(root, tmp_path, plan)


def register(root, key, entry, published=True):
    """A ledger-registered intent exactly as a crash after registration leaves it."""
    pending = mt.checkpoint(root, key).with_suffix(".pending")
    target = pending if published else pending.with_suffix(".pending.part")
    write_json(target, entry)
    ledger_write(root, "INSERT INTO pending VALUES (1, ?, ?)", (key, mt.plan_digest(entry)))
    return target


@pytest.mark.parametrize("variant,message", [
    ("out-of-order", "earlier checkpoint"),
    ("two-attempts-first-publication", "acquisition history"),
    ("first-attempt-claims-stable", "acquisition history"),
    ("window-identity-swapped", "window mismatch"),
    ("wrong-plan-fingerprint", "plan fingerprint"),
    ("status-differs-from-last-attempt", "last attempt"),
    ("observed-without-coverage", "coverage evidence"),
    ("closure-without-evidence", "closure evidence"),
    ("fabricated-stability-single-read", "stability"),
    ("digest-mismatch", "fingerprint mismatch"),
    ("prepared-digest-mismatch", "fingerprint mismatch"),
])
def test_new08_registered_intent_is_validated_before_commit(interrupted, tmp_path, variant, message):
    root, plan = interrupted
    index = 3 if variant == "out-of-order" else 2
    key, entry = forge(root, plan, index, [EMPTY_READ])
    published = True
    if variant == "two-attempts-first-publication":
        entry["attempts"] = [EMPTY_READ, EMPTY_READ]
    elif variant == "first-attempt-claims-stable":
        entry["attempts"] = [{**EMPTY_READ, "history_sync": "VERIFIED_STABLE"}]
        entry["history_sync"] = "VERIFIED_STABLE"
    elif variant == "window-identity-swapped":
        entry["start"], entry["end"] = window(plan, 3)[2].isoformat(), window(plan, 3)[3].isoformat()
    elif variant == "wrong-plan-fingerprint":
        entry["plan_sha256"] = "0" * 64
    elif variant == "status-differs-from-last-attempt":
        entry["status"] = "EMPTY_UNCLASSIFIED"
    elif variant == "observed-without-coverage":
        digest = stage_rows(root, key, window(plan, index)[2])
        read = {"read_status": "HISTORY_UNKNOWN", "status": "OBSERVED", "history_sync": "UNKNOWN",
                "returned_rows": 1, **{k: digest[k] for k in ("sha256", "bytes")}}
        entry.update(status="OBSERVED", history_sync="UNKNOWN", returned_rows=1, row_count=1, **digest,
                     attempts=[read])
    elif variant == "closure-without-evidence":
        entry.update(status="CALENDAR_CLOSED", attempts=[], calendar_evidence="d" * 64)
    elif variant == "fabricated-stability-single-read":
        digest = stage_rows(root, key, window(plan, index)[2])
        read = {"read_status": "HISTORY_UNKNOWN", "status": "STABLE_COVERAGE_UNKNOWN", "history_sync": "UNKNOWN",
                "returned_rows": 1, **{k: digest[k] for k in ("sha256", "bytes")}}
        entry.update(status="STABLE_COVERAGE_UNKNOWN", history_sync="UNKNOWN", returned_rows=1, **digest,
                     attempts=[read])
    elif variant in {"digest-mismatch", "prepared-digest-mismatch"}:
        published = variant == "digest-mismatch"
    target = register(root, key, entry, published)
    if variant in {"digest-mismatch", "prepared-digest-mismatch"}:
        write_json(target, {**entry, "missing_ratio": 0})
    before = state(root)
    with pytest.raises(ValueError, match=message):
        run(root, plan, forbid, resume=True)
    assert state(root) == before
    assert not mt.checkpoint(root, key).exists()
    for name, call in surfaces(root, tmp_path, plan).items():
        if name != "resume":
            with pytest.raises(ValueError):
                call()


def test_new08_registered_extension_of_committed_window_must_append_exactly_one(interrupted, tmp_path):
    root, plan = interrupted
    key = keys(plan)[1]  # DISCONNECTED, retryable
    committed = mt.read_json(mt.checkpoint(root, key))
    entry = {**committed, "attempts": committed["attempts"] + [EMPTY_READ, EMPTY_READ],
             "status": "SDK_NO_HISTORY", "history_sync": "UNKNOWN"}
    register(root, key, entry)
    with pytest.raises(ValueError, match="acquisition history"):
        run(root, plan, forbid, resume=True)


@pytest.mark.parametrize("variant", ["pending-for-other-window", "two-pendings", "intent-files-both-missing",
                                     "intent-row-deleted-after-registration", "stage-missing",
                                     "earlier-snapshot-missing"])
def test_new08_duplicate_stale_or_lost_recovery_evidence_fails_closed(tmp_path, monkeypatch, variant):
    plan = plan_for(3)
    root = tmp_path / "w"
    root.mkdir()
    # Crash immediately after the registration commit of window 1's second read.
    log = []
    count, restore = crash_injector(monkeypatch, at=10**9, log=log)
    run(root, plan, Provider(plan, {1: ["drift"]}))
    restore()
    shutil.rmtree(root)
    mt.commitment_path(root).unlink()
    root.mkdir()
    position = registration_points(log)[3]  # window 1, second read (needs an earlier snapshot)
    count, restore = crash_injector(monkeypatch, at=position + 1)
    with pytest.raises(Crash):
        run(root, plan, Provider(plan, {1: ["drift"]}))
    restore()
    _, intent = ledger(root)
    assert len(intent) == 1
    key = intent[0][1]
    assert key == keys(plan)[1]
    prepared = mt.checkpoint(root, key).with_suffix(".pending.part")
    assert prepared.exists()
    entry = mt.read_json(prepared)
    if variant == "pending-for-other-window":
        other = keys(plan)[0]
        shutil.copyfile(mt.checkpoint(root, other), mt.checkpoint(root, other).with_suffix(".pending"))
    elif variant == "two-pendings":
        os.replace(prepared, prepared.with_suffix(""))
        other = keys(plan)[0]
        shutil.copyfile(mt.checkpoint(root, other), mt.checkpoint(root, other).with_suffix(".pending"))
    elif variant == "intent-files-both-missing":
        prepared.unlink()
    elif variant == "intent-row-deleted-after-registration":
        ledger_write(root, "DELETE FROM pending")
        os.replace(prepared, prepared.with_suffix(""))
    elif variant == "stage-missing":
        mt.raw_path(root, key).with_suffix(".csv.part").unlink()
    elif variant == "earlier-snapshot-missing":
        earlier = entry["attempts"][0]
        (root / "raw" / f"{key}.{earlier['sha256']}.csv").unlink()
    before = state(root)
    for _ in range(2):
        with pytest.raises(ValueError):
            run(root, plan, forbid, resume=True)
        assert state(root) == before
    for name, call in surfaces(root, tmp_path, plan).items():
        if name != "resume":
            with pytest.raises(ValueError):
                call()


def registration_points(log):
    """Indices (1-based count) of every commitment transaction that registered an intent.

    publish_attempt does: atomic_json(prepared) -> fsync/replace, sync dirs, then the
    registration transaction (sqlite-enter ... sqlite-exit), then os.replace(prepared, pending).
    """
    points = []
    for n, label in enumerate(log, 1):
        if label == "sqlite-exit" and n < len(log) and log[n] == "replace":
            points.append(n)
    return points


def test_new08_r2_style_pending_with_retained_intent_is_recovered(tmp_path):
    """R2 published ``.pending`` before registering; a crash after registration left both."""
    plan = plan_for(3)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {1: ["disconnect"]}))
    key = keys(plan)[2]
    assert not mt.checkpoint(root, key).exists()
    _, entry = forge(root, plan, 2, [EMPTY_READ])
    register(root, key, entry, published=True)
    run(root, plan, Provider(plan), resume=True)
    assert mt.read_json(mt.checkpoint(root, key))["attempts"][0] == EMPTY_READ
    assert_accepted_everywhere(root, tmp_path, plan)


def test_new08_r2_style_pending_without_registration_requires_manual_review(tmp_path):
    plan = plan_for(3)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {1: ["disconnect"]}))
    key, entry = forge(root, plan, 2, [EMPTY_READ])
    write_json(mt.checkpoint(root, key).with_suffix(".pending"), entry)
    messages = assert_refused_everywhere(root, tmp_path, plan)
    assert "manual review" in messages["resume"].lower()


def test_new08_unregistered_staging_receipt_is_ignored_by_consumers_and_archived_by_recovery(interrupted, tmp_path):
    """Staging before registration is not evidence: consumers ignore it, recovery archives it and re-reads."""
    root, plan = interrupted
    key, entry = forge(root, plan, 2, [EMPTY_READ, EMPTY_READ])
    prepared = mt.checkpoint(root, key).with_suffix(".pending.part")
    write_json(prepared, entry)
    inv.inventory(root, "mt5")
    list(mt5_sources(root, "m1", collections.defaultdict(int)))
    provider = Provider(plan)
    run(root, plan, provider, resume=True)
    assert key in provider.calls
    assert not prepared.exists()
    assert list((root / "checkpoints" / "interrupted").glob(f"{key}.pending.part.*.incomplete"))
    assert mt.read_json(mt.checkpoint(root, key))["attempts"][0]["history_sync"] == "UNKNOWN"


def test_new08_empty_read_cap_counts_only_registered_reads(interrupted, tmp_path):
    root, plan = interrupted
    provider = Provider(plan, {2: ["empty"]})
    run(root, plan, provider, resume=True)
    key = keys(plan)[2]
    assert provider.calls.count(key) == mt.MAX_EMPTY_READS
    history, _ = ledger(root)
    assert sum(1 for row in history if row[1] == key) == mt.MAX_EMPTY_READS


# --------------------------------------------------------------------------- fault injection

def reference_log(tmp_path, monkeypatch, plan, script):
    root = tmp_path / "reference"
    root.mkdir()
    log = []
    _, restore = crash_injector(monkeypatch, at=10**9, log=log)
    run(root, plan, Provider(plan, script))
    restore()
    final = {k: mt.read_json(mt.checkpoint(root, k))["status"] for k in keys(plan)}
    return log, final


SCENARIOS = {
    "observed-and-closure": (lambda: plan_for(3, coverage=(0, 1), closures=(2,)), {}),
    "unstable-empty": (lambda: plan_for(3), {0: ["drift"], 1: ["empty"]}),
}


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_fault_injection_every_boundary_recovers_or_resumes_consistently(tmp_path, monkeypatch, scenario):
    """Crash at every persistence boundary, then resume twice with a healthy provider.

    Invariants after recovery: no manual-review refusal for a genuine crash, the ledger is a
    valid plan-ordered chain whose latest generation equals each receipt, every consumer
    accepts, FINAL windows are never re-requested once committed, and the end state equals
    the uninterrupted reference.
    """
    make_plan, script = SCENARIOS[scenario]
    plan = make_plan()
    log, expected = reference_log(tmp_path, monkeypatch, plan, script)
    assert len(log) > 30
    for at in range(1, len(log) + 1):
        root = tmp_path / f"cut{at}"
        root.mkdir()
        _, restore = crash_injector(monkeypatch, at=at)
        with pytest.raises(Crash):
            run(root, plan, Provider(plan, script))
        restore()
        committed_final = set()
        if mt.commitment_path(root).exists():
            history, _ = ledger(root)
            latest = {row[1]: json.loads(row[2]) for row in history}
            committed_final = {k for k, v in latest.items() if v["status"] in mt.FINAL}
        provider = Provider(plan, script)
        run(root, plan, provider, resume=True)
        assert not committed_final & set(provider.calls), f"cut {at}: FINAL window re-requested"
        history, pending = ledger(root)
        assert pending == []
        latest = {row[1]: json.loads(row[2]) for row in history}
        for key in keys(plan):
            assert mt.read_json(mt.checkpoint(root, key)) == latest[key], f"cut {at}: receipt differs from ledger"
        assert {k: latest[k]["status"] for k in keys(plan)} == expected, f"cut {at}"
        assert_accepted_everywhere(root, tmp_path, plan)
        run(root, plan, Provider(plan, script), resume=True)
        shutil.rmtree(root)
        mt.commitment_path(root).unlink()


def crash_provider(*_args):
    raise Crash("provider")


def test_fault_injection_crash_during_recovery_itself(tmp_path, monkeypatch):
    """A second crash at any boundary while recovering a registered intent must again be recoverable."""
    plan = plan_for(3, coverage=(0, 1, 2))
    log, expected = reference_log(tmp_path, monkeypatch, plan, {})
    points = registration_points(log)
    assert len(points) == 6  # two publications for each of three windows

    def first_crash(root, point):
        root.mkdir()
        _, restore = crash_injector(monkeypatch, at=point + 1)
        with pytest.raises(Crash):
            run(root, plan, Provider(plan))
        restore()
        assert ledger(root)[1], "the first crash must leave a registered intent"

    checked = 0
    for point in points:
        probe = tmp_path / f"probe{point}"
        first_crash(probe, point)
        recovery_log = []
        _, restore = crash_injector(monkeypatch, at=10**9, log=recovery_log)
        try:  # Recovery, then stop at the first provider request (if any window is still open).
            run(probe, plan, crash_provider, resume=True)
        except Crash:
            pass
        restore()
        for second in range(1, len(recovery_log) + 1):
            root = tmp_path / f"r{point}-{second}"
            first_crash(root, point)
            _, restore = crash_injector(monkeypatch, at=second)
            try:
                run(root, plan, crash_provider, resume=True)
            except Crash:
                pass
            restore()
            run(root, plan, Provider(plan), resume=True)
            statuses = {k: mt.read_json(mt.checkpoint(root, k))["status"] for k in keys(plan)}
            assert statuses == expected, f"registration {point}, recovery crash {second}"
            assert ledger(root)[1] == []
            assert_accepted_everywhere(root, tmp_path, plan)
            checked += 1
    assert checked > 20


# --------------------------------------------------------------------------- R2 evidence under R3

def r2_module():
    path = os.environ.get("IQA_R2_EXPORTER")
    if not path:
        pytest.skip("Set IQA_R2_EXPORTER to the pinned R2 scripts/mt5_history_export.py")
    spec = importlib.util.spec_from_file_location("iqa_r2_mt5_history_export", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert not hasattr(module, "publish_attempt"), "IQA_R2_EXPORTER must point at the R2 exporter"
    return module


def r2_run(module, root, plan, provider, resume=False):
    return module.acquire(root, plan, {}, 60, 2, resume, {"account_environment": "demo"}, runner=provider)


def test_r2_completed_acquisition_remains_accepted_by_r3(tmp_path):
    r2 = r2_module()
    plan = plan_for(3, coverage=(0, 1), closures=(2,))
    root = tmp_path / "w"
    root.mkdir()
    r2_run(r2, root, plan, Provider(plan))
    run(root, plan, forbid, resume=True)
    assert_accepted_everywhere(root, tmp_path, plan)


def test_r2_genuine_crash_states_under_r3(tmp_path, monkeypatch):
    """Drive the real R2 exporter to every crash boundary and classify what R3 does with the result.

    R2 published ``.pending`` before registering it. Expected R3 behaviour (remediation report):
    * pending with matching retained intent -> recovered;
    * published pending without registration -> refused, files preserved (manual review);
    * any other R2 crash state -> recovered or retried without manual review.
    """
    r2 = r2_module()
    plan = plan_for(3, coverage=(0, 1, 2))
    log = []
    reference = tmp_path / "ref"
    reference.mkdir()
    _, restore = crash_injector(monkeypatch, at=10**9, log=log, module=r2)
    r2_run(r2, reference, plan, Provider(plan))
    restore()
    outcomes = collections.Counter()
    for at in range(1, len(log) + 1):
        root = tmp_path / f"cut{at}"
        root.mkdir()
        _, restore = crash_injector(monkeypatch, at=at, module=r2)
        with pytest.raises(Crash):
            r2_run(r2, root, plan, Provider(plan))
        restore()
        pendings = list((root / "checkpoints").glob("*.pending")) if (root / "checkpoints").exists() else []
        registered = bool(mt.commitment_path(root).exists() and ledger(root)[1])
        committed = {}
        if mt.commitment_path(root).exists():
            committed = {row[1]: json.loads(row[2]) for row in ledger(root)[0]}
        leftover = bool(pendings) and not registered and mt.read_json(pendings[0]) == committed.get(pendings[0].stem)
        if pendings and not registered and not leftover:
            before = state(root)
            with pytest.raises(ValueError, match="manual review"):
                run(root, plan, forbid, resume=True)
            assert state(root) == before
            outcomes["unregistered-pending-manual-review"] += 1
            continue
        run(root, plan, Provider(plan), resume=True)
        assert_accepted_everywhere(root, tmp_path, plan)
        assert {k: mt.read_json(mt.checkpoint(root, k))["status"] for k in keys(plan)} == {k: "OBSERVED" for k in keys(plan)}
        outcomes["registered-recovered" if registered else ("leftover-removed" if leftover else "retried")] += 1
    assert outcomes["registered-recovered"] and outcomes["unregistered-pending-manual-review"]
    print(dict(outcomes))


# --------------------------------------------------------------------------- NEW-07

def make_link(path, target, kind, monkeypatch):
    """Redirect ``path`` to ``target``.

    Native Windows: ``junction`` uses ``mklink /J``; ``symlink`` uses a directory symlink.
    POSIX: a directory symlink. For ``junction`` the CPython-on-Windows junction semantics are
    emulated: ``is_symlink()`` is False and ``is_junction()`` is True, while resolution follows
    the link. ``opaque`` also hides ``is_junction()`` (a reparse point that is neither), so only
    path resolution can notice it.
    """
    if NATIVE_WINDOWS:
        if kind == "symlink":
            os.symlink(target, path, target_is_directory=True)
        else:
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(path), str(target)], check=True,
                           stdout=subprocess.DEVNULL)
            assert path.is_junction() and not path.is_symlink()
        return
    path.symlink_to(target, target_is_directory=True)
    if kind in {"junction", "opaque"}:
        real_is_symlink, real_is_junction = Path.is_symlink, Path.is_junction
        monkeypatch.setattr(Path, "is_symlink", lambda p: False if p == path else real_is_symlink(p))
        monkeypatch.setattr(Path, "is_junction",
                            lambda p: (kind == "junction") if p == path else real_is_junction(p))


def remove_link(path):
    if NATIVE_WINDOWS:
        os.rmdir(path)  # removes a junction or directory symlink, never its target
    else:
        path.unlink()


LINK_KINDS = ["symlink", "junction"] + ([] if NATIVE_WINDOWS else ["opaque"])


@pytest.mark.parametrize("kind", LINK_KINDS)
@pytest.mark.parametrize("location", ["root/interrupted", "raw/interrupted", "checkpoints/interrupted",
                                      "raw", "checkpoints"])
def test_new07_interruption_paths_cannot_be_redirected(tmp_path, monkeypatch, kind, location):
    plan = plan_for(2)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {0: ["disconnect"]}))
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "victim.txt").write_bytes(b"outside evidence")
    relative = location.removeprefix("root/")
    link = root / relative
    staging_dir = link.parent if link.name == "interrupted" else link
    if link.exists() and link.name != "interrupted":
        moved = tmp_path / "moved"
        shutil.move(str(link), moved)
        for item in moved.iterdir():
            shutil.move(str(item), outside / item.name)
    staged = staging_dir / "iqa.part" if link.name == "interrupted" else None
    make_link(link, outside, kind, monkeypatch)
    try:
        if staged is not None:
            staged.write_bytes(b"uncommitted staging")
        else:
            (outside / "iqa.part").write_bytes(b"uncommitted staging")
        before_outside = tree(outside)
        before_root = tree(root) if staged is not None else None
        with pytest.raises(ValueError, match="Linked"):
            run(root, plan, forbid, resume=True)
        assert tree(outside) == before_outside
        if staged is not None:
            assert staged.read_bytes() == b"uncommitted staging"
            assert tree(root) == before_root
    finally:
        remove_link(link)


@pytest.mark.parametrize("kind", LINK_KINDS)
def test_new07_redirected_parent_directory_is_refused(tmp_path, monkeypatch, kind):
    """The whole window folder reached through a redirected parent directory."""
    real_parent = tmp_path / "real"
    real_parent.mkdir()
    via = tmp_path / "via"
    make_link(via, real_parent, kind, monkeypatch)
    try:
        root = via / "w"
        root.mkdir()
        plan = plan_for(2)
        with pytest.raises(ValueError):
            run(root, plan, Provider(plan))
        assert not (real_parent / "w" / "plan.json").exists()
        assert not mt.commitment_path(root).exists()
    finally:
        remove_link(via)


@pytest.mark.parametrize("kind", LINK_KINDS)
def test_new07_nested_redirect_below_a_real_staging_directory_is_refused(tmp_path, monkeypatch, kind):
    """``raw/interrupted`` is real, but its contents path is redirected one level deeper."""
    plan = plan_for(2)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {0: ["disconnect"]}))
    outside = tmp_path / "outside"
    outside.mkdir()
    holder = tmp_path / "holder"
    holder.mkdir()
    staged = root / "raw" / "iqa.part"
    staged.write_bytes(b"uncommitted staging")
    # raw/interrupted -> holder, holder is real; then the archive file name itself cannot be predicted,
    # so redirect the whole raw/interrupted through two hops: raw/interrupted -> holder/hop -> outside.
    hop = holder / "hop"
    make_link(hop, outside, "symlink", monkeypatch)
    make_link(root / "raw" / "interrupted", hop, kind, monkeypatch)
    try:
        with pytest.raises(ValueError, match="Linked"):
            run(root, plan, forbid, resume=True)
        assert list(outside.iterdir()) == []
        assert staged.read_bytes() == b"uncommitted staging"
    finally:
        remove_link(root / "raw" / "interrupted")
        remove_link(hop)


def test_new07_linked_partial_file_is_refused_and_target_untouched(tmp_path):
    plan = plan_for(2)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {0: ["disconnect"]}))
    victim = tmp_path / "victim.csv"
    victim.write_bytes(b"outside")
    link = root / "raw" / "iqa.csv.part"
    try:
        link.symlink_to(victim)
    except OSError:
        pytest.skip("File symlinks need SeCreateSymbolicLinkPrivilege on this host")
    with pytest.raises(ValueError, match="Linked"):
        run(root, plan, forbid, resume=True)
    assert victim.read_bytes() == b"outside" and link.is_symlink()


@pytest.mark.parametrize("collision", ["archive-is-file", "archive-has-prior-content"])
def test_new07_existing_archive_destination(tmp_path, collision):
    plan = plan_for(2)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {0: ["disconnect"]}))
    staged = root / "raw" / "iqa.part"
    staged.write_bytes(b"uncommitted staging")
    archive = root / "raw" / "interrupted"
    if collision == "archive-is-file":
        archive.write_bytes(b"not a directory")
        with pytest.raises(OSError):
            run(root, plan, forbid, resume=True)
        assert staged.read_bytes() == b"uncommitted staging" and archive.read_bytes() == b"not a directory"
    else:
        archive.mkdir()
        (archive / "earlier.incomplete").write_bytes(b"earlier")
        run(root, plan, Provider(plan), resume=True)
        assert (archive / "earlier.incomplete").read_bytes() == b"earlier"
        moved = list(archive.glob("iqa.part.*.incomplete"))
        assert len(moved) == 1 and moved[0].read_bytes() == b"uncommitted staging"


def test_characterize_archive_swap_after_check_is_a_documented_race(tmp_path, monkeypatch):
    """LIM-3 (accepted): no handle-relative moves, so a concurrent swap after the check is not prevented."""
    plan = plan_for(2)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {0: ["disconnect"]}))
    outside = tmp_path / "outside"
    outside.mkdir()
    staged = root / "raw" / "iqa.part"
    staged.write_bytes(b"uncommitted staging")
    archive = root / "raw" / "interrupted"
    real_mkdir = Path.mkdir

    def swapping_mkdir(self, *args, **kwargs):
        if self == archive and not self.exists():
            self.symlink_to(outside, target_is_directory=True)  # the concurrent attacker wins the race
            return None
        return real_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", swapping_mkdir)
    try:
        run(root, plan, Provider(plan), resume=True)
    except ValueError:
        pass
    escaped = [p.name for p in outside.iterdir()]
    assert any(name.startswith("iqa.part.") for name in escaped), escaped


# --------------------------------------------------------------------------- survivor follow-up (mutation round 1)

def append_generation(root, key, entry):
    """Append a ledger generation exactly as R2/R3 compute it (models an R2-era contaminated ledger)."""
    db = sqlite3.connect(mt.commitment_path(root))
    try:
        with db:
            latest = db.execute("SELECT generation, head FROM history ORDER BY generation DESC LIMIT 1").fetchone()
            generation, previous = latest or (0, db.execute("SELECT scope FROM operation").fetchone()[0])
            payload = json.dumps(entry, sort_keys=True, allow_nan=False)
            db.execute("INSERT INTO history VALUES (?, ?, ?, ?)",
                       (generation + 1, key, payload, mt.plan_digest([generation + 1, key, payload, previous])))
    finally:
        db.close()


def publish_artifacts(root, key, entry):
    write_json(mt.checkpoint(root, key), entry)
    write_json(mt.checkpoint(root, key).with_suffix(".chain"), {"sha256": mt.plan_digest(entry)})


@pytest.mark.parametrize("variant", ["two-empty-reads-first-publication", "first-read-claims-stable",
                                     "out-of-order-first-publication"])
def test_ledger_already_contaminated_by_r2_new08_is_refused_everywhere(interrupted, tmp_path, variant):
    """R2 committed NEW-08 forgeries into the retained ledger. R3 must not trust such history.

    The ledger and artifacts agree here (R2's recovery wrote both), so only R3's lineage checks
    over the ledger's own history can notice.
    """
    root, plan = interrupted
    index = 3 if variant == "out-of-order-first-publication" else 2
    key, entry = forge(root, plan, index, [EMPTY_READ, EMPTY_READ] if variant.startswith("two") else [EMPTY_READ])
    if variant == "first-read-claims-stable":
        entry["attempts"] = [{**EMPTY_READ, "history_sync": "VERIFIED_STABLE"}]
        entry["history_sync"] = "VERIFIED_STABLE"
    append_generation(root, key, entry)
    publish_artifacts(root, key, entry)
    assert_refused_everywhere(root, tmp_path, plan)


@pytest.mark.parametrize("field", ["window", "plan"])
def test_ledger_older_generation_with_wrong_identity_is_refused(tmp_path, field):
    """Single-store rewrite of an *older* generation (heads recomputed); the latest still matches artifacts."""
    plan = plan_for(2)
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {0: ["drift"]}))
    history, _ = ledger(root)
    rows = []
    previous = None
    db = sqlite3.connect(mt.commitment_path(root))
    try:
        previous = db.execute("SELECT scope FROM operation").fetchone()[0]
        for generation, key, payload, _head in history:
            entry = json.loads(payload)
            if generation == 1:
                if field == "window":
                    entry["end"] = window(plan, 1)[3].isoformat()
                else:
                    entry["plan_sha256"] = "0" * 64
                payload = json.dumps(entry, sort_keys=True, allow_nan=False)
            head = mt.plan_digest([generation, key, payload, previous])
            rows.append((generation, key, payload, head))
            previous = head
        with db:
            db.execute("DELETE FROM history")
            db.executemany("INSERT INTO history VALUES (?, ?, ?, ?)", rows)
    finally:
        db.close()
    assert_refused_everywhere(root, tmp_path, plan)


def test_closure_intent_carrying_attempts_is_refused(tmp_path):
    plan = plan_for(3, closures=(2,))
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan, {1: ["disconnect"]}))
    key, entry = forge(root, plan, 2, [EMPTY_READ], status="CALENDAR_CLOSED", calendar_evidence="d" * 64)
    register(root, key, entry)
    with pytest.raises(ValueError, match="Closure"):
        run(root, plan, forbid, resume=True)
    assert not mt.checkpoint(root, key).exists()


def test_tampered_uncommitted_receipt_under_registered_intent_is_refused(tmp_path, monkeypatch):
    """Crash after the receipt was written but before the ledger commit, then tamper with that receipt."""
    plan = plan_for(2)
    log = []
    reference = tmp_path / "ref"
    reference.mkdir()
    _, restore = crash_injector(monkeypatch, at=10**9, log=log)
    run(reference, plan, Provider(plan))
    restore()
    root = tmp_path / "w"
    root.mkdir()
    # The first publication's receipt write is the os.replace that follows the stage link/unlink
    # and precedes the anchor; crash on the anchor replace (second replace after registration).
    first = registration_points(log)[0]
    replaces = [n for n, label in enumerate(log, 1) if label == "replace" and n > first + 1]
    _, restore = crash_injector(monkeypatch, at=replaces[1])
    with pytest.raises(Crash):
        run(root, plan, Provider(plan))
    restore()
    key = keys(plan)[0]
    marker = mt.checkpoint(root, key)
    assert marker.exists() and ledger(root)[1] and not ledger(root)[0]
    tampered = {**mt.read_json(marker), "missing_ratio": 0.5}
    write_json(marker, tampered)
    before = state(root)
    with pytest.raises(ValueError):
        run(root, plan, Provider(plan), resume=True)
    assert state(root) == before


@pytest.mark.parametrize("kind", LINK_KINDS)
@pytest.mark.parametrize("directory", ["raw", "checkpoints"])
def test_consumers_refuse_valid_evidence_reached_through_a_redirected_directory(tmp_path, monkeypatch, kind, directory):
    """Inventory, replay and dataset validation must not read evidence through a junction either."""
    plan = plan_for(2, coverage=(0, 1))
    root = tmp_path / "w"
    root.mkdir()
    run(root, plan, Provider(plan))
    outside = tmp_path / "outside"
    shutil.move(str(root / directory), outside)
    make_link(root / directory, outside, kind, monkeypatch)
    try:
        for name, call in surfaces(root, tmp_path, plan).items():
            with pytest.raises(ValueError):
                call()
    finally:
        remove_link(root / directory)
