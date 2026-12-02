import csv
import hashlib
import lzma
import struct
import subprocess
import zipfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from xauusd.data_pipeline.aggregate import aggregate, aggregate_day
from xauusd.data_pipeline.calendar import Calendar, local_to_utc
from xauusd.data_pipeline.cli import Run, main
from xauusd.data_pipeline.config import DEFAULT, load
from xauusd.data_pipeline.ingest import RateLimiter, RawStore, partitions
from xauusd.data_pipeline.normalize import normalize
from xauusd.data_pipeline.providers import dukascopy, histdata
from xauusd.data_pipeline.report import compare, summarize
from xauusd.data_pipeline.schema import FRAMES, HOUR, MINUTE, price, utc
from xauusd.data_pipeline.storage import read_table, sha256
from xauusd.data_pipeline.validate import asof, clean, validate

START = utc("2024-03-11T00:00:00Z")
END = START + 5 * MINUTE
PROVIDER = "dukascopy"


def calendar_entry(kind="active", start=START, end=END):
    return {"provider": PROVIDER, "instrument": "XAUUSD", "kind": kind, "start": start.isoformat(),
            "end": end.isoformat(), "evidence": "synthetic correctness fixture"}


def settings():
    cfg = load(DEFAULT)
    cfg["providers"][PROVIDER].update(price_divisor=1000, scale_evidence="synthetic integer fixture")
    cfg["calendar"] = [calendar_entry()]
    cfg["download"].update(attempts=2, requests_per_second=1000000)
    return cfg


def store(root, cfg):
    return RawStore(root, PROVIDER, "XAUUSD", "tick", cfg, Calendar(PROVIDER, cfg["calendar"]), "hourly")


def blob(path, records):
    path.write_bytes(lzma.compress(b"".join(struct.pack(">IIIff", *r) for r in records)))
    return path


def quote(minute, sequence=0, bid="2000.0", ask="2000.1"):
    return {"provider": PROVIDER, "instrument": "XAUUSD", "timestamp_utc": START + minute * MINUTE,
            "bid": price(bid), "ask": price(ask), "spread": price(ask) - price(bid),
            "bid_size": None, "ask_size": None, "source_sequence": sequence,
            "raw_file_id": "partition:checksum", "quality_flags": []}


def make_run(root, cfg, start=START, end=END):
    raw = store(root, cfg)
    inventory = list(raw.inventory(partitions(PROVIDER, "tick", start, end)))
    return Run(raw, start, end, cfg, inventory)


def test_binary_decoder_and_scaling(tmp_path):
    raw = blob(tmp_path / "raw.bi5", [(17, 2030125, 2030000, 2.5, 1.25)])
    cfg = settings()["providers"][PROVIDER]
    row, = dukascopy.decode(raw, START, HOUR, cfg)
    assert row == {"timestamp_utc": START.replace(microsecond=17000),
                   "bid": Decimal("2030"), "ask": Decimal("2030.125"),
                   "bid_size": 1.25, "ask_size": 2.5}
    assert dukascopy.hourly_url("XAUUSD", START).endswith("/2024/02/11/00h_ticks.bi5")
    with pytest.raises(ValueError, match="instrument-specific"):
        list(dukascopy.decode(raw, START, HOUR, {**cfg, "price_divisor": None}))


@pytest.mark.parametrize("wall", ["2024-03-10T02:30", "2024-11-03T01:30"])
def test_local_dst_ambiguity(wall):
    with pytest.raises(ValueError, match="ambiguous or nonexistent"):
        local_to_utc(datetime.fromisoformat(wall), "America/New_York")


def test_histdata_fixed_est_and_tick_precision(tmp_path):
    path = tmp_path / "tick.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("data.csv", "20240311 000003660,2030.12,2030.23,0\n")
    row, = histdata.rows(path, "tick")
    assert row["timestamp_utc"] == utc("2024-03-11T05:00:03.660Z")
    assert row["bid_size"] is None
    assert local_to_utc(datetime(2024, 3, 11), "America/New_York") == utc("2024-03-11T04:00:00Z")


def test_distinct_sequence_duplicates_and_conflicts():
    rows = [quote(0), quote(0), quote(0, 1, "2000.2", "2000.3"),
            quote(1, 2), quote(1, 2, "2000.1", "2000.3")]
    kept, issues, counts = clean(rows, "tick", Calendar(PROVIDER, []))
    assert [row["source_sequence"] for row in kept] == [0, 1]
    assert counts["duplicates"] == 2 and len(issues) == 2
    assert all("conflicting_duplicate" in row["quality_flags"] for row in issues)


@pytest.mark.parametrize("field,value,flag", [
    ("bid", Decimal("NaN"), "non_finite_price"),
    ("ask", Decimal("1999"), "invalid_spread"),
    ("bid", Decimal("0"), "non_positive_price"),
    ("ask_size", float("inf"), "invalid_quote_size"),
])
def test_quarantine_invalid_ticks(field, value, flag):
    valid, issues, _ = clean([{**quote(0), field: value}], "tick", Calendar(PROVIDER, []))
    assert not valid
    assert flag in issues[0]["quality_flags"]


def test_invalid_ohlc_and_conflicting_candles():
    bar = {"timestamp_utc": START, "provider": PROVIDER, "instrument": "XAUUSD",
           "source_sequence": 1, "raw_file_id": "test:hash", "quality_flags": [],
           "bid_open": price("2000"), "bid_high": price("1999"),
           "bid_low": price("1998"), "bid_close": price("2001")}
    kept, issues, counts = clean([bar, dict(bar, bid_high=price("2002"))],
                                 "m1", Calendar(PROVIDER, []))
    assert not kept and len(issues) == 2
    assert counts["invalid_ohlc"] == 2 and counts["conflicts"] == 1


def test_calendar_scheduled_closure_and_missing(tmp_path):
    cfg = settings()
    cfg["calendar"] = [
        calendar_entry("active", START, START + 2 * MINUTE),
        calendar_entry("daily_maintenance", START + 2 * MINUTE, END),
    ]
    run = make_run(tmp_path, cfg)
    minute, = dict(aggregate_day(run, [quote(0)], (5,)))[5]
    assert (minute["expected_m1_count"], minute["observed_m1_count"], minute["coverage_ratio"]) == (2, 1, 0.5)
    assert minute["is_complete"] is False
    assert "scheduled_closure" in minute["quality_flags"]
    complete, = dict(aggregate_day(run, [quote(0), quote(1)], (5,)))[5]
    assert complete["is_complete"] is True
    unknown, = dict(aggregate_day(make_run(tmp_path, {**cfg, "calendar": []}), [quote(0)], (5,)))[5]
    assert unknown["is_complete"] is None


def test_hand_computed_spread_and_boundary(tmp_path):
    run = make_run(tmp_path, settings(), end=END + MINUTE)
    quotes = [quote(0, 0, "2000.00", "2000.40"), quote(0, 1, "2000.75", "2000.90"),
              quote(2, 2, "2000.50", "2000.55"), quote(4, 3, "2000.30", "2000.46"),
              quote(5, 4)]
    first, second = dict(aggregate_day(run, quotes, (5,)))[5]
    assert [first[f"bid_{f}"] for f in ("open", "high", "low", "close")] == [
        Decimal("2000"), Decimal("2000.75"), Decimal("2000"), Decimal("2000.30")]
    assert [first[f"ask_{f}"] for f in ("open", "high", "low", "close")] == [
        Decimal("2000.40"), Decimal("2000.90"), Decimal("2000.40"), Decimal("2000.46")]
    assert [first[f"spread_{f}"] for f in ("open", "close", "min", "max", "mean", "median")] == [
        Decimal("0.40"), Decimal("0.16"), Decimal("0.05"), Decimal("0.40"),
        Decimal("0.19"), Decimal("0.155")]
    assert first["tick_count"] == 4 and second["bar_start_utc"] == END
    assert second["is_complete"] is False and first["available_at_utc"] == END


@pytest.mark.parametrize("frame", FRAMES[1:])
def test_prefix_invariance_and_timeframe_availability(tmp_path, frame):
    cutoff = START + frame * MINUTE
    full_end = START + frame * 2 * MINUTE
    cfg = settings()
    cfg["calendar"] = [calendar_entry(end=full_end)]
    cfg["publication_latency_seconds"] = 1
    rows = [quote(i, i) for i in range(frame * 2)]
    prefix = make_run(tmp_path, cfg, end=cutoff)
    full = make_run(tmp_path, cfg, end=full_end)
    first, = dict(aggregate_day(prefix, rows[:frame], (frame,)))[frame]
    only_past, future = dict(aggregate_day(full, rows, (frame,)))[frame]
    assert {k: v for k, v in first.items() if k != "dataset_version"} == {
        k: v for k, v in only_past.items() if k != "dataset_version"}
    assert future["bar_start_utc"] == cutoff
    assert list(asof([only_past, future], [cutoff, only_past["available_at_utc"]])) == [None, only_past]
    assert list(asof([only_past], [START])) == [None]


def test_resume_after_interrupted_download(tmp_path, monkeypatch):
    from http.client import IncompleteRead

    cfg = settings()
    raw = store(tmp_path, cfg)
    good = blob(tmp_path / "input.bi5", [(0, 2000100, 2000000, 1, 1)])
    attempts = []

    def download(request, target, limiter):
        attempts.append(request)
        target.write_bytes(b"incomplete" if len(attempts) < 3 else good.read_bytes())
        if len(attempts) < 3:
            raise IncompleteRead(b"", 5)
        return 200

    monkeypatch.setattr(raw, "transfer", download)
    monkeypatch.setattr("xauusd.data_pipeline.ingest.time.sleep", lambda _: None)
    part = "2024-03-11T00"
    failed = raw.run_one(part, RateLimiter(1))
    assert failed["status"] == "provider_unavailable" and len(failed["attempt_log"]) == 2
    assert not raw.paths(part)[0].exists()
    done = raw.run_one(part, RateLimiter(1), resume=True)
    assert done["status"] == "downloaded" and done["sha256"] == sha256(good)
    assert len(done["attempt_log"]) == 2


def test_corrupt_immutable_and_integrity(tmp_path):
    root = tmp_path / "private"
    cfg = settings()
    raw = store(root, cfg)
    source = tmp_path / "bad.bi5"
    source.write_bytes(b"bad")
    part = "2024-03-11T00"
    assert raw.run_one(part, RateLimiter(1), source=source)["status"] == "corrupt_response"
    blob(source, [(0, 2000100, 2000000, 1, 1)])
    assert raw.run_one(part, RateLimiter(1), source=source, expected="0" * 64)["status"] == "corrupt_response"
    first = raw.run_one(part, RateLimiter(1), source=source)
    assert first == raw.run_one(part, RateLimiter(1), source=source)
    blob(source, [(0, 2000100, 2000000, 1, 2)])
    with pytest.raises(ValueError, match="conflicting raw"):
        raw.run_one(part, RateLimiter(1), source=source)
    raw.paths(part)[0].write_bytes(b"tampered")
    with pytest.raises(ValueError, match="modified raw"):
        list(raw.inventory([part]))


def test_empty_and_http_404_do_not_confirm_closure(tmp_path, monkeypatch):
    from urllib.error import HTTPError

    raw = store(tmp_path, settings())
    empty = blob(tmp_path / "empty.bi5", [])
    part = "2024-03-11T00"
    assert raw.run_one(part, RateLimiter(1), source=empty)["status"] == "empty_response"

    def missing(request, path, limiter):
        raise HTTPError(request, 404, "Missing", {}, None)

    monkeypatch.setattr(raw, "transfer", missing)
    assert raw.run_one(part, RateLimiter(1), resume=True)["status"] == "http_failure"
    cfg = settings()
    cfg["calendar"] = [calendar_entry("public_holiday", end=START + HOUR)]
    assert list(store(tmp_path / "closed", cfg).inventory([part]))[0]["status"] == "confirmed_market_closure"


def test_deterministic_replay_and_export_parity(tmp_path):
    from xauusd.data import load_csv

    src = blob(tmp_path / "source.bi5", [
        (i * 60_000, 2000000 + i * 100 + 200, 2000000 + i * 100, 1.25, 1.5)
        for i in range(20)
    ])
    part = "2024-03-11T00"
    end = START + 20 * MINUTE
    cfg = settings()
    cfg["calendar"] = [calendar_entry(end=end)]
    cfg["providers"][PROVIDER]["full_ingestion_qualified"] = True
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text(yaml.safe_dump(cfg))
    args = ["--provider", PROVIDER, "--start", START.isoformat(), "--end", end.isoformat(),
            "--config", str(cfg_file), "--offline"]
    runs = []
    for number in range(2):
        root = tmp_path / str(number)
        common = args + ["--data-root", str(root)]
        assert main(["ingest", *common, "--input", str(src), "--partition", part,
                     "--expected-sha256", hashlib.sha256(src.read_bytes()).hexdigest()]) == 0
        for operation in ("normalize", "validate", "aggregate", "verify"):
            assert main([operation, *common]) == 0
        run = make_run(root, cfg, end=end)
        runs.append(run)
        quality = summarize(run)
        assert quality["observed_m1"] == 20 and quality["missing_m1"] == 0
        assert quality["acceptance_verdict"] == "ACCEPTED"
        for frame, expected_count in ((5, 4), (15, 1)):
            assert main(["export", *common, "--timeframe", str(frame)]) == 0
            assert main(["preflight-export", *common, "--timeframe", str(frame)]) == 0
            path = run.base("exports") / f"M{frame}.csv"
            df = load_csv(path, source_tz="UTC")
            assert len(df) == expected_count
            with path.open() as stream:
                assert tuple(next(csv.reader(stream))) == ("Datetime", "Open", "High", "Low", "Close", "Volume")
            import json

            script = """
import fs from 'node:fs';
import { parseCsv } from './web/js/data.js';
const frame = parseCsv(fs.readFileSync(process.argv[1], 'utf8'), 0);
console.log(JSON.stringify(Object.fromEntries(
  Object.entries(frame).map(([k,v]) => [k, ArrayBuffer.isView(v) ? [...v] : v])
)));
"""
            js = json.loads(subprocess.check_output(["node", "--input-type=module", "-e", script, str(path)]))
            assert df.index.as_unit("ms").asi8.tolist() == js["ts"]
            for field in ("open", "high", "low", "close", "volume"):
                assert df[field].tolist() == js[field]
            assert js["length"] == expected_count
    assert runs[0].verify() == runs[1].verify()
    left, right = [
        [run.store.root / e["path"] for e in run.load("processed")["files"] if e["timeframe"] == 1]
        for run in runs
    ]
    assert compare(left, right, 2)["matched_timestamp_ratio"] == 1
    protected = runs[0].load("processed")["files"][0]
    (runs[0].store.root / protected["path"]).write_bytes(b"tampered")
    with pytest.raises(ValueError, match="checksum"):
        runs[0].verify()


def test_report_unexpected_coverage_gaps(tmp_path):
    cfg = settings()
    cfg["calendar"] = [calendar_entry(end=START + HOUR)]
    run = make_run(tmp_path, cfg, end=START + HOUR)
    normalize(run, run.inventory)
    validate(run)
    aggregate(run)
    quality = summarize(run)
    assert quality["missing_m1"] == 60
    assert quality["maximum_unexpected_gap_minutes"] == 60
    assert quality["gaps_to_investigate"][0]["status"] == "missing_raw_partition"
    assert quality["failed_months"] == ["2024-03"]


def test_retry_after_is_respected_on_resume(tmp_path, monkeypatch):
    from urllib.error import HTTPError

    raw = store(tmp_path, settings())
    attempts = []

    def throttled(request, target, limiter):
        attempts.append(request)
        raise HTTPError(request, 429, "Throttle", {"Retry-After": "1800"}, None)

    monkeypatch.setattr(raw, "transfer", throttled)
    part = "2024-03-11T00"
    first = raw.run_one(part, RateLimiter(1))
    assert first["status"] == "http_failure" and first["retry_not_before_utc"]
    assert raw.run_one(part, RateLimiter(1), resume=True) == first
    assert len(attempts) == 1


def test_offline_histdata_replay_multiple_days_and_empty_volume(tmp_path):
    from xauusd.data import load_csv
    from xauusd.data_pipeline.export import export

    cfg = settings()
    start = utc("2024-03-10T23:59:00Z")
    end = utc("2024-03-11T00:01:00Z")
    cfg["calendar"] = [{**calendar_entry(start=start, end=end), "provider": "histdata"}]
    cfg["providers"]["histdata"]["full_ingestion_qualified"] = True
    cal = Calendar("histdata", cfg["calendar"])
    raw = RawStore(tmp_path / "private", "histdata", "XAUUSD", "m1", cfg, cal, "monthly")
    source = tmp_path / "m1.zip"
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("DAT_ASCII_XAUUSD_M1_202403.csv", "20240310 185900;2000;2001;1999;2000;0\n"
                                     "20240310 190000;2100;2101;2099;2100;0\n")
    assert raw.run_one("2024-03", RateLimiter(1), source=source)["status"] == "imported"
    inv = list(raw.inventory(["2024-03"]))
    run = Run(raw, start, end, cfg, inv)
    normalize(run, inv)
    validate(run)
    aggregate(run)
    run.verify()
    quality = summarize(run)
    path, metadata = export(run, 1, quality)
    bars = load_csv(path, "UTC")
    assert bars["open"].tolist() == [2000, 2100]
    assert bars["volume"].isna().all()
    assert metadata["unexported_intervals_including_closures"] == []


def test_partial_final_minute_and_closed_session_activity(tmp_path):
    cfg = settings()
    cfg["calendar"] = [calendar_entry("early_close", START, END)]
    run = make_run(tmp_path, cfg, end=START.replace(second=30))
    rows, _, counts = clean([quote(0)], "tick", run.calendar)
    assert counts["unexpected_closed_session_activity"] == 1
    candle, = dict(aggregate_day(run, rows, (1,)))[1]
    assert candle["is_complete"] is False
    assert {"partial_cutoff", "unexpected_closed_session_activity"} <= set(candle["quality_flags"])
