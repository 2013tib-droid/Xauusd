"""Synthetic and mocked tests. No terminal, broker login or provider requests."""

import ast
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import mt5_history_export as mt5
from scripts.windows.jforex_fixture import desktop_commit, desktop_scope
from scripts.windows import winprep as w
from scripts.windows.inventory import fingerprint, inventory, observed


def test_private_paths_with_spaces_and_unicode(tmp_path):
    path = tmp_path / "Private Data Ω 漢"
    path.mkdir()
    assert w.storage(path, 0)[0] == path.resolve()
    for name in ("../escape", "NUL", "C:escape", "bad/path"):
        with pytest.raises(ValueError):
            w.child(path, name)
    with pytest.raises(ValueError):
        w.storage(path / "missing", 0)


def test_space_reserve(tmp_path, monkeypatch):
    monkeypatch.setattr(w.shutil, "disk_usage", lambda path: SimpleNamespace(free=0))
    with pytest.raises(ValueError, match="Insufficient"):
        w.storage(tmp_path)


def test_missing_software(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="terminal64"):
        w.terminal(tmp_path / "missing")
    with pytest.raises(ValueError, match="official JForex"):
        w.jforex_prerequisites(SimpleNamespace(jforex=None, api_jar=None))
    monkeypatch.setattr(w.importlib, "import_module", lambda name: None)
    with pytest.raises(ValueError, match="MetaTrader5=="):
        w.xm_dependencies()


@pytest.mark.parametrize("provider,source", [("XM", "mt5"), ("JForex", "jforex")])
def test_preflight_routes_only_to_selected_provider(provider, source, tmp_path, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(w, "terminal", lambda explicit: tmp_path / "terminal64.exe")
    monkeypatch.setattr(w, "xm_dependencies", lambda: calls.append("mt5"))
    def jforex(args):
        calls.append("jforex")
        return {"api_version": w.API_VERSION}
    monkeypatch.setattr(w, "jforex_prerequisites", jforex)
    monkeypatch.setattr(w, "repository", lambda provider: {"repository_sha": "a" * 40})
    assert w.preflight(SimpleNamespace(provider=provider, terminal=None, check_network=False), tmp_path, w.GIB) == 0
    assert calls == [source]
    assert "PREPARATION_OK" in capsys.readouterr().out


def test_full_authorization_before_broker_access(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "xm_dependencies", lambda: pytest.fail("broker setup reached"))
    args = SimpleNamespace(stage="Full", authorize_full=None, window=None)
    with pytest.raises(ValueError, match="requires explicit"):
        w.xm(args, tmp_path)
    args.authorize_full = w.APPROVAL
    with pytest.raises(ValueError, match="Mixed history"):
        w.plans(args)
    assert len(w.plans(SimpleNamespace(stage="Pilot", authorize_full=None, window=None))) == 2


@pytest.mark.parametrize("state", ["AUTH_FAILURE", "AMBIGUOUS", "LIVE"])
def test_broker_refusals(state, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(w, "xm_dependencies", lambda: None)
    monkeypatch.setattr(w, "terminal", lambda terminal: "fake terminal")
    meta = {"account_environment": "live" if state == "LIVE" else "demo",
            "gold_candidates": ["GOLD", "GOLDmicro"], "login": 1122334455, "password": "mock-secret"}

    def worker(message, timeout):
        assert message["action"] == "preflight"
        return {"status": "AUTH_FAILURE" if state == "AUTH_FAILURE" else "READY", "preflight": meta}

    monkeypatch.setattr(mt5, "call_worker", worker)
    args = SimpleNamespace(stage="Probe", authorize_full=None, window=None, terminal=None,
                           server="XM-Demo", symbol=None)
    if state == "LIVE":
        with pytest.raises(ValueError, match="demo session"):
            w.xm(args, tmp_path)
    else:
        assert w.xm(args, tmp_path) == 2
    output = capsys.readouterr().out
    assert "1122334455" not in output and "mock-secret" not in output
    if state == "AMBIGUOUS":
        assert "SELECT_EXPLICIT_SYMBOL" in output and "GOLDmicro" in output


def test_raw_integrity_and_invalid_manifest(tmp_path):
    path = tmp_path / "fake.csv"
    path.write_text("test", encoding="ascii")
    fingerprint(path, mt5.sha256(path), path.stat().st_size)
    with pytest.raises(ValueError, match="checksum"):
        fingerprint(path, "a" * 64)
    (tmp_path / "plan.json").write_text('{"schema":42}', encoding="ascii")
    with pytest.raises(ValueError, match="Invalid MT5"):
        inventory(tmp_path, "mt5")


def test_empty_partial_and_interrupted_resume(tmp_path):
    start, end = w.bounds("2020-03-09", probe=True)
    plan = {"schema": 2, "action": "acquire", "start": start.isoformat(), "end": end.isoformat(),
            "chunk_minutes": 60, "kinds": ["m1"], "identity": {}, "evidence": {}}
    rows = np.array([(mt5.epoch_ms(start) // 1000, 2000, 2010, 1990, 2005, 1, 1, 0)],
                    dtype=[(name, "i8") for name in (
                        "time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume")])

    def partial(request, timeout):
        return mt5.save_rows(rows, "m1", start, end, Path(request["stage"]))

    calls = []

    def empty_then_stop(request, timeout):
        calls.append(request["start"])
        if len(calls) == 1:
            return mt5.save_rows(rows[:0], "m1", start, end, Path(request["stage"]))
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        mt5.acquire(tmp_path, plan, {}, 60, 2, False, {}, runner=empty_then_stop)
    windows, files = inventory(tmp_path, "mt5")
    assert windows[0]["coverage_status"] == "EMPTY_UNCLASSIFIED" and not files
    for _ in range(2):
        mt5.acquire(tmp_path, plan, {}, 60, 2, True, {}, runner=partial)
        windows, files = inventory(tmp_path, "mt5")
        assert len(files) == 1
        assert windows[0]["diagnostics"]["minutes_without_observations"] == 4
        assert windows[0]["coverage_status"] == "CLOCK_UNVERIFIED"


def test_jforex_orphan_refuses_resume(tmp_path):
    lower, upper = 1577887200000, 1577890800000
    uuid = "a9da441d-a1b4-483d-a953-130eb9acfecd"
    session = tmp_path / "session.txt"
    session.write_text(f"schema=2\nsource=Dukascopy/JForex\ninstrument=XAU/USD\nenvironment=DEMO\nsession_id={uuid}\n")
    (tmp_path / "request.txt").write_text(
        f"schema=2\nsource=JForex\nsymbol=XAU/USD\nstart={mt5.utc_iso(lower)}\nend_exclusive={mt5.utc_iso(upper)}\n"
        f"chunk_ms=3600000\nsession_id={uuid}\nsession_sha256={mt5.sha256(session)}\n")
    (tmp_path / f"{lower}_{upper}.csv").write_text("orphan")
    with pytest.raises(ValueError, match="orphan raw"):
        inventory(tmp_path, "jforex")


def test_observation_diagnostics(tmp_path):
    path = tmp_path / "fixture.csv"
    path.write_text("epoch_ms,bid,ask\n0,100,101\n0,100,101\n60000,110,109\n", encoding="ascii")
    stats, first, last = observed(path, "epoch_ms", "tick", 0, 180000, False)
    assert (first, last) == (0, 60000)
    for key in ("duplicate_rows", "crossed_quotes", "candidate_price_jumps_over_5pct",
                "minutes_without_observations"):
        assert stats[key] == 1


def test_read_only_broker_calls():
    tree = ast.parse(Path(mt5.__file__).read_text(encoding="utf-8"))
    methods = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
               and isinstance(node.value, ast.Name) and node.value.id == "mt5"}
    assert methods <= {"initialize", "terminal_info", "account_info", "version", "__version__",
                       "symbols_get", "symbol_info", "symbol_info_tick", "copy_ticks_range",
                       "copy_rates_range", "COPY_TICKS_ALL", "TIMEFRAME_M1", "last_error", "shutdown"}
    java = (w.REPO / "scripts/JForexHistoryExport.java").read_text(encoding="utf-8")
    assert all(item not in java for item in ("getEngine(", "submitOrder(", "IClient", "setSubscribedInstruments("))


def test_package_projects_evidence_without_raw_or_credentials(tmp_path, monkeypatch):
    from zipfile import ZipFile

    from scripts.windows.inventory import properties

    monkeypatch.setattr(w, "repository", lambda source: {"repository_sha": "a" * 40, "exporter_sha256": "b" * 64})
    source = tmp_path / "jf-20200115"
    monkeypatch.setattr(w, "jforex_prerequisites", lambda args: {})
    options = SimpleNamespace(stage="Pilot", window="2020-01-15", run="jf", resume=False,
                              approve_history=mt5.APPROVALS["Pilot"], authorize_full=None,
                              client_build="4.1.0")
    assert w.jforex(options, tmp_path) == 0
    window, = mt5.read_json(tmp_path / "jf-operation" / "desktop-plan.json")
    source.mkdir()
    start, end = w.bounds("2020-01-15")
    low, high = map(mt5.epoch_ms, (start, end))
    uuid = window["session_id"]
    approval_hash = mt5.sha256(Path(window["approval_file"]))
    session = source / "session.txt"
    session.write_text(f"schema=2\nsource=Dukascopy/JForex\ninstrument=XAU/USD\nenvironment=DEMO\nsession_id={uuid}\n"
                       "client_build=4.1.0\napi_version=2.13.99\npassword=REDACTME\naccount_number=987654321\n")
    (source / "request.txt").write_text(
        f"schema=2\nsource=JForex\nsymbol=XAU/USD\nstart={start.isoformat()}\nend_exclusive={end.isoformat()}\n"
        f"chunk_ms=3600000\nsession_id={uuid}\nsession_sha256={mt5.sha256(session)}\n")
    with (source / "request.txt").open("a") as stream:
        stream.write(f"stage=Pilot\napproval_sha256={approval_hash}\n")
    desktop_scope(source)
    assert properties(session)["password"] == "REDACTME"
    csv = source / f"{low}_{high}.csv"
    csv.write_text(f"epoch_ms,bid,ask,bid_volume,ask_volume\n{low},2000,2001,1,1\n")
    csv.with_suffix(".receipt").write_text(
        f"{low},{high},1,{low},{low},{csv.stat().st_size},{mt5.sha256(csv)},OBSERVED,0,0,0\n")
    csv.with_suffix(".sealed").write_bytes(csv.with_suffix(".receipt").read_bytes())
    desktop_commit(csv)
    args = SimpleNamespace(command="package", source="jforex", input=source.name, destination="qa-test")
    assert w.evidence(args, tmp_path) in (0, 4)
    with ZipFile(tmp_path / "qa-test" / "evidence.zip") as archive:
        assert set(archive.namelist()) == {"manifest.json", "validation.json", "coverage.json",
                                           "execution-log.json", "raw-inventory.json", "SHA256SUMS"}
        assert all(b"REDACTME" not in archive.read(name) and b"987654321" not in archive.read(name)
                   for name in archive.namelist())
    with pytest.raises(ValueError, match="fresh destination"):
        w.evidence(args, tmp_path)
