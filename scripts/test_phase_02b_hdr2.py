"""Synthetic engineering tests. No broker connection or licensed data is used."""

import ast
import csv
from datetime import UTC, datetime, timedelta
import importlib
from pathlib import Path
import subprocess
from types import SimpleNamespace

import numpy as np
import pytest

from scripts import mt5_history_export as export
from scripts.validate_broker_history import validate

START = datetime(2026, 11, 30, 14, tzinfo=UTC)
END = START + timedelta(minutes=10)
TICK_FIELDS = [("time", "i8"), ("bid", "f8"), ("ask", "f8"), ("last", "f8"),
               ("volume", "i8"), ("time_msc", "i8"), ("flags", "i8"), ("volume_real", "f8")]
CHART_FIELDS = [(field, "i8" if field not in {"open", "high", "low", "close"} else "f8")
                for field in ("time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume")]


def tick(at_ms, bid=2000, ask=2000.25):
    return at_ms // 1000, bid, ask, 0, 0, at_ms, 6, 0


class Terminal:
    COPY_TICKS_ALL = 0
    TIMEFRAME_M1 = 1
    __version__ = "fixture"

    def __init__(self):
        self.connected = True
        self.rows = np.array([tick(export.epoch_ms(START))], dtype=TICK_FIELDS)
        self.closed = False

    def initialize(self, path, timeout):
        return True

    def terminal_info(self):
        return SimpleNamespace(connected=self.connected, maxbars=10000, build=5000)

    def account_info(self):
        return SimpleNamespace(server="XM-fixture", company="XM", trade_mode=0, login=987654321)

    def symbol_info(self, name):
        if name != "GOLD.test":
            return None
        return SimpleNamespace(name=name, visible=True, custom=False, currency_base="XAU",
                               currency_profit="USD", digits=2, point=0.01, chart_mode=0,
                               trade_contract_size=100, trade_calc_mode=2, start_time=0, expiration_time=0)

    def version(self):
        return [500, 5000, "fixture"]

    def copy_ticks_range(self, *args):
        return self.rows

    def last_error(self):
        return -4, "fixture text must never be published"

    def shutdown(self):
        self.closed = True


@pytest.fixture
def terminal(monkeypatch):
    mt5 = Terminal()
    monkeypatch.setattr(export.sys, "platform", "win32")
    monkeypatch.setattr(export.importlib, "import_module", lambda _: mt5)
    return mt5


def request(action="preflight", **overrides):
    return {"action": action, "terminal": "terminal64.exe", "server": "XM-fixture",
            "symbol": "GOLD.test", **overrides}


def test_unavailable(terminal, monkeypatch):
    def missing(_):
        raise ModuleNotFoundError
    monkeypatch.setattr(importlib, "import_module", missing)
    assert export.worker(request())["status"] == "MT5_UNAVAILABLE"


@pytest.mark.parametrize("case,expected", [
    ({"connected": False}, "DISCONNECTED"),
    ({"symbol": "wrong"}, "INVALID_SYMBOL"),
    ({"rows": np.array([], dtype=TICK_FIELDS)}, "EMPTY_UNCLASSIFIED"),
    ({"rows": None}, "SDK_NO_HISTORY"),
    ({"rows": RuntimeError("private SDK error")}, "SDK_EXCEPTION"),
])
def test_worker_keeps_statuses_distinct(terminal, tmp_path, monkeypatch, case, expected):
    start = datetime(2020, 3, 9, 14, tzinfo=UTC)
    end = start + timedelta(minutes=10)
    if "connected" in case:
        terminal.connected = case["connected"]
    if isinstance(case.get("rows"), RuntimeError):
        def broken(*_):
            raise case["rows"]
        monkeypatch.setattr(terminal, "copy_ticks_range", broken)
    elif "rows" in case:
        terminal.rows = case["rows"]
    preflight = export.worker(request())
    if preflight["status"] == "READY":
        approved_identity = export.stable_identity(preflight["preflight"])
        approved_identity["symbol"] = case.get("symbol", "GOLD.test")
        stage = tmp_path / "raw" / f"{start:%Y%m%dT%H%MZ}_{end:%Y%m%dT%H%MZ}_tick.csv.part"
        stage.parent.mkdir()
        response = export.worker(request(
            "capture", kind="tick", start=start.isoformat(), end=end.isoformat(),
            identity=approved_identity, stage=str(stage),
            symbol=case.get("symbol", "GOLD.test"), approval=export.APPROVALS["Pilot"],
            approved_plan={"stage": "Pilot", "start": start.isoformat(),
                           "end": (start + timedelta(hours=1)).isoformat(), "kinds": ["tick"],
                           "identity": approved_identity, "chunk_minutes": 10,
                           "terminal": "terminal64.exe", "destination": str(tmp_path)},
        ))
        assert "987654321" not in str(preflight)
    else:
        response = preflight
    assert response["status"] == expected
    assert "private SDK error" not in str(response)
    assert terminal.closed


def test_hard_timeout(monkeypatch):
    def hung_worker(*_, timeout, **kwargs):
        assert kwargs["capture_output"] and timeout == 5
        raise subprocess.TimeoutExpired("worker", timeout)
    monkeypatch.setattr(export.subprocess, "run", hung_worker)
    assert export.call_worker(request(), 5) == {"status": "TIMEOUT"}


def plan(kinds=("tick",)):
    meta, _ = export.preflight(Terminal(), "terminal64.exe", "XM-fixture", "GOLD.test")
    return {"schema": export.SCHEMA, "action": "acquire", "kinds": list(kinds),
            "start": START.isoformat(), "end": END.isoformat(), "chunk_minutes": 5,
            "identity": export.stable_identity(meta), "evidence": fixture_clock()}


META = {"chart_price_basis_reported": "bid"}


def fixture_clock():
    return {"clock": [
        {"start": "2026-01-01T00:00:00Z", "end": "2026-07-01T00:00:00Z", "season": "summer",
         "source_offset_minutes": 0, "request_offset_minutes": 0, "evidence": "synthetic"},
        {"start": "2026-07-01T00:00:00Z", "end": "2027-01-01T00:00:00Z", "season": "winter",
         "source_offset_minutes": 0, "request_offset_minutes": 0, "evidence": "synthetic"}]}


def fixture_capture(raw):
    def runner(call, _):
        kind = call["kind"]
        start, end = (datetime.fromisoformat(call[key]) for key in ("start", "end"))
        mapping = call.get("mapping")
        offset = mapping["source_offset_minutes"] * 60_000 if mapping else 0
        lo, hi = export.epoch_ms(start) + offset, export.epoch_ms(end) + offset
        stamps = raw[kind]["time_msc"] if kind == "tick" else raw[kind]["time"] * 1000
        rows = raw[kind][(lo <= stamps) & (stamps <= hi)]
        return export.save_rows(rows, kind, start, end, Path(call["stage"]), mapping)
    return runner


def fixture_coverage(selected, runner, tmp_path):
    evidence = selected["evidence"]
    expected = evidence["coverage"] = {}
    stage = tmp_path / "expected.csv"
    for key, kind, start, end in export.jobs(selected):
        result = runner({"kind": kind, "start": start.isoformat(), "end": end.isoformat(),
                         "mapping": export.clock_for(evidence, start, end), "stage": str(stage)}, 5)
        expected[key] = {"row_count": result["row_count"], "sha256": result["sha256"],
                         "evidence": "independent synthetic fixture"}


def replay(tmp_path, root, bucket, cutoff=None, source="mt5", reference=None):
    return validate(SimpleNamespace(input=root, output=tmp_path / bucket, source=source,
                                    cutoff=cutoff, reference=reference))


def test_interrupt_resume_boundary_repeats_and_fingerprints(tmp_path):
    middle = export.epoch_ms(START + timedelta(minutes=5))
    raw = np.array([tick(middle - 1), tick(middle), tick(middle, bid=2000.1), tick(middle),
                    tick(middle + 1)], dtype=TICK_FIELDS)
    selected = plan()
    root, fresh = tmp_path / "capture", tmp_path / "fresh"
    for folder in (root, fresh):
        folder.mkdir()
    runner = fixture_capture({"tick": raw})
    fixture_coverage(selected, runner, tmp_path)
    calls = []

    def interrupted(call, timeout):
        calls.append(call["start"])
        if len(calls) == 3:
            Path(call["stage"]).write_text("incomplete", encoding="utf-8")
            raise KeyboardInterrupt
        return runner(call, timeout)

    with pytest.raises(KeyboardInterrupt):
        export.acquire(root, selected, {}, 5, 1, False, META, interrupted)
    assert len(list((root / "raw").glob("*.csv"))) == 1
    # Simulate interruption after raw rename and before receipt publication.
    last_job = list(export.jobs(selected))[-1][0]
    export.raw_path(root, last_job).with_suffix(".csv.part").write_text("uncommitted raw", encoding="utf-8")
    observed = export.acquire(root, selected, {}, 5, 1, True, META, runner)
    rebuilt = export.acquire(fresh, selected, {}, 5, 1, False, META, runner)
    assert observed == rebuilt
    assert observed["products"]["tick"]["rows"] == 5
    assert [export.sha256(path) for path in sorted((root / "raw").glob("*.csv"))] == [
        export.sha256(path) for path in sorted((fresh / "raw").glob("*.csv"))]
    result = replay(tmp_path, root, "diagnostics")
    assert result["ticks"]["repeated_timestamp_rows"] == 2
    assert result["ticks"]["exact_repeated_rows"] == 1
    assert result["ticks"]["distinct_payload_timestamp_groups"] == 1
    assert result["missing_ratio"] is None
    assert result["qualification"] == "DIAGNOSTIC_ONLY"
    assert result["diagnostic_checks_ok"]
    final = export.read_json(export.checkpoint(root, last_job))["file"]
    (root / "raw" / final).write_text("corrupt", encoding="utf-8")
    with pytest.raises(ValueError, match="fingerprint"):
        replay(tmp_path, root, "tampered")
    with pytest.raises(ValueError, match="fingerprint"):
        export.acquire(root, selected, {}, 5, 1, True, META, runner)


def test_bounded_retry_and_unknown_empty(tmp_path, monkeypatch):
    selected = plan()
    monkeypatch.setattr(export.time, "sleep", lambda _: None)
    calls = []

    def fixture(call, timeout):
        calls.append(call["stage"])
        return {"status": "EMPTY_UNCLASSIFIED", "row_count": 0}

    result = export.acquire(tmp_path, selected, {}, 5, 2, False, META, fixture)
    assert result["statuses"] == {"EMPTY_UNCLASSIFIED": 2}
    assert len(calls) == 4
    assert result["missing_ratio"] is None
    entry = export.read_json(next((tmp_path / "checkpoints").glob("*.json")))
    assert [item["status"] for item in entry["attempts"]] == ["EMPTY_UNCLASSIFIED"] * 2


def test_replay_prefix_conflicts_and_utc(tmp_path):
    root = tmp_path / "capture"
    selected = plan(("tick", "m1"))
    root.mkdir()
    epoch = export.epoch_ms(START)
    ticks = np.array([tick(epoch + i * 60_000, 2000 + i, 2000.25 + i) for i in range(10)]
                     + [tick(epoch + 9 * 60_000 + 1, 0, 1), tick(epoch + 9 * 60_000 + 2, 4, 3)],
                     dtype=TICK_FIELDS)
    chart = np.array([(epoch // 1000 + i * 60, 2000 + i, 2000 + i, 2000 + i, 2000 + i, 1, 25, 0)
                      for i in range(10)] + [(epoch // 1000 + 9 * 60, 3, 3, 3, 3, 1, 25, 0)],
                     dtype=CHART_FIELDS)
    export.acquire(root, selected, {}, 5, 1, False, META, fixture_capture({"tick": ticks, "m1": chart}))
    full = replay(tmp_path, root, "full")
    assert full["ticks"]["invalid_prices"] == full["ticks"]["crossed_quotes"] == 1
    assert full["chart_m1"]["conflicting_m1_groups"] == 1
    assert full["chart_vs_tick_bid_m1"]["shared"] == 9
    assert full["chart_vs_tick_bid_m1"]["different_ohlc"] == 0
    assert not full["diagnostic_checks_ok"]
    cutoff = START + timedelta(minutes=5)
    prefix = replay(tmp_path, root, "prefix", cutoff, reference=tmp_path / "full")
    assert prefix["cross_source"]["M5"]["shared"] == 1
    for frame in (1, 5, 15):
        relative = Path("derived") / f"m{frame}.csv"
        with (tmp_path / "full" / relative).open() as stream:
            all_rows = list(csv.DictReader(stream))
        with (tmp_path / "prefix" / relative).open() as stream:
            assert list(csv.DictReader(stream)) == [
                row for row in all_rows if datetime.fromisoformat(row["available_at_utc"]) <= cutoff]
    assert export.timestamp("2026-11-30T14:00:00Z").tzinfo == UTC
    with pytest.raises(Exception, match="UTC"):
        export.timestamp("2026-11-30T14:00:00+07:00")


def test_jforex_adapter(tmp_path):
    root = tmp_path / "jforex"
    root.mkdir()
    start, end = export.epoch_ms(START), export.epoch_ms(END)
    session = root / "session.txt"
    session.write_text("schema=2\nsource=Dukascopy/JForex\ninstrument=XAU/USD\nenvironment=DEMO\n"
                       "session_id=synthetic\n", encoding="utf-8")
    (root / "request.txt").write_text(
        f"schema=2\nsource=JForex\nsymbol=XAU/USD\nstart={START.isoformat()}\nend_exclusive={END.isoformat()}\n"
        f"chunk_ms=3600000\nsession_id=synthetic\nsession_sha256={export.sha256(session)}\n", encoding="utf-8")
    raw = root / f"{start:013d}_{end:013d}.csv"
    raw.write_text(f"epoch_ms,bid,ask,bid_volume,ask_volume\n{start},2000,2001,2,3\n", encoding="utf-8")
    raw.with_suffix(".receipt").write_text(
        f"{start},{end},1,{start},{start},{raw.stat().st_size},{export.sha256(raw)},OBSERVED,0,0,0\n",
        encoding="utf-8")
    result = replay(tmp_path, root, "converted", source="jforex")
    assert result["diagnostic_checks_ok"]
    assert result["chart_price_basis"] == "unknown"
    assert (tmp_path / "converted/normalized/ticks.csv").read_text().endswith(",2000,2001,2,3\n")
    receipt = raw.with_suffix(".receipt")
    receipt.write_text(receipt.read_text().replace(",OBSERVED,0,0,0", ",UNEXPECTED_OUT_OF_WINDOW_ROWS,1,2,3"))
    flagged = replay(tmp_path, root, "flagged", source="jforex")
    assert not flagged["diagnostic_checks_ok"]
    assert flagged["ticks"]["history_api_errors"] == 1
    assert flagged["ticks"]["unexpected_excluded_rows"] == 2
    assert flagged["ticks"]["interrupted_attempts"] == 3
    session.write_text(session.read_text().replace("DEMO", "LIVE"))
    with pytest.raises(ValueError, match="session fingerprint"):
        replay(tmp_path, root, "session-tamper", source="jforex")


def test_private_output_and_repository_guard(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    with pytest.raises(ValueError, match="outside Git"):
        export.private_root(tmp_path / "raw")
    leaked = tmp_path / "stage.csv.part"
    leaked.write_text("time,bid,ask\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", leaked.name], check=True)
    guard = Path(__file__).with_name("check_dataset_commit.py").resolve()
    result = subprocess.run([export.sys.executable, str(guard)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode != 0 and leaked.name in result.stderr


def test_sdk_read_only_allowlist():
    tree = ast.parse(Path(export.__file__).read_text(encoding="utf-8"))
    sdk_attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
                      and isinstance(node.value, ast.Name) and node.value.id == "mt5"}
    assert sdk_attributes == {
        "initialize", "account_info", "terminal_info", "symbol_info", "version",
        "symbols_get", "symbol_info_tick", "__version__", "copy_ticks_range", "copy_rates_range",
        "COPY_TICKS_ALL", "TIMEFRAME_M1", "last_error", "shutdown",
    }
    java = Path(__file__).with_name("JForexHistoryExport.java").read_text(encoding="utf-8")
    assert "getHistory().getTicks(" in java
    assert all(api not in java for api in ("getEngine(", "submitOrder(", "getOrders("))


def test_m15_prefix_and_out_of_order_tick_diagnostics(tmp_path):
    root = tmp_path / "capture"
    root.mkdir()
    selected = plan()
    selected["end"] = (START + timedelta(minutes=30)).isoformat()
    epoch = export.epoch_ms(START)
    raw = np.array([tick(epoch + i * 60_000) for i in range(30)] + [tick(epoch + 1)],
                   dtype=TICK_FIELDS)
    export.acquire(root, selected, {}, 5, 1, False, META, fixture_capture({"tick": raw}))
    full = replay(tmp_path, root, "full")
    prefix = replay(tmp_path, root, "prefix", START + timedelta(minutes=15))
    assert full["ticks"]["timestamp_regressions"] == 1
    assert prefix["ticks"]["timestamp_regressions"] == 1
    full_rows = (tmp_path / "full/derived/m15.csv").read_bytes().splitlines()
    prefix_rows = (tmp_path / "prefix/derived/m15.csv").read_bytes().splitlines()
    assert len(full_rows) == 3
    assert prefix_rows == full_rows[:2]
