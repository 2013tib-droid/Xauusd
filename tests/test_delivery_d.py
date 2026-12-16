"""Synthetic only. No terminal, market files or historical execution."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import subprocess

import numpy as np
import pytest

from scripts import mt5_history_export as mt
from scripts.test_phase_02b_hdr2 import Terminal, TICK_FIELDS, request, tick
from xauusd.kualifikasi.bar import Bar
from xauusd.riset import matriks, masukan, sintetis
from xauusd.riset.normalisasi import normalisasi_dev
from xauusd.smallcap.spec import BrokerSpec

A, B = mt.DEV_START, mt.DEV_END
MS = timedelta(milliseconds=1)


@pytest.mark.parametrize("crlf", ["true", "false"])
def test_checkout(tmp_path, crlf):
    doc, sha = matriks.muat()
    files = {**doc["pin"], "configs/research_execution_matrix.json": sha}
    git = ["git", "-C", str(matriks.ROOT)]
    subprocess.run([*git, "-c", "core.autocrlf=" + crlf, "checkout-index",
                    "--prefix=" + tmp_path.as_posix() + "/", "--", *files], check=True)
    for name, expected in files.items():
        raw = (tmp_path / name).read_bytes()
        assert raw == subprocess.check_output([*git, "show", ":" + name])
        assert hashlib.sha256(raw).hexdigest() == expected


def test_approval():
    approve = mt.APPROVALS["Dev"]
    mt.authorize_history("Dev", approve, A, B)
    for a, b in [(A - MS, B), (A, B + MS), (A + MS, B), (A, B - MS),
                 (A.astimezone(timezone(timedelta(hours=2))), B)]:
        with pytest.raises(ValueError):
            mt.authorize_history("Dev", approve, a, b)
    with pytest.raises(ValueError):
        mt.authorize_history("Full", mt.APPROVALS["Full"], A, mt.TARGET_END)
    for day in ("2023-03-13", "2026-03-09", "2026-11-30"):
        t = datetime.fromisoformat(day + "T14:00:00Z")
        for stage, minutes in (("Probe", 5), ("Pilot", 60)):
            with pytest.raises(ValueError):
                mt.authorize_history(stage, mt.APPROVALS[stage], t, t + timedelta(minutes=minutes), [day])
    with pytest.raises(ValueError):
        mt.dev_provenance("UNKNOWN", "ref", "UTC")


@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_dev_worker(tmp_path, monkeypatch, delta):
    sdk = Terminal()
    monkeypatch.setattr(mt.sys, "platform", "win32")
    monkeypatch.setattr(mt.importlib, "import_module", lambda _: sdk)
    identity = mt.stable_identity(mt.worker(request())["preflight"])
    lower = B - timedelta(hours=1)
    clock = dict(start=A.isoformat(), end=B.isoformat(), source_offset_minutes=60,
                 request_offset_minutes=0, evidence="synthetic")
    plan = dict(action="acquire", stage="Dev", start=A.isoformat(), end=B.isoformat(),
                chunk_minutes=60, identity=identity, kinds=["tick"], terminal="terminal64.exe",
                destination=str(tmp_path), evidence={"clock": [clock]},
                provenance=mt.dev_provenance("fixture", "fixture", "UTC+1"))
    path = tmp_path / "raw" / "20221231T2300Z_20230101T0000Z_tick.csv.part"
    path.parent.mkdir()
    req = request("capture", approved_plan=plan, identity=identity, kind="tick",
                  stage=str(path), approval=mt.APPROVALS["Dev"], mapping=clock,
                  start=lower.isoformat(), end=B.isoformat())
    def copy(symbol, start, end, flags):
        assert end == mt.epoch_ms(B) // 1000 - 1
        return np.array([tick(mt.epoch_ms(B) + 3600000 + delta)], dtype=TICK_FIELDS)
    sdk.copy_ticks_range = copy
    for override in (dict(mapping=None), dict(end=(B + MS).isoformat()), dict(approval="wrong")):
        assert mt.worker({**req, **override})["status"] == "AUTHORIZATION_REQUIRED"
    result = mt.worker(req)
    if delta < 0:
        assert result["row_count"] == 1 and result["sha256"] == mt.sha256(path)
    else:
        assert result["status"] == "DEV_BOUNDARY_VIOLATION" and not path.exists()


def test_normalisation():
    t = datetime(2022, 3, 9, 14, tzinfo=UTC)
    end = t + timedelta(minutes=15)
    bars = [Bar(t + timedelta(minutes=i), *map(Decimal, [10, 12, 9, 11])) for i in range(15)]
    frames, m = normalisasi_dev(bars, t, end, m15=bars[:1])
    assert m["M5"]["counts"] == {"LENGKAP": 3} and not m["qualified"]
    assert m["m15_comparison"]["mismatch"] == 0 and frames[15][0].n_m1 == 15
    _, mismatch = normalisasi_dev(bars, t, end, m15=[replace(bars[0], high=Decimal(13))])
    assert mismatch["m15_comparison"]["mismatch"] == 1
    _, partial = normalisasi_dev(bars[1:], t, end)
    assert partial["M5"]["counts"]["PARSIAL"] == partial["missing_m1"] == 1
    _, cut = normalisasi_dev(bars[1:], bars[1].ts, end)
    assert cut["M15"]["counts"] == {"TERPOTONG": 1}
    for bad in (bars[::-1], bars + bars[-1:], bars + [replace(bars[0], ts=B)]):
        with pytest.raises(ValueError):
            normalisasi_dev(bad, t, end)


def test_unknown_and_gate_removal(tmp_path):
    path = matriks.ROOT / "configs/smallcap_profiles/xm_micro_goldmicro.template.json"
    with pytest.raises(ValueError):
        BrokerSpec.load(path)
    doc, sha = matriks.muat()
    next(s for s in doc["sel"] if s["id"] == "R2")["gate"].remove("K:B17")
    assert matriks.validasi(doc)
    assert not matriks.kumpulkan_gate(matriks_sha=sha, artefak=tmp_path)("H:MANDAT")[0]
    with pytest.raises(matriks.MatriksTidakSah):
        sintetis.gladi(tmp_path, timeframe=(5, 5))
    row = dict(timestamp_utc=A, source_sequence=0, bid=10, ask=11)
    for bad in (dict(spread=0), dict(source_sequence=-1), dict(quality_flags=["partial_candle"])):
        with pytest.raises(ValueError):
            masukan.tick_ke_input([{**row, **bad}])


def test_missing_swap(tmp_path):
    import json
    path = tmp_path / "spec.json"
    spec = sintetis.ILLUSTRATIVE_SPEC.to_dict()
    del spec["financing_per_lot_night"]
    path.write_text(json.dumps(spec), encoding="utf-8")
    with pytest.raises(ValueError, match="financing"):
        BrokerSpec.load(path)


def test_dev_refuses_incomplete_mapping_before_initialization(tmp_path):
    plan = dict(stage="Dev", start=A.isoformat(), end=B.isoformat(), terminal="fixture",
                destination=str(tmp_path), action="acquire", chunk_minutes=60, kinds=["m1"],
                evidence={}, provenance=mt.dev_provenance("fixture", "fixture", "UTC"))
    common = dict(terminal="fixture", approval=mt.APPROVALS["Dev"])
    with pytest.raises(ValueError, match="clock"):
        mt.acquire(tmp_path, plan, common, 5, 1, False, {}, runner=pytest.fail)
    assert not list(tmp_path.iterdir())


def test_dev_manifest_and_changed_mandate(tmp_path, monkeypatch):
    # One synthetic chunk exercises the real writer, receipts, and resume guard.
    monkeypatch.setattr(mt, "DEV_END", A + timedelta(hours=1))
    clock = dict(start=A.isoformat(), end=mt.DEV_END.isoformat(), source_offset_minutes=0,
                 request_offset_minutes=0, evidence="fixture")
    plan = dict(stage="Dev", start=A.isoformat(), end=mt.DEV_END.isoformat(), terminal="fixture",
                destination=str(tmp_path), action="acquire", chunk_minutes=60, kinds=["tick"],
                evidence={"clock": [clock]}, identity={}, provenance=mt.dev_provenance("M1", "R1", "UTC"))
    common = dict(terminal="fixture", approval=mt.APPROVALS["Dev"])

    def runner(call, timeout):
        rows = np.array([tick(mt.epoch_ms(A))], dtype=TICK_FIELDS)
        return mt.save_rows(rows, "tick", A, mt.DEV_END, tmp_path / call["stage"], clock, dev=True)

    summary = mt.acquire(tmp_path, plan, common, 5, 1, False, {}, runner=runner)
    assert not summary["qualified"] and summary["plan_sha256"] == mt.plan_digest(plan)
    item, = summary["files"]
    assert item["row_count"] == 1 and mt.sha256(tmp_path / "raw" / item["file"]) == item["sha256"]
    plan["provenance"]["mandate_id"] = "M2"
    with pytest.raises(ValueError, match="Resume"):
        mt.acquire(tmp_path, plan, common, 5, 1, True, {}, runner=pytest.fail)
