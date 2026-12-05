"""Independent R1 remediation re-audit probes (synthetic fixtures, mocked providers only).

Every test asserts the secure behaviour. Tests marked ``xfail(strict=True)`` record a
gap observed on the candidate: they turn into a hard failure once the gap is closed so
the register can be updated. No broker, network, credential or historical data is used.
"""
import hashlib
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts.windows import winprep as w
from scripts.windows import inventory as inv

PROBE = "ACQUIRE-HISTORICAL-PROBE"
PILOT = "ACQUIRE-BOUNDED-PILOT"
FULL = "ACQUIRE-2020-01-TO-2026-11"
DTYPE = [(name, "i8") for name in ("time", "open", "high", "low", "close", "tick_volume", "spread",
                                   "real_volume")]


@pytest.fixture(autouse=True)
def pinned_source(monkeypatch):
    monkeypatch.setattr(w, "repository", lambda source: {"repository_sha": "c" * 40, "exporter_sha256": "d" * 64})


def forbid(*_args, **_kwargs):
    pytest.fail("Provider history surface was reached")


def no_sdk(monkeypatch):
    monkeypatch.setattr(mt.sys, "platform", "win32")
    monkeypatch.setattr(mt.importlib, "import_module", forbid)


# --------------------------------------------------------------------------- IQA-01

@pytest.mark.parametrize("stage,approval,start,end", [
    (None, None, "2020-01-15T14:00:00Z", "2020-01-15T14:05:00Z"),            # missing stage
    ("Probe", "", "2020-01-15T14:00:00Z", "2020-01-15T14:05:00Z"),           # empty approval
    ("Probe", PROBE + " ", "2020-01-15T14:00:00Z", "2020-01-15T14:05:00Z"),  # malformed approval
    ("Probe", PROBE.lower(), "2020-01-15T14:00:00Z", "2020-01-15T14:05:00Z"),
    ("probe", PROBE, "2020-01-15T14:00:00Z", "2020-01-15T14:05:00Z"),        # stage case variant
    ("Probe", PILOT, "2020-01-15T14:00:00Z", "2020-01-15T14:05:00Z"),        # wrong-stage token
    ("Probe", PROBE, "2020-01-15T14:00:00Z", "2020-01-15T15:00:00Z"),        # Probe widened to 60 min
    ("Pilot", PILOT, "2020-01-15T14:00:00Z", "2020-01-15T15:01:00Z"),        # Pilot widened
    ("Pilot", PILOT, "2020-01-16T14:00:00Z", "2020-01-16T15:00:00Z"),        # undocumented day
    ("Pilot", PILOT, "2020-01-15T13:00:00Z", "2020-01-15T14:00:00Z"),        # shifted hour
    ("Pilot", PILOT, "2020-01-01T00:00:00Z", "2026-12-01T00:00:00Z"),        # Pilot -> Full range
    ("Full", PILOT, "2020-01-01T00:00:00Z", "2026-12-01T00:00:00Z"),         # Pilot token for Full
    ("Full", PROBE, "2020-01-01T00:00:00Z", "2026-12-01T00:00:00Z"),
    ("Full", FULL, "2020-01-01T00:00:00Z", "2026-11-30T23:59:00Z"),          # Full, partial range
    ("Full", FULL, "2020-02-01T00:00:00Z", "2020-03-01T00:00:00Z"),          # MT5 has no monthly Full
])
def test_authorize_history_matrix_refuses(stage, approval, start, end):
    with pytest.raises(ValueError):
        mt.authorize_history(stage, approval, mt.timestamp(start), mt.timestamp(end))


def test_authorize_history_rejects_non_utc_and_naive():
    naive = datetime(2020, 1, 15, 14)
    with pytest.raises((ValueError, TypeError)):
        mt.authorize_history("Probe", PROBE, naive, naive + timedelta(minutes=5))


@pytest.mark.parametrize("argv", [
    # The probe sub-command used to be an alternative path to history.
    ["probe", "--stage", "Pilot", "--approval", PILOT, "--start", "2020-01-15T14:00:00Z", "--end", "2020-01-15T15:00:00Z"],
    ["probe", "--stage", "Probe", "--approval", PROBE, "--start", "2020-01-15T14:00:00Z", "--end", "2020-01-15T15:00:00Z"],
    ["acquire", "--stage", "Pilot", "--approval", PILOT, "--start", "2020-01-15T14:00:00Z", "--end", "2020-01-15T16:00:00Z"],
    ["acquire", "--stage", "Full", "--approval", PILOT, "--start", "2020-01-01T00:00:00Z", "--end", "2026-12-01T00:00:00Z"],
    ["acquire", "--stage", "Full", "--approval", FULL + "\n", "--start", "2020-01-01T00:00:00Z", "--end", "2026-12-01T00:00:00Z"],
    ["acquire", "--approval", FULL, "--start", "2020-01-01T00:00:00Z", "--end", "2026-12-01T00:00:00Z"],
    ["acquire", "--stage", "Full", "--start", "2020-01-01T00:00:00Z", "--end", "2026-12-01T00:00:00Z"],
])
def test_direct_cli_entry_points_zero_provider_requests(tmp_path, monkeypatch, argv):
    calls = []
    monkeypatch.setattr(mt, "call_worker", lambda *a: calls.append(a) or pytest.fail("worker reached"))
    monkeypatch.setattr(mt, "acquire", forbid)
    terminal = tmp_path / "terminal64.exe"
    terminal.touch()
    with pytest.raises(SystemExit) as error:
        mt.main([argv[0], "--terminal", str(terminal), "--server", "XM-Demo", "--symbol", "GOLD",
                 "--output", str(tmp_path / "out"), *argv[1:]])
    assert error.value.code == 2 and calls == [] and not (tmp_path / "out").exists()


def capture_request(tmp_path, stage="Probe", approval=PROBE, day="2020-01-15"):
    lower, upper = w.bounds(day, probe=stage == "Probe")
    identity = {"symbol": "GOLD", "server": "XM-Demo"}
    key = f"{lower:%Y%m%dT%H%MZ}_{lower + timedelta(minutes=5):%Y%m%dT%H%MZ}_m1"
    plan = {"stage": stage, "start": lower.isoformat(), "end": upper.isoformat(), "identity": identity,
            "terminal": "terminal64.exe", "destination": str(tmp_path), "chunk_minutes": 5, "kinds": ["m1"]}
    return {"action": "capture", "approval": approval, "approved_plan": plan, "server": "XM-Demo",
            "symbol": "GOLD", "terminal": "terminal64.exe", "identity": identity,
            "stage": str(tmp_path / "raw" / (key + ".csv.part")), "kind": "m1",
            "start": lower.isoformat(), "end": (lower + timedelta(minutes=5)).isoformat()}


@pytest.mark.parametrize("mutation", [
    "no-approval", "pilot-token-on-full-plan", "plan-widened-to-full", "plan-not-dict", "stage-traversal",
    "unknown-action", "misaligned-chunk", "chunk-beyond-plan", "mapping-injected", "kind-not-in-plan",
    "identity-swap", "approval-none",
])
def test_worker_refuses_out_of_scope_requests_before_sdk(tmp_path, monkeypatch, mutation):
    request = capture_request(tmp_path)
    mt.capture_authorized(request)  # control: the unmodified request is in scope
    plan = request["approved_plan"]
    if mutation == "no-approval":
        del request["approval"]
    elif mutation == "approval-none":
        request["approval"] = None
    elif mutation == "pilot-token-on-full-plan":
        plan.update(stage="Full", start=mt.TARGET_START.isoformat(), end=mt.TARGET_END.isoformat())
        request["approval"] = PILOT
    elif mutation == "plan-widened-to-full":
        plan.update(start=mt.TARGET_START.isoformat(), end=mt.TARGET_END.isoformat())
    elif mutation == "plan-not-dict":
        request["approved_plan"] = "Probe"
    elif mutation == "stage-traversal":
        request["stage"] = str(tmp_path / "raw" / ".." / "raw" / Path(request["stage"]).name)
    elif mutation == "unknown-action":
        request["action"] = "copy_rates_range"
    elif mutation == "misaligned-chunk":
        start = datetime.fromisoformat(request["start"]) + timedelta(minutes=1)
        request.update(start=start.isoformat(), end=(start + timedelta(minutes=5)).isoformat())
    elif mutation == "chunk-beyond-plan":
        request["end"] = (datetime.fromisoformat(request["start"]) + timedelta(minutes=6)).isoformat()
    elif mutation == "mapping-injected":
        request["mapping"] = {"request_offset_minutes": -120, "evidence": "forged"}
    elif mutation == "kind-not-in-plan":
        request["kind"] = "tick"
        request["stage"] = request["stage"].replace("_m1", "_tick")
    elif mutation == "identity-swap":
        request["identity"] = {"symbol": "GOLDmicro", "server": "XM-Demo"}
    no_sdk(monkeypatch)
    assert mt.worker(request)["status"] == "AUTHORIZATION_REQUIRED"


def test_acquire_refuses_plan_stage_without_matching_common_approval(tmp_path):
    lower, upper = w.bounds("2020-01-15", probe=True)
    plan = {"schema": mt.SCHEMA, "action": "acquire", "stage": "Probe", "start": lower.isoformat(),
            "end": upper.isoformat(), "chunk_minutes": 5, "kinds": ["m1"], "identity": {}, "evidence": {},
            "destination": str(tmp_path), "terminal": "t"}
    for common in ({"terminal": "t"}, {"terminal": "t", "approval": PILOT}, {"terminal": "other", "approval": PROBE}):
        with pytest.raises(ValueError):
            mt.acquire(tmp_path, plan, common, 60, 2, False, {}, runner=forbid)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("approval", [None, PROBE, FULL, "yes"])
def test_legacy_probe_script_refuses_without_pilot_ack(monkeypatch, tmp_path, approval):
    from scripts import probe_mt5_history as legacy
    argv = ["probe", "--terminal", str(tmp_path / "t.exe"), "--server", "XM-Demo", "--symbol", "GOLD",
            "--output", str(tmp_path / "o")]
    if approval is not None:
        argv += ["--approval", approval]
    monkeypatch.setattr(sys, "argv", argv)
    monkeypatch.setitem(sys.modules, "MetaTrader5", None)  # any import attempt fails loudly
    with pytest.raises(SystemExit) as error:
        legacy.main()
    assert error.value.code == 2 and not (tmp_path / "o").exists()


def test_legacy_probe_custom_range_limited_to_documented_hour(monkeypatch, tmp_path):
    from scripts import probe_mt5_history as legacy
    monkeypatch.setattr(sys, "argv", ["probe", "--approval", PILOT, "--terminal", "t.exe", "--server", "X",
                                      "--symbol", "GOLD", "--output", str(tmp_path / "o"),
                                      "--start", "2020-01-15T14:00:00Z", "--end", "2020-01-16T14:00:00Z"])
    with pytest.raises(SystemExit) as error:
        legacy.main()
    assert error.value.code == 2


@pytest.mark.parametrize("stage,authorize_full,approve_history", [
    ("Full", FULL, PILOT),        # both tokens: Full must not be combined with a history token
    ("Full", PILOT, None),
    ("Pilot", FULL, None),        # Full token never authorises Pilot via the history field
    ("Probe", None, PILOT),
    ("Pilot", None, PILOT.lower()),
])
def test_launcher_history_approval_matrix(stage, authorize_full, approve_history):
    with pytest.raises(ValueError):
        w.history_approval(NS(stage=stage, authorize_full=authorize_full, approve_history=approve_history))


# --------------------------------------------------------------------------- IQA-02

def prepare(tmp_path, monkeypatch, run="trial", window="2020-01-15", stage="Pilot", token=PILOT, resume=False):
    monkeypatch.setattr(w, "jforex_prerequisites", lambda args: {})
    args = NS(stage=stage, authorize_full=FULL if stage == "Full" else None, window=window, run=run,
              resume=resume, client_build="4.1.0", approve_history=None if stage == "Full" else token)
    return args, w.jforex(args, tmp_path)


def desktop_export(tmp_path, window, approval_bytes=None):
    """Synthetic files that the Java exporter would have produced for one authorised window."""
    target = tmp_path / window["folder"]
    target.mkdir()
    session = (f"schema=2\nsource=Dukascopy/JForex\ninstrument=XAU/USD\nenvironment=DEMO\n"
               f"client_build={window['client_build']}\napi_version=2.13.99\n"
               f"session_id={window['session_id']}\n")
    (target / "session.txt").write_text(session)
    approval = Path(window["approval_file"]).read_bytes() if approval_bytes is None else approval_bytes
    (target / "request.txt").write_text(
        f"schema=2\nsource=JForex\nsymbol=XAU/USD\nstart={window['start_utc']}\n"
        f"end_exclusive={window['end_exclusive_utc']}\nchunk_ms=3600000\nstage={window['stage']}\n"
        f"approval_sha256={hashlib.sha256(approval).hexdigest()}\nsession_id={window['session_id']}\n"
        f"session_sha256={hashlib.sha256(session.encode()).hexdigest()}\n")
    return target


def seal_hour(target, lo, hi, rows=1, state="OBSERVED"):
    raw = target / f"{lo:013d}_{hi:013d}.csv"
    body = "epoch_ms,bid,ask,bid_volume,ask_volume\n" + "".join(f"{lo + i},2000,2001,1,1\n" for i in range(rows))
    raw.write_text(body)
    row = f"{lo},{hi},{rows},{lo},{lo + rows - 1},{raw.stat().st_size},{mt.sha256(raw)},{state},0,0,0\n"
    raw.with_suffix(".receipt").write_text(row)
    raw.with_suffix(".sealed").write_text(row)
    return raw


def test_operation_record_edit_to_full_is_refused(tmp_path, monkeypatch):
    args, code = prepare(tmp_path, monkeypatch)
    assert code == 0
    record_path = tmp_path / "trial-operation" / "request.json"
    record = mt.read_json(record_path)
    record["request"]["stage"] = "Full"
    record["request"]["windows"][0].update(start_utc=mt.TARGET_START.isoformat(),
                                           end_exclusive_utc=mt.TARGET_END.isoformat())
    record_path.write_text(json.dumps(record))
    args.resume = True
    with pytest.raises(ValueError, match="identical operation"):
        w.jforex(args, tmp_path)


def test_approval_file_rewritten_for_full_is_refused(tmp_path, monkeypatch):
    args, _ = prepare(tmp_path, monkeypatch)
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    path = Path(window["approval_file"])
    forged = (path.read_text().replace("stage=Pilot", "stage=Full").replace(PILOT, FULL)
              .replace(f"start_epoch_ms={mt.epoch_ms(datetime.fromisoformat(window['start_utc']))}",
                       f"start_epoch_ms={mt.epoch_ms(mt.TARGET_START)}"))
    path.write_text(forged)
    args.resume = True
    with pytest.raises(ValueError, match="approval differs"):
        w.jforex(args, tmp_path)
    assert path.read_text() == forged  # the evidence of tampering is preserved, not "repaired"


@pytest.mark.parametrize("change", ["window", "stage-full", "client-build", "root"])
def test_resume_with_changed_arguments_is_refused(tmp_path, monkeypatch, change):
    args, _ = prepare(tmp_path, monkeypatch)
    args.resume = True
    root = tmp_path
    if change == "window":
        args.window = "2026-11-30"
    elif change == "stage-full":
        args.stage, args.window, args.authorize_full, args.approve_history = "Full", None, FULL, None
        monkeypatch.setattr(w, "storage", lambda *a: None)
    elif change == "client-build":
        args.client_build = "4.1.1"
    else:
        root = tmp_path / "moved"
        root.mkdir()
        os.rename(tmp_path / "trial-operation", root / "trial-operation")
    with pytest.raises(ValueError):
        w.jforex(args, root)


def test_approval_reuse_across_operations_is_refused(tmp_path, monkeypatch):
    prepare(tmp_path, monkeypatch, run="first")
    prepare(tmp_path, monkeypatch, run="second")
    first, = mt.read_json(tmp_path / "first-operation" / "desktop-plan.json")
    second, = mt.read_json(tmp_path / "second-operation" / "desktop-plan.json")
    assert first["session_id"] != second["session_id"]
    reused = Path(first["approval_file"]).read_bytes()
    assert reused != Path(second["approval_file"]).read_bytes()
    Path(second["approval_file"]).write_bytes(reused)
    with pytest.raises(ValueError, match="approval differs"):
        prepare(tmp_path, monkeypatch, run="second", resume=True)


def test_provenance_refuses_destination_substitution_and_session_mismatch(tmp_path, monkeypatch):
    prepare(tmp_path, monkeypatch)
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    target = desktop_export(tmp_path, window)
    w.operation_provenance(tmp_path, target, "jforex")  # control: the genuine export is accepted
    # Same operation, but files moved into an unapproved folder.
    other = tmp_path / "trial-20200309"
    os.rename(target, other)
    with pytest.raises(ValueError, match="outside the approved operation"):
        w.operation_provenance(tmp_path, other, "jforex")
    os.rename(other, target)
    session = target / "session.txt"
    session.write_text(session.read_text().replace("client_build=4.1.0", "client_build=4.9.9"))
    with pytest.raises(ValueError):
        w.operation_provenance(tmp_path, target, "jforex")


def test_provenance_refuses_request_bound_to_other_approval(tmp_path, monkeypatch):
    prepare(tmp_path, monkeypatch)
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    target = desktop_export(tmp_path, window, approval_bytes=b"stage=Full\n")
    with pytest.raises(ValueError, match="approval provenance"):
        w.operation_provenance(tmp_path, target, "jforex")


# --------------------------------------------------------------------------- IQA-03

def test_prepare_resume_refuses_unknown_sealed_orphan_outside_window(tmp_path, monkeypatch):
    args, _ = prepare(tmp_path, monkeypatch)
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    target = desktop_export(tmp_path, window)
    lo = mt.epoch_ms(datetime.fromisoformat(window["start_utc"]))
    stranger = seal_hour(target, lo + 3_600_000, lo + 7_200_000)
    before = {p.name: p.read_bytes() for p in target.iterdir()}
    args.resume = True
    with pytest.raises(ValueError):
        w.jforex(args, tmp_path)
    after = {p.name: p.read_bytes() for p in target.iterdir() if p.name != ".capture.lock"}
    assert after == before
    assert stranger.exists()


def test_prepare_refuses_existing_folder_without_journal(tmp_path, monkeypatch):
    args, _ = prepare(tmp_path, monkeypatch)
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    target = tmp_path / window["folder"]
    target.mkdir()
    (target / "x.sealed").write_text("foreign")
    args.resume = True
    with pytest.raises(ValueError, match="Orphan"):
        w.jforex(args, tmp_path)
    assert (target / "x.sealed").read_text() == "foreign"


def test_fresh_prepare_refuses_any_preexisting_folder(tmp_path, monkeypatch):
    (tmp_path / "trial-20200115").mkdir()
    with pytest.raises(ValueError, match="already exists"):
        prepare(tmp_path, monkeypatch)
    assert not (tmp_path / "trial-operation").exists()


def test_inventory_refuses_tampered_seal_or_csv(tmp_path, monkeypatch):
    prepare(tmp_path, monkeypatch)
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    target = desktop_export(tmp_path, window)
    lo = mt.epoch_ms(datetime.fromisoformat(window["start_utc"]))
    raw = seal_hour(target, lo, lo + 3_600_000)
    inv.inventory(target, "jforex")  # control
    raw.write_text(raw.read_text() + f"{lo + 5},2000,2001,1,1\n")
    with pytest.raises(ValueError):
        inv.inventory(target, "jforex")
    raw.with_suffix(".sealed").unlink()
    with pytest.raises(ValueError):
        inv.inventory(target, "jforex")


# --------------------------------------------------------------------------- IQA-04

def m1_plan(chunk=1):
    start, end = w.bounds("2020-01-15", True)
    return {"schema": mt.SCHEMA, "action": "acquire", "start": start.isoformat(), "end": end.isoformat(),
            "chunk_minutes": chunk, "kinds": ["m1"], "identity": {}, "evidence": {}}


class Feed:
    """Deterministic synthetic SDK response: every read differs so snapshots are distinct."""

    def __init__(self):
        self.calls = []

    def __call__(self, request, _timeout):
        lower = datetime.fromisoformat(request["start"])
        upper = datetime.fromisoformat(request["end"])
        self.calls.append(request["start"])
        rows = np.array([(mt.epoch_ms(lower) // 1000, 2000, 2010, 1990, 2000 + len(self.calls), 1, 1, 0)],
                        dtype=DTYPE)
        return mt.save_rows(rows, "m1", lower, upper, Path(request["stage"]))


@pytest.fixture
def captured(tmp_path):
    plan = m1_plan()
    feed = Feed()
    mt.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=feed)
    return tmp_path, plan, feed


def keys(plan):
    return [key for key, *_ in mt.jobs(plan)]


def test_substituted_earlier_snapshot_with_correct_name_is_refused(captured):
    root, plan, _ = captured
    key = keys(plan)[0]
    first = mt.read_json(mt.checkpoint(root, key))["attempts"][0]
    path = root / "raw" / f"{key}.{first['sha256']}.csv"
    path.write_bytes(path.read_bytes().replace(b"2001", b"2999"))
    for check in (lambda: mt.verify_chain(root, plan), lambda: inv.inventory(root, "mt5"),
                  lambda: mt.acquire(root, plan, {}, 60, 2, True, {}, runner=forbid)):
        with pytest.raises(ValueError):
            check()


def test_receipts_swapped_between_chunks_are_refused(captured):
    root, plan, _ = captured
    a, b = (mt.checkpoint(root, key) for key in keys(plan)[:2])
    ab, bb = a.read_bytes(), b.read_bytes()
    a.write_bytes(bb)
    b.write_bytes(ab)
    with pytest.raises(ValueError):
        inv.inventory(root, "mt5")


def test_middle_receipt_removed_is_refused_everywhere(captured):
    root, plan, _ = captured
    from scripts.validate_broker_history import mt5_sources
    key = keys(plan)[1]
    mt.checkpoint(root, key).unlink()
    mt.checkpoint(root, key).with_suffix(".chain").unlink()
    for item in (root / "raw").glob(key + ".*.csv"):
        item.unlink()
    with pytest.raises(ValueError, match="earlier checkpoint"):
        inv.inventory(root, "mt5")
    with pytest.raises(ValueError, match="earlier checkpoint"):
        list(mt5_sources(root, "m1", {}))
    with pytest.raises(ValueError, match="earlier checkpoint"):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=forbid)


def test_chain_anchor_removed_or_extra_receipt_is_refused(captured):
    root, plan, _ = captured
    anchor = mt.checkpoint(root, keys(plan)[0]).with_suffix(".chain")
    saved = anchor.read_bytes()
    anchor.unlink()
    with pytest.raises(ValueError, match="commitment"):
        mt.verify_chain(root, plan)
    anchor.write_bytes(saved)
    (root / "checkpoints" / "20200115T1500Z_20200115T1501Z_m1.json").write_text("{}")
    with pytest.raises(ValueError):
        mt.verify_chain(root, plan)


def test_orphan_raw_snapshot_is_refused_not_deleted(captured):
    root, plan, _ = captured
    orphan = root / "raw" / f"{keys(plan)[0]}.{'0' * 64}.csv"
    orphan.write_bytes(b"orphan")
    with pytest.raises(ValueError, match="orphan"):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=forbid)
    assert orphan.read_bytes() == b"orphan"


def test_duplicate_key_in_checkpoint_is_refused(captured):
    root, plan, _ = captured
    marker = mt.checkpoint(root, keys(plan)[0])
    text = marker.read_text()
    marker.write_text(text.replace('{\n', '{\n  "status": "OBSERVED",\n', 1))
    with pytest.raises(ValueError, match="Duplicate"):
        mt.verify_chain(root, plan)


@pytest.mark.xfail(strict=True, reason="NEW-01: removing the final chunk's receipt, anchor and snapshots together "
                                       "is not detected by verify_chain, inventory or replay")
def test_new01_tail_truncation_is_detected(captured):
    root, plan, _ = captured
    last = keys(plan)[-1]
    for path in (mt.checkpoint(root, last), mt.checkpoint(root, last).with_suffix(".chain"),
                 *(root / "raw").glob(last + ".*.csv")):
        path.unlink()
    with pytest.raises(ValueError):
        mt.verify_chain(root, plan)


@pytest.mark.xfail(strict=True, reason="NEW-01: the JForex receipt prefix check also accepts a truncated tail")
def test_new01_jforex_tail_truncation_is_detected(tmp_path, monkeypatch):
    prepare(tmp_path, monkeypatch, stage="Full")
    settings = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    window = settings[0]
    target = desktop_export(tmp_path, window)
    lo = mt.epoch_ms(datetime.fromisoformat(window["start_utc"]))
    seal_hour(target, lo, lo + 3_600_000)
    last = seal_hour(target, lo + 3_600_000, lo + 7_200_000)
    for path in (last, last.with_suffix(".receipt"), last.with_suffix(".sealed")):
        path.unlink()
    with pytest.raises(ValueError):
        inv.inventory(target, "jforex")


@pytest.mark.xfail(strict=True, reason="NEW-02: chain anchors are unkeyed digests stored beside the receipt; "
                                       "a rewritten receipt plus recomputed anchor hides a removed snapshot")
def test_new02_coordinated_rewrite_is_detected(captured):
    root, plan, _ = captured
    key = keys(plan)[0]
    marker = mt.checkpoint(root, key)
    entry = mt.read_json(marker)
    dropped = entry["attempts"].pop(0)
    (root / "raw" / f"{key}.{dropped['sha256']}.csv").unlink()
    marker.write_text(json.dumps(entry))
    marker.with_suffix(".chain").write_text(json.dumps({"sha256": mt.plan_digest(entry)}))
    with pytest.raises(ValueError):
        mt.verify_chain(root, plan)


# --------------------------------------------------------------------------- IQA-05

def all_bytes(root):
    """Raw evidence bytes: published snapshots, staging and the interruption archive."""
    found = set()
    for path in (root / "raw").rglob("*") if (root / "raw").exists() else ():
        if path.is_file():
            found.add(hashlib.sha256(path.read_bytes()).hexdigest())
    return found


def io_counter(monkeypatch, fail_at):
    """Interrupt at the n-th durable filesystem operation used by the exporter."""
    count = [0]
    targets = {"replace": mt.os.replace, "link": mt.os.link, "fsync": mt.os.fsync}

    def wrap(name):
        def call(*args, **kwargs):
            count[0] += 1
            if count[0] == fail_at:
                raise KeyboardInterrupt(name)
            return targets[name](*args, **kwargs)
        return call

    for name in targets:
        monkeypatch.setattr(mt.os, name, wrap(name))
    real_unlink = Path.unlink

    def unlink(self, *args, **kwargs):
        count[0] += 1
        if count[0] == fail_at:
            raise KeyboardInterrupt("unlink")
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", unlink)
    return count, targets, real_unlink


def restore(monkeypatch, targets, real_unlink):
    for name, function in targets.items():
        monkeypatch.setattr(mt.os, name, function)
    monkeypatch.setattr(Path, "unlink", real_unlink)


def reference_operations(tmp_path, monkeypatch):
    root = tmp_path / "reference"
    root.mkdir()
    count, targets, real_unlink = io_counter(monkeypatch, fail_at=-1)
    mt.acquire(root, m1_plan(5), {}, 60, 2, False, {"account_environment": "demo"}, runner=Feed())
    restore(monkeypatch, targets, real_unlink)
    return count[0], root


def test_interruption_sweep_recovers_deterministically_without_loss(tmp_path, monkeypatch):
    total, reference = reference_operations(tmp_path, monkeypatch)
    expected = {k: mt.read_json(mt.checkpoint(reference, k))["status"] for k in keys(m1_plan(5))}
    assert total > 10
    for fail_at in range(1, total + 1):
        root = tmp_path / f"cut{fail_at}"
        root.mkdir()
        feed = Feed()
        _, targets, real_unlink = io_counter(monkeypatch, fail_at)
        with pytest.raises(KeyboardInterrupt):
            mt.acquire(root, m1_plan(5), {}, 60, 2, False, {"account_environment": "demo"}, runner=feed)
        restore(monkeypatch, targets, real_unlink)
        before = all_bytes(root)
        journaled = {p.stem: mt.read_json(p)["attempts"] for p in (root / "checkpoints").glob("*.pending")}
        committed = {p.stem: mt.read_json(p)["attempts"] for p in (root / "checkpoints").glob("*.json")}
        mt.acquire(root, m1_plan(5), {}, 60, 2, True, {"account_environment": "demo"}, runner=feed)
        after = all_bytes(root)
        # No byte sequence that existed on disk at the interruption point disappears.
        assert before <= after, f"evidence lost after interruption {fail_at}"
        # Journaled and committed attempt histories survive as a prefix of the final receipt.
        for k, attempts in {**committed, **journaled}.items():
            assert mt.read_json(mt.checkpoint(root, k))["attempts"][:len(attempts)] == attempts
        windows, files = inv.inventory(root, "mt5")
        assert {k: mt.read_json(mt.checkpoint(root, k))["status"] for k in keys(m1_plan(5))} == expected
        # CLOCK_UNVERIFIED is not final, so a further resume reads again. It must only
        # append to each receipt's attempt history and keep every earlier snapshot.
        history = {k: mt.read_json(mt.checkpoint(root, k))["attempts"] for k in keys(m1_plan(5))}
        mt.acquire(root, m1_plan(5), {}, 60, 2, True, {"account_environment": "demo"}, runner=feed)
        for k, attempts in history.items():
            assert mt.read_json(mt.checkpoint(root, k))["attempts"][:len(attempts)] == attempts
        assert {f["file"] for f in files} <= {f["file"] for f in inv.inventory(root, "mt5")[1]}


def test_partial_raw_write_is_archived_not_published(tmp_path, monkeypatch):
    plan = m1_plan(5)
    feed = Feed()

    def torn(request, timeout):
        Path(request["stage"]).write_bytes(b"source_epoch_ms,open\n1579096")
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        mt.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=torn)
    mt.acquire(tmp_path, plan, {}, 60, 2, True, {}, runner=feed)
    archived = [p.read_bytes() for p in (tmp_path / "raw" / "interrupted").iterdir()]
    assert archived == [b"source_epoch_ms,open\n1579096"]
    assert all(b"1579096\n" not in p.read_bytes() or p.stat().st_size > 40 for p in (tmp_path / "raw").glob("*.csv"))
    inv.inventory(tmp_path, "mt5")


def test_forged_pending_receipt_that_rewrites_history_is_refused(captured):
    root, plan, _ = captured
    key = keys(plan)[0]
    marker = mt.checkpoint(root, key)
    entry = mt.read_json(marker)
    forged = {**entry, "attempts": entry["attempts"][1:] + entry["attempts"][:1]}
    marker.with_suffix(".pending").write_text(json.dumps(forged))
    with pytest.raises(ValueError):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=forbid)
    assert mt.read_json(marker) == entry


def test_unknown_pending_receipt_fails_closed(captured):
    root, plan, _ = captured
    (root / "checkpoints" / "20991231T0000Z_20991231T0001Z_m1.pending").write_text("{}")
    with pytest.raises((ValueError, KeyError)):
        mt.acquire(root, plan, {}, 60, 2, True, {}, runner=forbid)


def test_uninitialized_folder_with_foreign_file_is_preserved(tmp_path):
    (tmp_path / "notes.csv").write_text("foreign")
    with pytest.raises(ValueError, match="Preserve"):
        mt.acquire(tmp_path, m1_plan(5), {}, 60, 2, False, {}, runner=forbid)
    assert (tmp_path / "notes.csv").read_text() == "foreign"


def test_interrupted_initialization_with_different_plan_is_refused(tmp_path):
    mt.atomic_json(tmp_path / "initialization.json", m1_plan(5))
    with pytest.raises(ValueError, match="differs"):
        mt.acquire(tmp_path, m1_plan(1), {}, 60, 2, True, {}, runner=forbid)


# --------------------------------------------------------------------------- IQA-06

def evidence_doc(tmp_path, body):
    doc = tmp_path / "evidence.json"
    doc.write_text(body)
    return doc


def test_duplicate_top_level_and_nested_keys_are_refused(tmp_path):
    artifact = tmp_path / "a.txt"
    artifact.write_text("synthetic")
    digest = mt.sha256(artifact)
    for body in (
        '{"schema":1,"schema":1,"identity":{},"revision":"r","artifacts":{"%s":"a.txt"}}' % digest,
        '{"schema":1,"identity":{"symbol":"GOLD","symbol":"GOLDmicro"},"revision":"r","artifacts":{"%s":"a.txt"}}' % digest,
        '{"schema":1,"identity":{},"revision":"r","artifacts":{"%s":"a.txt"},"clock":[{"evidence":"x","evidence":"y"}]}' % digest,
    ):
        with pytest.raises(ValueError, match="Duplicate"):
            mt.load_evidence(evidence_doc(tmp_path, body), {"symbol": "GOLD"} if "GOLD" in body else {})


@pytest.mark.parametrize("name", ["../a.txt", "sub/a.txt", "", "."])
def test_artifact_path_traversal_is_refused(tmp_path, name):
    (tmp_path / "a.txt").write_text("synthetic")
    doc = evidence_doc(tmp_path, json.dumps({"schema": 1, "identity": {}, "revision": "r",
                                             "artifacts": {"a" * 64: name}}))
    with pytest.raises((ValueError, OSError)):
        mt.load_evidence(doc, {})


def test_artifact_symlink_directory_and_same_file_twice_are_refused(tmp_path):
    real = tmp_path / "a.txt"
    real.write_text("synthetic")
    digest = mt.sha256(real)
    (tmp_path / "link.txt").symlink_to(real)
    (tmp_path / "folder").mkdir()
    for artifacts in ({digest: "link.txt"}, {"b" * 64: "folder"}, {digest: "a.txt", "c" * 64: "a.txt"}):
        doc = evidence_doc(tmp_path, json.dumps({"schema": 1, "identity": {}, "revision": "r", "artifacts": artifacts}))
        with pytest.raises(ValueError):
            mt.load_evidence(doc, {})


def test_uppercase_digest_identifier_is_refused(tmp_path):
    real = tmp_path / "a.txt"
    real.write_text("synthetic")
    doc = evidence_doc(tmp_path, json.dumps({"schema": 1, "identity": {}, "revision": "r",
                                             "artifacts": {mt.sha256(real).upper(): "a.txt"}}))
    with pytest.raises(ValueError):
        mt.load_evidence(doc, {})


def test_duplicate_keys_in_operation_record_are_refused(tmp_path):
    operation = tmp_path / "trial-operation"
    operation.mkdir()
    (operation / "request.json").write_text('{"schema":1,"source":"mt5","source":"jforex","run_id":"x",'
                                            '"repository_sha":"' + "c" * 40 + '","exporter_sha256":"' + "d" * 64
                                            + '","request":{}}')
    with pytest.raises(ValueError, match="Duplicate"):
        w.bind_run(tmp_path, "trial", "mt5", {}, True)


@pytest.mark.xfail(strict=True, reason="NEW-05: the legacy MT5 probe accepts the Pilot acknowledgement for "
                                       "dates outside the five documented WINPREP pilot dates")
def test_new05_legacy_probe_limited_to_winprep_pilot_dates(monkeypatch, tmp_path, capsys):
    from scripts import probe_mt5_history as legacy
    monkeypatch.setattr(sys, "argv", ["probe", "--approval", PILOT, "--terminal", "t.exe", "--server", "X",
                                      "--symbol", "GOLD", "--output", str(tmp_path / "o"),
                                      "--start", "2021-11-08T14:00:00Z", "--end", "2021-11-08T15:00:00Z"])
    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(SystemExit):
        legacy.main()
    # Secure behaviour: refused by the authorization gate, not by the later platform check.
    assert "Run this probe on Windows" not in capsys.readouterr().err
