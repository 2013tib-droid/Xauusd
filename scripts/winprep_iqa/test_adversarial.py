"""Independent, offline acceptance probes against the pinned candidate."""
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace as NS
from zipfile import ZipFile

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts.windows import winprep as w

SESSION = "f26dd7ef-34a0-4e38-8e0f-7a4b1669fcd3"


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


def test_legacy_xm_full_range_reaches_capture_without_token(tmp_path, monkeypatch):
    monkeypatch.setattr(mt, "call_worker", lambda *args: {"status": "READY", "preflight": {}})
    monkeypatch.setattr(mt, "stable_identity", lambda meta: {})
    captured = []

    def capture(root, plan, *args):
        captured.append(plan)
        return {"statuses": {"TIMEOUT": 1}}

    monkeypatch.setattr(mt, "acquire", capture)
    terminal = tmp_path / "terminal64.exe"
    terminal.touch()
    assert mt.main(["acquire", "--terminal", str(terminal), "--server", "XM-Demo",
                    "--symbol", "GOLD", "--output", str(tmp_path / "raw"),
                    "--start", "2020-01-01T00:00:00Z", "--end", "2026-12-01T00:00:00Z"]) == 2
    assert [(p["start"], p["end"]) for p in captured] == [
        (mt.TARGET_START.isoformat(), mt.TARGET_END.isoformat())]


def test_jforex_resume_trusts_extended_desktop_plan(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "jforex_prerequisites", lambda args: {})
    args = NS(stage="Pilot", authorize_full=None, window="2020-01-15", run="trial", resume=False)
    assert w.jforex(args, tmp_path) == 0
    operation = tmp_path / "trial-operation"
    path = operation / "desktop-plan.json"
    config = mt.read_json(path)
    config[0].update(start_utc=mt.TARGET_START.isoformat(), end_exclusive_utc=mt.TARGET_END.isoformat())
    path.write_text(json.dumps(config))
    args.resume = True
    assert w.jforex(args, tmp_path) == 0
    target = tmp_path / config[0]["folder"]
    target.mkdir()
    write_desktop(target, mt.TARGET_START, mt.TARGET_END, config[0]["session_id"])
    assert w.operation_provenance(tmp_path, target, "jforex")["acquisition_times"] == "UNVERIFIED_DESKTOP"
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


def test_interrupted_first_plan_cannot_resume(tmp_path, monkeypatch):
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
              server="XM-Demo", symbol="GOLD", run="trial", ticks=False, evidence=None, resume=False)
    with pytest.raises(KeyboardInterrupt):
        w.xm(args, tmp_path)
    assert (tmp_path / "trial-20200115" / "preflight.json").is_file()
    monkeypatch.setattr(mt, "atomic_json", original)
    args.resume = True
    with pytest.raises(ValueError, match="Uninitialized raw folder"):
        w.xm(args, tmp_path)


def test_missing_prior_snapshot_is_silent(tmp_path):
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
    (tmp_path / old["file"]).unlink()
    assert len(w.inventory(tmp_path, "mt5")[1]) == 1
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


def write_desktop(path, start, end, session=SESSION):
    manifest = path / "session.txt"
    manifest.write_text(f"schema=2\nsource=Dukascopy/JForex\ninstrument=XAU/USD\nenvironment=DEMO\n"
                        f"session_id={session}\nclient_build=4.1.0\napi_version=2.13.99\nprivate=fixture-secret\n")
    (path / "request.txt").write_text(
        f"schema=2\nsource=JForex\nsymbol=XAU/USD\nstart={start.isoformat()}\n"
        f"end_exclusive={end.isoformat()}\nchunk_ms=3600000\nsession_id={session}\n"
        f"session_sha256={mt.sha256(manifest)}\n")


def test_desktop_orphan_refused_by_actual_prepare_resume(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "jforex_prerequisites", lambda args: {})
    args = NS(stage="Pilot", authorize_full=None, window="2020-01-15", run="trial", resume=False)
    assert w.jforex(args, tmp_path) == 0
    window, = mt.read_json(tmp_path / "trial-operation" / "desktop-plan.json")
    source = tmp_path / window["folder"]
    source.mkdir()
    start, end = w.bounds(args.window)
    write_desktop(source, start, end, window["session_id"])
    lo, hi = mt.epoch_ms(start), mt.epoch_ms(end)
    raw = source / f"{lo}_{hi}.csv"
    raw.write_bytes(b"synthetic orphan")
    args.resume = True
    with pytest.raises(ValueError, match="orphan"):
        w.jforex(args, tmp_path)
    assert raw.read_bytes() == b"synthetic orphan"
    with pytest.raises(FileExistsError):
        w.jforex(NS(**(vars(args) | {"resume": False})), tmp_path)


def test_package_checksums_and_unrelated_files(tmp_path):
    start, end = w.bounds("2020-01-15")
    folder = "trial-20200115"
    window = dict(folder=folder, start_utc=start.isoformat(), end_exclusive_utc=end.isoformat())
    operation, _ = w.bind_run(tmp_path, "trial", "jforex", {"stage": "Pilot", "windows": [window]}, False)
    w.write_new(operation / "desktop-plan.json", [window | {"session_id": SESSION}])
    source = tmp_path / folder
    source.mkdir()
    write_desktop(source, start, end)
    (source / "terminal.ini").write_text("private account 4815162342")
    (source / "family.jpg").write_bytes(b"private photograph")
    (source / "partial.csv.part").write_bytes(b"incomplete fixture")
    lo, hi = mt.epoch_ms(start), mt.epoch_ms(end)
    raw = source / f"{lo}_{hi}.csv"
    raw.write_text(f"epoch_ms,bid,ask,bid_volume,ask_volume\n{lo},2000,2001,1,1\n")
    raw.with_suffix(".receipt").write_text(f"{lo},{hi},1,{lo},{lo},{raw.stat().st_size},{mt.sha256(raw)},OBSERVED,0,0,0\n")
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


def test_duplicate_evidence_ids_are_collapsed(tmp_path):
    doc = tmp_path / "evidence.json"
    a = tmp_path / "a.txt"
    a.write_text("synthetic")
    digest = mt.sha256(a)
    doc.write_text('{"schema":1,"identity":{},"revision":"r1","artifacts":{'
                   f'"{digest}":"missing.txt","{digest}":"a.txt"' + "}}")
    assert mt.load_evidence(doc, {})["artifacts"] == {digest: "a.txt"}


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
