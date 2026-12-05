"""Independent, offline acceptance probes against the pinned candidate."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
from zipfile import ZipFile

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts.windows.jforex_fixture import desktop_commit, desktop_scope
from scripts.windows import winprep as w

SESSION = "f26dd7ef-34a0-4e38-8e0f-7a4b1669fcd3"
PROBE_ACK = "ACQUIRE-HISTORICAL-PROBE"
PILOT_ACK = "ACQUIRE-BOUNDED-PILOT"


@pytest.fixture(autouse=True)
def pinned_source(monkeypatch):
    monkeypatch.setattr(w, "repository", lambda source: {"repository_sha": "a" * 40, "exporter_sha256": "b" * 64})


@pytest.mark.parametrize("command,options", [
    ("acquire", ["--stage=Full", "--resume"]),
    ("acquire", ["--stage=Full", "--authorize-full=WRONG"]),
    ("acquire", ["--stage=Full", "--authorize-full=" + w.APPROVAL, "--window=2020-01-15"]),
    ("jforex", ["--stage=Pilot", "--authorize-full=" + w.APPROVAL]),
    ("jforex", ["--stage=Full", "--resume"]),
])
def test_launcher_stage_gate(command, options):
    mandatory = ["--server=XM-Demo"] if command == "acquire" else []
    args = w.parser().parse_args([command, "--root=unused", "--run=trial", *mandatory, *options])
    with pytest.raises(ValueError):
        w.plans(args)


@pytest.mark.parametrize("argv", [
    ["probe", "--server=XM-Demo", "--stage=Full"],
    ["preflight", "--stage=Full"],
    ["acquire", "--run=trial", "--server=XM-Demo", "--window=2026-02-30"],
    ["jforex", "--run=trial", "--start=2020-01-01"],
])
def test_parser_refuses_modified_stages_and_dates(argv):
    with pytest.raises(SystemExit) as error:
        w.parser().parse_args([*argv, "--root=unused"])
    assert error.value.code == 2


@pytest.mark.parametrize("flags", [[], ["--stage", "Full", "--approval", "wrong"],
    ["--stage", "Pilot", "--approval", PILOT_ACK],
    ["--stage", "Full", "--approval", PILOT_ACK]])
def test_direct_mt5_full_refused_before_history(tmp_path, monkeypatch, flags):
    def forbidden(*args):
        pytest.fail("Unauthorized acquisition reached the provider")

    monkeypatch.setattr(mt, "call_worker", forbidden)
    monkeypatch.setattr(mt, "acquire", forbidden)
    terminal = tmp_path / "terminal64.exe"
    terminal.touch()
    with pytest.raises(SystemExit) as error:
        mt.main(["acquire", "--terminal", str(terminal), "--server", "XM-Demo",
                 "--symbol", "GOLD", "--output", str(tmp_path / "raw"),
                 "--start", "2020-01-01T00:00:00Z", "--end", "2026-12-01T00:00:00Z", *flags])
    assert error.value.code == 2
    assert not (tmp_path / "raw").exists()


def test_direct_worker_refuses_unapproved_history(monkeypatch):
    monkeypatch.setattr(mt.sys, "platform", "win32")
    monkeypatch.setattr(mt.importlib, "import_module", lambda *_: pytest.fail("Reached SDK"))
    assert mt.worker({"action": "capture"})["status"] == "AUTHORIZATION_REQUIRED"


def test_jforex_resume_and_provenance_refuse_extended_desktop_plan(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "jforex_prerequisites", lambda args: {})
    args = NS(stage="Pilot", authorize_full=None, window="2020-01-15", run="trial", resume=False,
              client_build="4.1.0", approve_history=PILOT_ACK)
    assert w.jforex(args, tmp_path) == 0
    operation = tmp_path / "trial-operation"
    path = operation / "desktop-plan.json"
    config = mt.read_json(path)
    config[0].update(start_utc=mt.TARGET_START.isoformat(), end_exclusive_utc=mt.TARGET_END.isoformat())
    path.write_text(json.dumps(config))
    args.resume = True
    with pytest.raises(ValueError, match="settings differ"):
        w.jforex(args, tmp_path)
    target = tmp_path / config[0]["folder"]
    target.mkdir()
    write_desktop(target, mt.TARGET_START, mt.TARGET_END, config[0]["session_id"])
    with pytest.raises(ValueError, match="settings differ"):
        w.operation_provenance(tmp_path, target, "jforex")
    assert mt.read_json(operation / "request.json")["request"]["stage"] == "Pilot"


def sdk(connected=True, account=True, base="XAU"):
    instance = NS(__version__="5.0.6231", TIMEFRAME_M1=1)
    instance.initialize = lambda path, timeout: True
    instance.terminal_info = lambda: NS(connected=connected, build=6000, maxbars=10000)
    instance.account_info = lambda: NS(server="XM-Demo", company="XM", trade_mode=0, login=4815162342) if account else None
    instance.symbol_info = lambda name: NS(name=name, visible=True, custom=False, currency_base=base,
        currency_profit="USD", trade_calc_mode=2, expiration_time=0, start_time=0, chart_mode=0)
    instance.symbols_get = lambda: [NS(name=name, currency_base="XAU", custom=False) for name in ("GOLD", "GOLDmicro")]
    instance.last_error = lambda: (-6, "fixture-password")
    instance.version = lambda: (5, 6000, "")
    instance.shutdown = lambda: None
    return instance


@pytest.mark.parametrize("instance,symbol,expected", [
    (sdk(connected=False), "GOLD", "DISCONNECTED"),
    (sdk(account=False), "GOLD", "AUTH_FAILURE"),
    (sdk(base="EUR"), "GOLD", "UNEXPECTED_INSTRUMENT"),
    (sdk(), None, "READY"),
])
def test_sdk_preflight_without_trade_or_history(monkeypatch, instance, symbol, expected):
    monkeypatch.setattr(mt.sys, "platform", "win32")
    monkeypatch.setattr(mt, "environment", lambda: {})
    monkeypatch.setattr(mt.importlib, "import_module", lambda name: instance)
    result = mt.worker({"action": "preflight", "terminal": "fixture", "server": "XM-Demo", "symbol": symbol})
    assert result["status"] == expected
    assert "4815162342" not in str(result) and "fixture-password" not in str(result)
    if symbol is None:
        assert result["preflight"]["gold_candidates"] == ["GOLD", "GOLDmicro"]


def m1_plan():
    start, end = w.bounds("2020-01-15", True)
    return {"schema": mt.SCHEMA, "action": "acquire", "start": start.isoformat(), "end": end.isoformat(),
            "chunk_minutes": 5, "kinds": ["m1"], "identity": {}, "evidence": {}}


def test_interrupted_first_plan_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "terminal", lambda path: "fixture")
    monkeypatch.setattr(w, "xm_dependencies", lambda: None)
    monkeypatch.setattr(mt, "stable_identity", lambda meta: {})
    monkeypatch.setattr(mt, "call_worker", lambda *args: {"status": "READY", "preflight": {"account_environment": "demo"}})
    original = mt.atomic_json

    def interrupt(path, value):
        if path.name == "plan.json":
            raise KeyboardInterrupt
        return original(path, value)

    monkeypatch.setattr(mt, "atomic_json", interrupt)
    args = NS(stage="Probe", authorize_full=None, window="2020-01-15", terminal=None,
              server="XM-Demo", symbol="GOLD", run="trial", ticks=False, evidence=None, resume=False,
              approve_history=PROBE_ACK)
    with pytest.raises(KeyboardInterrupt):
        w.xm(args, tmp_path)
    assert (tmp_path / "trial-20200115" / "preflight.json").is_file()
    monkeypatch.setattr(mt, "atomic_json", original)
    args.resume = True
    monkeypatch.setattr(mt, "call_worker", lambda request, _: {"status": "AUTH_FAILURE"}
                        if request["action"] == "capture" else
                        {"status": "READY", "preflight": {"account_environment": "demo"}})
    assert w.xm(args, tmp_path) == 2
    assert (tmp_path / "trial-20200115" / "plan.json").is_file()


def test_missing_modified_or_reordered_prior_snapshot_fails_closed(tmp_path):
    plan = m1_plan()
    _, _, start, end = next(mt.jobs(plan))
    timestamp = mt.epoch_ms(start) // 1000
    dtype = [(name, "i8") for name in ("time", "open", "high", "low", "close",
                                      "tick_volume", "spread", "real_volume")]
    calls = []

    def worker(request, timeout):
        close = 2000 + len(calls)
        calls.append(close)
        rows = np.array([(timestamp, 2000, 2010, 1990, close, 1, 1, 0)], dtype=dtype)
        return mt.save_rows(rows, "m1", start, end, Path(request["stage"]))

    summary = mt.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=worker)
    assert summary["outcome"] == "EVIDENCE_REQUIRED"
    windows, files = w.inventory(tmp_path, "mt5")
    assert len(calls) == len(files) == 2
    assert windows[0]["diagnostics"]["minutes_without_observations"] == 4
    old = next(entry for entry in files if entry["file"] != windows[0]["file"])
    older = tmp_path / old["file"]
    saved = older.read_bytes()
    older.write_bytes(saved + b"changed")
    with pytest.raises(ValueError, match="fingerprint"):
        w.inventory(tmp_path, "mt5")
    older.unlink()
    with pytest.raises(ValueError, match="fingerprint"):
        w.inventory(tmp_path, "mt5")
    with pytest.raises(ValueError, match="fingerprint"):
        mt.acquire(tmp_path, plan, {}, 60, 2, True, {}, runner=worker)
    assert len(calls) == 2
    older.write_bytes(saved)
    marker = next((tmp_path / "checkpoints").glob("*.json"))
    entry = mt.read_json(marker)
    entry["attempts"][0]["status"] = "TIMEOUT"
    mt.atomic_json(marker, entry)
    with pytest.raises(ValueError, match="commitment"):
        w.inventory(tmp_path, "mt5")
    entry["attempts"][0]["status"] = "CLOCK_UNVERIFIED"
    entry["attempts"].reverse()
    with pytest.raises(ValueError, match="fingerprint"):
        mt.verify_checkpoint(tmp_path, marker.stem, entry, "m1", start, end, {}, mt.plan_digest(plan))
    entry["attempts"].reverse()
    mt.atomic_json(marker, entry)
    latest = tmp_path / windows[0]["file"]
    original = latest.read_bytes()
    latest.write_bytes(original + b"changed")
    with pytest.raises(ValueError, match="fingerprint"):
        w.inventory(tmp_path, "mt5")
    latest.write_bytes(original)
    latest.unlink()
    with pytest.raises(ValueError, match="fingerprint"):
        w.inventory(tmp_path, "mt5")


def test_observation_anomalies_keep_original_bytes(tmp_path):
    from scripts.windows.inventory import observed
    raw = tmp_path / "m1.csv"
    body = b"source_epoch_ms,open,high,low,close\n60000,1,2,1,2\n60000,1,2,1,2\n60000,1,2,1,1\n-1,1,2,1,1\n"
    raw.write_bytes(body)
    stats, first, last = observed(raw, "source_epoch_ms", "m1", 0, 180000, True)
    assert (first, last) == (60000, 60000)
    assert [stats[k] for k in ("duplicate_rows", "distinct_rows_same_timestamp",
            "timestamp_regressions", "out_of_window_rows", "minutes_without_observations")] == [1, 1, 1, 1, 2]
    assert raw.read_bytes() == body


def test_retry_exhaustion_preserves_later_window(tmp_path, monkeypatch):
    monkeypatch.setattr(mt.time, "sleep", lambda seconds: None)
    plan = m1_plan()
    calls = []
    def worker(request, timeout):
        calls.append(request["start"])
        return {"status": "DISCONNECTED"}
    result = mt.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=worker)
    assert calls == [plan["start"]] * 2
    assert result["outcome"] == "CAPTURE_FAILED"
    entry = mt.read_json(next((tmp_path / "checkpoints").glob("*.json")))
    assert len(entry["attempts"]) == 2


def write_desktop(path, start, end, session=SESSION, approval=None):
    manifest = path / "session.txt"
    manifest.write_text(f"schema=2\nsource=Dukascopy/JForex\ninstrument=XAU/USD\nenvironment=DEMO\n"
                        f"session_id={session}\nclient_build=4.1.0\napi_version=2.13.99\nprivate=fixture-secret\n")
    (path / "request.txt").write_text(
        f"schema=2\nsource=JForex\nsymbol=XAU/USD\nstart={start.isoformat()}\n"
        f"end_exclusive={end.isoformat()}\nchunk_ms=3600000\nsession_id={session}\n"
        f"session_sha256={mt.sha256(manifest)}\n" +
        (f"stage=Pilot\napproval_sha256={mt.sha256(approval)}\n" if approval else ""))
    if approval:
        desktop_scope(path)


def test_desktop_orphan_refused_by_actual_prepare_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "jforex_prerequisites", lambda args: {})
    args = NS(stage="Pilot", authorize_full=None, window="2020-01-15", run="trial", resume=False,
              client_build="4.1.0", approve_history=PILOT_ACK)
    assert w.jforex(args, tmp_path) == 0
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    source = tmp_path / window["folder"]
    source.mkdir()
    start, end = w.bounds(args.window)
    write_desktop(source, start, end, window["session_id"], Path(window["approval_file"]))
    lo, hi = mt.epoch_ms(start), mt.epoch_ms(end)
    raw = source / f"{lo}_{hi}.csv"
    raw.write_bytes(b"synthetic orphan")
    args.resume = True
    with pytest.raises(ValueError, match="orphan"):
        w.jforex(args, tmp_path)
    assert raw.read_bytes() == b"synthetic orphan"
    with pytest.raises(ValueError, match="already exists"):
        w.jforex(NS(**(vars(args) | {"resume": False})), tmp_path)


def test_package_checksums_and_unrelated_files(tmp_path, monkeypatch):
    start, end = w.bounds("2020-01-15")
    folder = "trial-20200115"
    monkeypatch.setattr(w, "jforex_prerequisites", lambda args: {})
    args = NS(stage="Pilot", authorize_full=None, window="2020-01-15", run="trial", resume=False,
              client_build="4.1.0", approve_history=PILOT_ACK)
    assert w.jforex(args, tmp_path) == 0
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    source = tmp_path / folder
    source.mkdir()
    write_desktop(source, start, end, window["session_id"], Path(window["approval_file"]))
    (source / "terminal.ini").write_text("private account 4815162342")
    (source / "family.jpg").write_bytes(b"private photograph")
    (source / "partial.csv.part").write_bytes(b"incomplete fixture")
    lo, hi = mt.epoch_ms(start), mt.epoch_ms(end)
    raw = source / f"{lo}_{hi}.csv"
    raw.write_text(f"epoch_ms,bid,ask,bid_volume,ask_volume\n{lo},2000,2001,1,1\n")
    raw.with_suffix(".receipt").write_text(f"{lo},{hi},1,{lo},{lo},{raw.stat().st_size},{mt.sha256(raw)},OBSERVED,0,0,0\n")
    raw.with_suffix(".sealed").write_bytes(raw.with_suffix(".receipt").read_bytes())
    desktop_commit(raw)
    assert w.evidence(NS(command="package", destination="review", source="jforex", input=folder), tmp_path) == 0
    package = tmp_path / "review" / "evidence.zip"
    assert package.with_suffix(".zip.sha256").read_text().split()[0] == mt.sha256(package)
    with ZipFile(package) as archive:
        assert archive.testzip() is None
        checksums = dict(line.split("  ") for line in archive.read("SHA256SUMS").decode().splitlines())
        assert set(checksums.values()) == set(archive.namelist()) - {"SHA256SUMS"}
        for digest, filename in checksums.items():
            payload = archive.read(filename)
            assert filename == Path(filename).name
            assert hashlib.sha256(payload).hexdigest() == digest
            assert all(marker not in payload for marker in
                       (b"fixture-secret", b"4815162342", b"photograph", b"incomplete fixture", b",2000,2001,"))
        assert json.loads(archive.read("coverage.json"))["missing_ratio"] is None
        assert json.loads(archive.read("manifest.json"))["provider_qualification"] == "NOT_EVALUATED"


def test_duplicate_evidence_ids_are_refused(tmp_path):
    doc = tmp_path / "evidence.json"
    a = tmp_path / "a.txt"
    a.write_text("synthetic")
    digest = mt.sha256(a)
    doc.write_text('{"schema":1,"identity":{},"revision":"r1","artifacts":{'
                   f'"{digest}":"missing.txt","{digest}":"a.txt"' + "}}")
    with pytest.raises(ValueError, match="Duplicate evidence identifier"):
        mt.load_evidence(doc, {})


def test_argument_values_do_not_become_flags_and_storage_denial_is_fatal(tmp_path, monkeypatch):
    root = tmp_path / 'Private Ω'
    root.mkdir()
    with pytest.raises(ValueError, match="folder name"):
        w.child(root, "run; Write-Output INJECTION")
    args = w.parser().parse_args(["acquire", "--root=" + str(root),
        "--server=XM-Demo --stage=Full", "--run=trial"])
    assert args.stage == "Pilot" and args.server.endswith("--stage=Full")
    def denied(**kwargs):
        raise PermissionError("synthetic ACL")
    monkeypatch.setattr(w.tempfile, "TemporaryFile", denied)
    with pytest.raises(PermissionError, match="synthetic ACL"):
        w.storage(root)


@pytest.mark.parametrize("field,replacement", [
    ("folder", "different-20200115"), ("stage", "Full"), ("session_id", SESSION),
    ("client_build", "4.2.0"), ("approval_file", "other.approval"),
])
def test_jforex_rejects_other_critical_settings(tmp_path, monkeypatch, field, replacement):
    monkeypatch.setattr(w, "jforex_prerequisites", lambda args: {})
    args = NS(stage="Pilot", authorize_full=None, window="2020-01-15", run="trial", resume=False,
              client_build="4.1.0", approve_history=PILOT_ACK)
    assert w.jforex(args, tmp_path) == 0
    settings = tmp_path / "trial-operation" / "desktop-plan.json"
    values = mt.read_json(settings)
    values[0][field] = replacement
    settings.write_text(json.dumps(values))
    args.resume = True
    with pytest.raises(ValueError, match="settings differ"):
        w.jforex(args, tmp_path)


@pytest.mark.parametrize("change", ["case-alias", "missing", "hash"])
def test_evidence_rejects_missing_conflicting_or_changed_files(tmp_path, change):
    artifact = tmp_path / "fixture.txt"
    artifact.write_text("synthetic")
    good = mt.sha256(artifact)
    references = {good: artifact.name}
    if change == "case-alias":
        alias = tmp_path / "FIXTURE.txt"
        if not alias.exists():
            alias.write_text("different")
        references["f" * 64] = alias.name
    elif change == "missing":
        artifact.unlink()
    else:
        artifact.write_text("changed")
    document = tmp_path / "evidence.json"
    document.write_text(json.dumps({"schema": 1, "revision": "fixture", "identity": {}, "artifacts": references}))
    with pytest.raises(ValueError, match="artifact|mapping"):
        mt.load_evidence(document, {})


@pytest.mark.parametrize("command", ["acquire", "jforex"])
@pytest.mark.parametrize("stage,token", [("Pilot", None), ("Pilot", PROBE_ACK),
                                        ("Full", PILOT_ACK)])
def test_provider_launchers_refuse_insufficient_approval(tmp_path, monkeypatch, command, stage, token):
    def forbidden(*args):
        pytest.fail("Provider setup reached with insufficient approval")

    monkeypatch.setattr(w, "jforex_prerequisites", forbidden)
    monkeypatch.setattr(w, "xm_dependencies", forbidden)
    args = NS(stage=stage, window=None, authorize_full=None, approve_history=None, symbol="GOLD")
    if stage == "Full":
        args.authorize_full = token
    else:
        args.approve_history = token
    with pytest.raises(ValueError, match="requires explicit"):
        (w.xm if command == "acquire" else w.jforex)(args, tmp_path)
    assert not list(tmp_path.iterdir())


def test_initial_pending_snapshot_recovered_before_next_read(tmp_path, monkeypatch):
    plan = m1_plan()
    key, _, lower, upper = next(mt.jobs(plan))
    rows = np.array([(mt.epoch_ms(lower) // 1000, 2000, 2010, 1990, 2005, 1, 1, 0)],
                    dtype=[(name, "i8") for name in
                           ("time", "open", "high", "low", "close", "tick_volume",
                            "spread", "real_volume")])
    calls = []

    def fixture(request, _):
        calls.append(request["start"])
        return mt.save_rows(rows, "m1", lower, upper, Path(request["stage"]))

    actual = mt.atomic_json

    def interrupt(path, value):
        if path == mt.checkpoint(tmp_path, key):
            raise KeyboardInterrupt
        return actual(path, value)

    monkeypatch.setattr(mt, "atomic_json", interrupt)
    with pytest.raises(KeyboardInterrupt):
        mt.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=fixture)
    snapshot, = (tmp_path / "raw").glob("*.csv")
    original = snapshot.read_bytes()
    with pytest.raises(ValueError, match="Snapshot chain"):
        w.inventory(tmp_path, "mt5")
    monkeypatch.setattr(mt, "atomic_json", actual)

    def next_attempt(request, timeout):
        receipt = mt.read_json(mt.checkpoint(tmp_path, key))
        assert len(receipt["attempts"]) >= 1 and receipt["sha256"] == mt.sha256(snapshot)
        return fixture(request, timeout)

    mt.acquire(tmp_path, plan, {}, 60, 2, True, {}, runner=next_attempt)
    assert snapshot.read_bytes() == original
    assert len(w.inventory(tmp_path, "mt5")[1]) == 1
    assert len(mt.read_json(mt.checkpoint(tmp_path, key))["attempts"]) == len(calls)


def test_interrupted_operation_record_publication_resumes(tmp_path, monkeypatch):
    request = {"stage": "Pilot"}
    actual = mt.os.replace

    def interrupt(source, destination):
        if destination.name == "request.json":
            raise KeyboardInterrupt
        return actual(source, destination)

    monkeypatch.setattr(mt.os, "replace", interrupt)
    with pytest.raises(KeyboardInterrupt):
        w.bind_run(tmp_path, "trial", "mt5", request, False)
    operation = tmp_path / "trial-operation"
    partial = (operation / "request.json.part").read_bytes()
    assert not (operation / "request.json").exists()
    monkeypatch.setattr(mt.os, "replace", actual)
    _, record = w.bind_run(tmp_path, "trial", "mt5", request, True)
    assert record["request"] == request
    archived, = (operation / "interrupted").iterdir()
    assert archived.read_bytes() == partial


@pytest.mark.parametrize("field", ["server", "symbol", "terminal", "destination", "window", "product"])
def test_mt5_worker_refuses_changes_outside_approved_capture(tmp_path, monkeypatch, field):
    lower, upper = w.bounds("2020-01-15", probe=True)
    identity = {"symbol": "GOLD", "server": "XM-Demo"}
    key = f"{lower:%Y%m%dT%H%MZ}_{upper:%Y%m%dT%H%MZ}_m1"
    plan = {"stage": "Probe", "start": lower.isoformat(), "end": upper.isoformat(),
            "identity": identity, "terminal": "terminal64.exe", "destination": str(tmp_path),
            "chunk_minutes": 5, "kinds": ["m1"]}
    request = {"action": "capture", "approval": PROBE_ACK, "approved_plan": plan,
               "server": "XM-Demo", "symbol": "GOLD", "terminal": "terminal64.exe",
               "identity": identity, "stage": str(tmp_path / "raw" / (key + ".csv.part")),
               "kind": "m1", "start": lower.isoformat(), "end": upper.isoformat()}
    mt.capture_authorized(request)
    key, value = {
        "server": ("server", "different"), "symbol": ("symbol", "different"),
        "terminal": ("terminal", "different.exe"), "destination": ("stage", str(tmp_path / "orphan")),
        "window": ("end", mt.TARGET_END.isoformat()), "product": ("kind", "tick"),
    }[field]
    request[key] = value
    monkeypatch.setattr(mt.importlib, "import_module", lambda *_: pytest.fail("Reached SDK"))
    assert mt.worker(request)["status"] == "AUTHORIZATION_REQUIRED"
