import hashlib
import zipfile

import pytest
import yaml

from test_pipeline import settings
from xauusd.data_pipeline.calendar import Calendar
from xauusd.data_pipeline.cli import Run, main
from xauusd.data_pipeline.ingest import RawStore
from xauusd.data_pipeline.schema import utc
from xauusd.data_pipeline.storage import read_json, read_table


@pytest.mark.parametrize(("middle", "last", "cross_day", "conflict"), [
    pytest.param("20211105 185900", "2000", False, False, id="QA-SQ-02"),
    pytest.param("20261105 190000", "2001", True, True, id="QA-SQ-03"),
    pytest.param("20261105 190000", "2000", True, False, id="identical-across-days"),
])
def test_histdata_m1_duplicate_quarantine(tmp_path, middle, last, cross_day, conflict):
    day = middle[:8]
    start = utc(f"{day[:4]}-11-05T23:57:00Z")
    end = utc(f"{day[:4]}-11-06T00:02:00Z")
    target = utc(f"{day[:4]}-11-05T23:58:00Z") if not cross_day else utc(
        f"{day[:4]}-11-05T23:59:00Z")
    first = f"{day} {'185900' if cross_day else '185800'}"
    rows = [(f"{day} 185700", "2000"), (first, "2000"), (middle, "2000"),
            (first, last), (f"{day} 190100", "2000")]
    source = tmp_path / "fixture.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr(f"DAT_ASCII_XAUUSD_M1_{day[:6]}.csv", "".join(
            f"{stamp};{price};{price};{price};{price};0\n" for stamp, price in rows))

    cfg = settings()
    cfg["providers"]["histdata"]["full_ingestion_qualified"] = True
    cfg["calendar"] = [dict(cfg["calendar"][0], provider="histdata", start=start.isoformat(),
                            end=end.isoformat())]
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(cfg))
    root = tmp_path / "data"
    partition = f"{day[:4]}-11"
    common = ["--provider", "histdata", "--kind", "m1", "--layout", "monthly", "--offline",
              "--data-root", str(root), "--config", str(config_path), "--start", start.isoformat(),
              "--end", end.isoformat(), "--timeframe", "1"]
    assert main(["ingest", *common, "--input", str(source), "--partition", partition,
                 "--expected-sha256", hashlib.sha256(source.read_bytes()).hexdigest()]) == 0
    assert main(["normalize", *common]) == int(cross_day)
    validation_status = main(["validate", *common])
    assert main(["aggregate", *common]) == 0
    assert main(["verify", *common]) == 0
    assert main(["export", *common]) == 1

    store = RawStore(root, "histdata", "XAUUSD", "m1", cfg, Calendar("histdata", cfg["calendar"]),
                     "monthly")
    run = Run(store, start, end, cfg, list(store.inventory([partition])))
    validated = run.load("validated")
    assert all(row["timestamp_utc"] != target for entry in validated["files"]
               for row in read_table(root, entry).to_pylist())
    assert validated["counts"].get("conflicts", 0) == int(conflict)
    assert validation_status == 1
    assert validated["counts"]["duplicates"] == 1
    assert validated["counts"]["quarantine"] == 2
    assert sum(entry["rows"] for entry in validated["files"]) == 3
    normalized = run.load("normalized")
    assert sum(entry["rows"] for entry in normalized["files"]) == 5
    assert normalized["counts"].get("invalid", 0) == 0
    assert normalized["counts"].get("m1_rows_out_of_order_across_utc_days", 0) == int(cross_day)
    issues = read_json(run.base("quarantine") / "validate" / f"{day[:4]}-11-05.json")
    assert [row["source_sequence"] for row in issues] == [1, 3]
    assert all("unsorted_timestamp" in row["quality_flags"] for row in issues)
    assert all(("conflicting_duplicate" in row["quality_flags"]) == conflict for row in issues)
    assert all(("unsorted_timestamp_across_utc_days" in row["quality_flags"]) == cross_day
               for row in issues)
    assert all(row["bar_start_utc"] != target for entry in run.load("processed")["files"]
               if entry["timeframe"] == 1 for row in read_table(root, entry).to_pylist())
    quality = read_json(run.base("reports") / "quality.json")
    assert quality["invalid_record_count"] == 2
    assert quality["conflicting_duplicate_count"] == int(conflict)
    assert quality["acceptance_verdict"] == "REJECTED"
    assert not (run.base("exports") / "M1.csv").exists()
