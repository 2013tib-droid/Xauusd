"""Offline Paket C integrity check. Hashes do not authenticate the producer."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

from xauusd.kualifikasi.manifest import tolak_kunci_ganda
from xauusd.research.phase03c import protocol
from xauusd.research.phase03c.manifest import Candidate, CandidateManifest
from . import matriks


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _validate(report, expected_sha):
    _require(set(report) == set("label historical_execution git_head matrix_sha256 account_plan "
                                "pins cells root_blockers development account_fixture evidence digest".split())
             and report["label"] == "SYNTHETIC" and report["historical_execution"] == "BLOCKED"
             and report["git_head"] == expected_sha, "scope or Git SHA mismatch")
    doc, matrix_hash = matriks.muat()
    _require(report["matrix_sha256"] == matrix_hash and report["pins"] == doc["pin"]
             and report["account_plan"] == doc["akun"], "matrix mismatch")
    ids = {cell["id"] for cell in doc["sel"]}
    cells = report["cells"]
    evidence = report["evidence"]
    _require(len(cells) == len(ids) == 11 and {c["id"] for c in cells} == ids == set(evidence)
             and all(c["status"] == "BLOCKED" and c["kurang"] and isinstance(evidence[c["id"]], dict)
                     and evidence[c["id"]] for c in cells)
             and evidence["R4-HOLDOUT"] == {"denied": "FINAL_HOLDOUT_LOCKED"},
             "blocked matrix or holdout lock missing")
    _require(report["root_blockers"] == matriks.akar_per_sel(cells)
             and report["development"]["qualified"] is False
             and report["development"]["partition"] == "development",
             "invalid blockers or development scope")
    _require(protocol.digest(evidence) == report["digest"], "evidence digest mismatch")
    fixture = report["account_fixture"]
    _require(fixture["independent_of_R2"] is True and fixture["bootstrap"] == "NOT RUN"
             and re.fullmatch("[a-f0-9]{64}", fixture["sha256"]), "invalid fixture")
    for tf in ("M5", "M15"):
        _require(report["development"][tf] == evidence["R0-"+tf]
                 and re.fullmatch("[a-f0-9]{64}", evidence["R1-"+tf]["units_sha256"]),
                 "invalid timeframe source")
    _require(evidence["R1-M5"]["units_sha256"] != evidence["R1-M15"]["units_sha256"],
             "duplicate timeframe source")
    for key in ids:
        if key.startswith("R3-"):
            profiles = evidence[key]
            _require(set(profiles) == ({"standard", "micro"} if key == "R3-100" else {"standard"}),
                     "invalid profiles")
            for name, profile in profiles.items():
                spec = profile["spec"]
                _require(spec["qualified"] is False and spec["source"].startswith("SYNTHETIC "+name+" "),
                         "invalid account source")
    r2 = evidence["R2"]
    manifest = r2["manifest"]
    candidates = tuple(Candidate(**entry) for entry in manifest["candidates"])
    frozen = CandidateManifest(expected_sha, candidates, manifest["manifest_hash"])
    frozen.validate()
    _require(len(candidates) == 10 and frozen.as_dict() == manifest
             and [c.candidate_id for c in candidates] == r2["parameter_space"]["candidate_ids"],
             "candidate source mismatch")
    config = protocol.load_config()
    for key in ("selection", "acceptance", "statistics", "walk_forward"):
        _require(r2[key] == config[key], "protocol mismatch")


def verify(path, *, expected_sha, expected_file_sha256):
    raw = Path(path).read_bytes()
    file_hash = sha256(raw).hexdigest()
    _require(file_hash == expected_file_sha256, "file SHA-256 mismatch")
    _require(isinstance(expected_sha, str) and re.fullmatch("[a-f0-9]{40}", expected_sha),
             "expected full Git SHA")
    try:
        report = json.loads(raw.decode("utf8"), object_pairs_hook=tolak_kunci_ganda)
        # Also rejects NaN, Infinity and float overflow outside evidence.
        json.dumps(report, allow_nan=False)
        _validate(report, expected_sha)
    except (KeyError, TypeError, AttributeError, IndexError, OverflowError, RecursionError) as exc:
        raise ValueError("malformed Paket C report") from exc
    return {"status": "SYNTHETIC_INTEGRITY_VERIFIED", "file_sha256": file_hash,
            "evidence_digest": report["digest"], "git_sha": expected_sha,
            "source_sha": report["evidence"]["R2"]["manifest"]["source_sha"],
            "matrix_sha256": report["matrix_sha256"], "blocked_cells": 11,
            "holdout": "FINAL_HOLDOUT_LOCKED", "historical_execution": "BLOCKED",
            "authorized": False, "qualified": False, "authenticity_verified": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path")
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--expected-file-sha256", required=True)
    try:
        print(json.dumps(verify(**vars(parser.parse_args())), sort_keys=True))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
