"""Synthetic identifiers only. No supporting files exist."""
from copy import deepcopy
import json

import pytest

from scripts.dev_coverage_plan import inventory, request_template
from scripts.dev_evidence_response import main, reconcile
from scripts.mt5_history_export import DEV_START, DEV_END

REF = "a" * 64
OBS = dict(row_count=1, evidence=REF, sha256="b" * 64)
PLAN = dict(chunk_minutes=1440, kinds=["m1"])


def inputs():
    start, middle, end = DEV_START.isoformat(), "2020-01-03T00:00:00+00:00", DEV_END.isoformat()
    base = dict(schema=1, identity={"symbol": "synthetic"}, revision="fixture",
                artifacts={REF: "absent.txt"}, coverage={},
                closures=[dict(start=middle, end=end, evidence=REF)])
    sheet = inventory(base, **PLAN)
    sheet["request_template"] = request_template(base, sheet)
    updated = deepcopy(base)
    first, second = sheet["missing_coverage"]
    updated["coverage"] = {first: OBS.copy(), second: OBS.copy()}
    split = "2020-01-02T00:00:00+00:00"
    updated["clock"] = [
        dict(start=a, end=b, season=s, source_offset_minutes=0,
             request_offset_minutes=0, evidence=REF)
        for a, b, s in [(start, split, "winter"), (split, middle, "summer")]]
    return base, sheet, dict(PLAN, metadata=updated)


def test_partial_and_complete():
    base, sheet, reply = inputs()
    first, second = sheet["missing_coverage"]
    result = reconcile(base, sheet, reply)
    assert result["status"] == "METADATA_MAPPED_UNVERIFIED"
    assert result["requests_mapped"] == result["clock_mapped"] == [first, second]
    assert result["independent_review_required"] and result["pva_01"] == "OPEN"
    for flag in ("qualified", "independence_verified", "artifact_content_verified",
                 "authorization_granted", "acquisition_performed"):
        assert result[flag] is False
    del reply["metadata"]["coverage"][second]
    partial = reconcile(base, sheet, reply)
    assert partial["requests_mapped"] == partial["coverage_mapped"] == [first]
    assert partial["missing_coverage"] == [second]
    assert partial["status"] == "METADATA_GAPS"


def test_closure_is_not_clock_evidence():
    base, sheet, reply = inputs()
    doc = reply["metadata"]
    first, second = sheet["missing_clock"]
    entry = doc.pop("clock")[0]
    doc["closures"].append({k: entry[k] for k in ("start", "end", "evidence")})
    with pytest.raises(ValueError, match="Conflicting"):
        reconcile(base, sheet, reply)
    del doc["coverage"][first]
    result = reconcile(base, sheet, reply)
    assert result["closure_mapped"] == [first] and not result["clock_mapped"]
    assert result["missing_clock"] == [second]


@pytest.mark.parametrize("change", [
    lambda r: r.update(chunk_minutes=720),
    lambda r: r.update(kinds=["tick"]),
    lambda r: r["metadata"].update(identity={"symbol": "other"}),
    lambda r: r["metadata"].update(revision="other"),
    lambda r: r["metadata"].update(artifacts={}),
    lambda r: r["metadata"]["coverage"].update({"20230101T0000Z_20230102T0000Z_m1": OBS}),
    lambda r: r["metadata"]["coverage"].update({"20200103T0000Z_20200104T0000Z_m1": OBS}),
    lambda r: r["metadata"]["closures"].clear(),
    lambda r: r["metadata"]["closures"].append(r["metadata"]["closures"][0]),
])
def test_reject(change):
    base, sheet, reply = inputs()
    change(reply)
    with pytest.raises(ValueError):
        reconcile(base, sheet, reply)


def test_unrequested_clock_only_job_and_duplicate_request():
    base, _, reply = inputs()
    base["coverage"] = reply["metadata"]["coverage"].copy()
    sheet = inventory(base, **PLAN)
    sheet["request_template"] = request_template(base, sheet)
    assert not reconcile(base, sheet, reply)["coverage_mapped"]
    rows = sheet["request_template"]["requests"]
    rows.append(rows[0])
    with pytest.raises(ValueError):
        reconcile(base, sheet, reply)


def test_cli(tmp_path, capsys):
    args = []
    for name, value in zip(("baseline", "worksheet", "response"), inputs()):
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps(value), encoding="utf-8")
        args.extend(["--" + name, str(path)])
    assert main(args) == 0
    output = capsys.readouterr().out
    assert main(args) == 0 and capsys.readouterr().out == output
    for extra in ('"metadata":null', '"extra":NaN', '"extra":1e999'):
        path.write_text("{" + extra + "," + json.dumps(value)[1:], encoding="utf-8")
        assert main(args) == 2 and not capsys.readouterr().out
    args[-1] = str(tmp_path / "forbidden.csv")
    assert main(args) == 2 and "Only JSON" in capsys.readouterr().err


def test_partial_closure_rejected():
    base, sheet, reply = inputs()
    doc = reply["metadata"]
    doc["coverage"].clear()
    doc["closures"].append(dict(start=DEV_START.isoformat(),
                                end="2020-01-02T00:01:00Z", evidence=REF))
    with pytest.raises(ValueError, match="exact requested"):
        reconcile(base, sheet, reply)


def test_clock_regression_rejected():
    base, _, reply = inputs()
    first, second = reply["metadata"]["clock"]
    later = dict(second, start=second["end"], end=DEV_END.isoformat())
    base["clock"] = [first, later]
    sheet = inventory(base, **PLAN)
    sheet["request_template"] = request_template(base, sheet)
    reply["metadata"]["clock"] = [first, dict(second, source_offset_minutes=60), later]
    with pytest.raises(ValueError, match="ambiguous"):
        reconcile(base, sheet, reply)
