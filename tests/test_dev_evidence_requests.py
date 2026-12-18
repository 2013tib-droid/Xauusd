"""PVA-01 requests contain no observations or admission decisions."""
import json

import pytest

from scripts.dev_coverage_plan import main
from scripts.mt5_history_export import DEV_START, DEV_END

SHA = "a" * 64
FIRST = "20200101T0000Z_20200102T0000Z_m1"


def generate(tmp_path, capsys, **fields):
    doc = {"schema": 1, "identity": {"symbol": "fixture"}, "revision": "fixture",
           "artifacts": {SHA: "missing.txt"}, **fields}
    path = tmp_path / "metadata.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    code = main(["--evidence-metadata", str(path), "--chunk-minutes", "1440",
                 "--kinds", "m1", "tick", "--request-template"])
    out = capsys.readouterr().out
    if code == 2:
        assert not out
        return None
    result = json.loads(out)
    assert code == (3 if result["status"] == "METADATA_GAPS" else 0)
    assert result["qualified"] is result["authorization_granted"] is False
    template = result["request_template"]
    assert template["purpose"] == "PVA-01_REQUEST_ONLY" and "schema" not in template
    rows = template["requests"]
    assert len(rows) == len(set(result["missing_clock"] + result["missing_coverage"]))
    return rows


def test_clock_only_and_combined(tmp_path, capsys):
    rows = generate(tmp_path, capsys, coverage={
        FIRST: {"row_count": 1, "sha256": "b"*64, "evidence": SHA}})
    assert len(rows) == 2192 and rows[0]["key"] == FIRST
    assert "clock" in rows[0] and "independent_coverage" not in rows[0]
    assert rows[1]["kind"] == "tick" and rows[-1]["end"] == DEV_END.isoformat()
    for field in ("independent_coverage", "alternative_dated_closure", "clock", "review"):
        assert set(rows[1][field].values()) == {None}


def test_coverage_only_and_closure(tmp_path, capsys):
    middle = "2020-06-01T00:00:00+00:00"
    clock = [dict(start=a, end=b, evidence=SHA, season=season,
                  source_offset_minutes=0, request_offset_minutes=0)
             for a, b, season in [(DEV_START.isoformat(), middle, "winter"),
                                  (middle, DEV_END.isoformat(), "summer")]]
    rows = generate(tmp_path, capsys, clock=clock, closures=[
        dict(start=DEV_START.isoformat(), end=middle, evidence=SHA)])
    assert rows[0]["start"] == middle
    assert all("clock" not in r and "independent_coverage" in r for r in rows)


@pytest.mark.parametrize("complete", [True, False])
def test_no_requests_or_reject(tmp_path, capsys, complete):
    end = DEV_END.isoformat() if complete else "2023-01-02T00:00:00Z"
    rows = generate(tmp_path, capsys, closures=[
        dict(start=DEV_START.isoformat(), end=end, evidence=SHA)])
    assert rows == ([] if complete else None)
