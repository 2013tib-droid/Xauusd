"""Metadata-only mutation tests. CI additionally checks the single #141 file."""
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from xauusd.research.config import EXPERIMENTS, TIMEFRAMES, load_config
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest, ExecutionConfig
from xauusd.riset.handoff import matriks, protocol, verify

SHA = "a" * 40


@pytest.fixture
def report():
    doc, matrix = matriks.muat()
    cells = matriks.evaluasi(doc, lambda gate: (False, "fixture"))
    config = protocol.load_config()
    cfg = load_config()
    execution = ExecutionConfig(10000.0, **config["execution"])
    candidates = [Candidate.freeze(f"{s}-M{tf}", s, tf, cfg, execution, source_sha=SHA)
                  for s in EXPERIMENTS for tf in TIMEFRAMES]
    manifest = CandidateManifest.freeze(candidates, source_sha=SHA).as_dict()
    evidence = {"R4-HOLDOUT": {"denied": "FINAL_HOLDOUT_LOCKED"},
                "R2": {**{k: config[k] for k in ("selection", "acceptance", "statistics", "walk_forward")},
                       "manifest": manifest,
                       "parameter_space": {"candidate_ids": [c["candidate_id"] for c in manifest["candidates"]]}}}
    for tf in ("M5", "M15"):
        evidence["R0-"+tf] = {"count": 1}
        evidence["R1-"+tf] = {"units_sha256": ("f" if tf == "M5" else "e") * 64}
    for key in (c["id"] for c in cells if c["id"].startswith("R3-")):
        evidence[key] = {name: {"spec": {"qualified": False, "source": "SYNTHETIC "+name+" fixture"}}
                         for name in (["standard", "micro"] if key == "R3-100" else ["standard"])}
    return dict(label="SYNTHETIC", historical_execution="BLOCKED", git_head=SHA,
                matrix_sha256=matrix, account_plan=doc["akun"], pins=doc["pin"], cells=cells,
                root_blockers=matriks.akar_per_sel(cells), development={
                    "qualified": False, "partition": "development",
                    "M5": evidence["R0-M5"], "M15": evidence["R0-M15"]},
                account_fixture=dict(independent_of_R2=True, bootstrap="NOT RUN", sha256="c"*64),
                evidence=evidence, digest=protocol.digest(evidence))


def check(path, raw, expected=SHA):
    path.write_bytes(raw)
    return verify(path, expected_sha=expected, expected_file_sha256=sha256(raw).hexdigest())


def test_integrity(tmp_path, report):
    path = tmp_path / "report"
    raw = json.dumps(report).encode()
    result = check(path, raw)
    assert result["status"] == "SYNTHETIC_INTEGRITY_VERIFIED"
    assert not any(result[k] for k in ("qualified", "authorized", "authenticity_verified"))
    with pytest.raises(ValueError):
        check(path, raw, "b"*40)
    path.write_bytes(raw+b" ")
    with pytest.raises(ValueError):
        verify(path, expected_sha=SHA, expected_file_sha256=result["file_sha256"])
    for field in (b'"label":"SYNTHETIC"', b'"x":NaN', b'"x":Infinity', b'"x":1e999'):
        with pytest.raises(ValueError):
            check(path, b"{"+field+b","+raw[1:])


@pytest.mark.parametrize("keys,value", [
    (("label",), "HISTORICAL"), (("historical_execution",), "READY"),
    (("development", "qualified"), True),
    (("evidence", "R1-M15", "units_sha256"), "f"*64),
    (("authorized",), True), (("digest",), "a"*64), (("cells", 0, "status"), "READY"),
    (("cells", 0, "id"), "R4-HOLDOUT"), (("evidence", "R4-HOLDOUT", "denied"), "OPEN"),
    (("evidence", "R2", "manifest", "source_sha"), "b"*40),
    (("evidence", "R2", "manifest", "candidates", 0, "source_sha"), "b"*40),
    (("evidence", "R3-100", "micro", "spec", "qualified"), True),
])
def test_reject(tmp_path, report, keys, value):
    target = report
    for key in keys[:-1]:
        target = target[key]
    target[keys[-1]] = value
    if keys[0] == "evidence":
        report["digest"] = protocol.digest(report["evidence"])
    with pytest.raises(ValueError):
        check(tmp_path / "report", json.dumps(report).encode())


if "PAKET_C_JSON" in os.environ:
    def test_existing_ci_report():
        path = Path(os.environ["PAKET_C_JSON"])
        result = verify(path, expected_sha=os.environ["GITHUB_SHA"],
                        expected_file_sha256=sha256(path.read_bytes()).hexdigest())
        print(json.dumps(result, sort_keys=True))
        assert result["blocked_cells"] == 11
