"""Synthetic metadata only; no provider, market data or supporting artifacts."""
from copy import deepcopy
from datetime import timedelta
import json

import pytest

from scripts.dev_coverage_plan import inventory, main
from scripts.mt5_history_export import DEV_START, DEV_END, jobs

SHA = "a" * 64
PLAN = {"action": "acquire", "start": DEV_START.isoformat(), "end": DEV_END.isoformat(),
        "chunk_minutes": 1440, "kinds": ["m1"]}
KEYS = list(jobs(PLAN))
EVIDENCE = {"schema": 1, "identity": {"symbol": "fixture"}, "revision": "fixture",
            "artifacts": {SHA: "nonexistent-fixture.txt"}, "coverage": {}, "clock": [], "closures": []}


def full_inventory(doc):
    return inventory(doc, chunk_minutes=1440, kinds=["m1"])


def test_exact_jobs_and_missing_metadata():
    r = full_inventory(deepcopy(EVIDENCE))
    keys = [row[0] for row in KEYS]
    assert r["jobs"] == 1096 and r["missing_coverage"] == r["missing_clock"] == keys
    assert keys[0] == "20200101T0000Z_20200102T0000Z_m1"
    assert keys[-1] == "20221231T0000Z_20230101T0000Z_m1"
    assert not r["qualified"] and not r["authorization_granted"]


def test_metadata_mapped_is_not_qualified():
    doc = deepcopy(EVIDENCE)
    start, middle = DEV_START, DEV_START + timedelta(days=180)
    doc["clock"] = [
        {"start": start.isoformat(), "end": middle.isoformat(), "season": "winter",
         "source_offset_minutes": 0, "request_offset_minutes": 0, "evidence": SHA},
        {"start": middle.isoformat(), "end": DEV_END.isoformat(), "season": "summer",
         "source_offset_minutes": 0, "request_offset_minutes": 0, "evidence": SHA},
    ]
    key, _, start, end = KEYS[0]
    doc["closures"] = [{"start": start.isoformat(), "end": end.isoformat(), "evidence": SHA}]
    doc["coverage"] = {job[0]: {"row_count": 1, "sha256": "b" * 64, "evidence": SHA}
                       for job in KEYS[1:]}
    r = full_inventory(doc)
    assert r["status"] == "METADATA_MAPPED_UNVERIFIED" and r["coverage_metadata_present"] == 1095
    assert r["dated_closure_metadata"] == 1 and not r["missing_clock"] and not r["missing_coverage"]
    for flag in ("artifact_content_verified", "independence_verified", "qualified",
                 "acquisition_performed", "authorization_granted"):
        assert r[flag] is False
    doc["coverage"][key] = {"row_count": 1, "sha256": SHA, "evidence": SHA}
    with pytest.raises(ValueError, match="Conflicting closure"):
        full_inventory(doc)


@pytest.mark.parametrize("bad", [
    {"20230101T0000Z_20230102T0000Z_m1": {"row_count": 1, "sha256": SHA, "evidence": SHA}},
    {KEYS[0][0]: {"row_count": True, "sha256": SHA, "evidence": SHA}},
    {KEYS[0][0]: {"row_count": 0, "sha256": SHA, "evidence": SHA}},
    {KEYS[0][0]: {"row_count": 1, "sha256": "bad", "evidence": SHA}},
    {KEYS[0][0]: {"row_count": 1, "sha256": SHA, "evidence": "unknown"}},
])
def test_invalid_coverage_rejected(bad):
    doc = deepcopy(EVIDENCE)
    doc["coverage"] = bad
    with pytest.raises(ValueError):
        full_inventory(doc)


@pytest.mark.parametrize("width,kinds", [(59, ["m1"]), (1441, ["tick"]),
                                        (True, ["m1"]), (60, ["m1", "m1"])])
def test_invalid_jobs_rejected(width, kinds):
    with pytest.raises(ValueError):
        inventory(EVIDENCE, chunk_minutes=width, kinds=kinds)


def test_mixed_interval_rejected():
    doc = deepcopy(EVIDENCE)
    doc["closures"] = [{"start": DEV_START.isoformat(),
                        "end": (DEV_END + timedelta(minutes=1)).isoformat(), "evidence": SHA}]
    with pytest.raises(ValueError, match="outside Dev"):
        full_inventory(doc)


def test_cli_reports_gaps_and_rejects_duplicate_json(tmp_path, capsys):
    p = tmp_path / "fixture.json"
    p.write_text(json.dumps(EVIDENCE), encoding="utf-8")
    args = ["--evidence-metadata", str(p), "--chunk-minutes", "1440", "--kinds", "m1"]
    assert main(args) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "METADATA_GAPS"
    p.write_text('{"schema":1,"schema":1}', encoding="utf-8")
    assert main(args) == 2
    assert "Duplicate evidence" in capsys.readouterr().err
