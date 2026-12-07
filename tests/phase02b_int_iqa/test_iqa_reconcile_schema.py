"""IQA: rekonsiliasi lintas-provider dan kontrak skema JSON."""
import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from _iqa_common import SHA, START, make_receipt
from _reference import m1_csv, random_m1, random_ticks, tick_csv

from tools.phase02b_int.adapters import read_source
from tools.phase02b_int.aggregate import aggregate
from tools.phase02b_int.publication import publish
from tools.phase02b_int.reconcile import reconcile

MIN = timedelta(minutes=1)
SCHEMAS = Path(__file__).resolve().parents[2] / "schemas" / "phase02b_int"


def bars_from(tmp_path, name, seed, shift=Decimal(0), drop=()):
    rows = random_m1(seed, START, 60, gap_prob=0)
    rows = [{**r, "bid": tuple(v + shift for v in r["bid"]),
             "ask": tuple(v + shift for v in r["ask"])}
            for i, r in enumerate(rows) if i not in drop]
    path = tmp_path / name
    path.write_text(m1_csv(rows))
    records, _ = read_source(path, make_receipt(path, "paired-m1-csv"))
    return aggregate(records, "m1", START, START + 60 * MIN, 5)


def test_reconcile_against_independent_expectation(tmp_path):
    left = bars_from(tmp_path, "l.csv", 1)
    right = bars_from(tmp_path, "r.csv", 1, shift=Decimal("0.30"), drop=set(range(10, 15)))
    right = [b for b in right if b["bar_start_utc"] != START + 50 * MIN]  # interval hilang
    conflict = dict(left[3], bid_close=left[3]["bid_close"] + 1)
    left = left + [conflict]
    out = reconcile(left, right, 5, START, START + 60 * MIN, price_threshold=Decimal("0.25"))
    grid = [START + 5 * k * MIN for k in range(12)]
    rstamps = {b["bar_start_utc"] for b in right}
    assert out["right_missing"] == [START + 10 * MIN, START + 50 * MIN]
    assert out["left_missing"] == []
    assert out["left_conflicts"] == [START + 15 * MIN]
    assert out["coverage_overlap"] == len(rstamps) / 12
    comparable = [t for t in grid if t in rstamps and t != START + 15 * MIN]
    assert sorted(out["bid_close_differences"]) == [t.isoformat() for t in comparable]
    assert set(out["bid_close_differences"].values()) == {Decimal("-0.30")}
    assert out["price_outliers"] == [t.isoformat() for t in comparable]
    assert out["spread_close_differences"] == {}  # M1 berpasangan tidak menghasilkan spread
    assert out["calendar_discrepancies"] is None


@pytest.mark.xfail(strict=True, reason="IQA-F01: reconcile() gagal (TypeError str - str) pada "
                   "bar hasil publikasi JSONL; tak ada decoder yang disediakan")
def test_reconcile_published_jsonl(tmp_path):
    path = tmp_path / "t.csv"
    path.write_text(tick_csv(random_ticks(0, START, 30, gap_prob=0)))
    out = publish(tmp_path / "pub", [(path, make_receipt(path, "jforex", "dukascopy", "tick"))],
                  START, START + 30 * MIN, SHA)
    bars = [json.loads(line) for line in (out / "M1.jsonl").read_text().splitlines()]
    result = reconcile(bars, bars, 1, START, START + 30 * MIN, price_threshold=Decimal("0.01"))
    assert result["price_outliers"] == []


def test_reconcile_rejects_mismatched_frames_and_windows(tmp_path):
    left = bars_from(tmp_path, "l.csv", 2)
    with pytest.raises(ValueError, match="comparable interval"):
        reconcile(left, left, 15, START, START + 60 * MIN, price_threshold=1)
    with pytest.raises(ValueError, match="aligned"):
        reconcile(left, left, 5, START + MIN, START + 60 * MIN, price_threshold=1)
    with pytest.raises(ValueError, match="aligned"):
        reconcile(left, left, 5, START, START + 60 * MIN, price_threshold=0)


def test_reconcile_constant_returns_correlation_undefined(tmp_path):
    left = bars_from(tmp_path, "l.csv", 3)
    flat = [dict(b, **{f"bid_{k}": Decimal("2000") for k in ("open", "high", "low", "close")})
            for b in left]
    out = reconcile(flat, flat, 5, START, START + 60 * MIN, price_threshold=1)
    assert out["return_correlation"] is None and out["paired_return_count"] == 11
    assert len(out["left_potential_carry_forward"]) == 11  # semua bar datar ditandai


# ------------------------------------------------------------------ skema

def validator(name):
    jsonschema = pytest.importorskip("jsonschema")  # tidak ada di requirements-data.txt
    schema = json.loads((SCHEMAS / f"{name}.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    return jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())


@pytest.mark.parametrize("kind", ["tick", "m1", "paired"])
def test_published_outputs_conform_to_schemas(tmp_path, kind):
    path = tmp_path / "in.csv"
    if kind == "tick":
        path.write_text(tick_csv(random_ticks(0, START, 30)))
        source = make_receipt(path, "jforex", "dukascopy", "tick")
    else:
        path.write_text(m1_csv(random_m1(0, START, 30), paired=kind == "paired"))
        source = make_receipt(path, "paired-m1-csv" if kind == "paired" else "m1-csv")
    out = publish(tmp_path / "pub", [(path, source)], START, START + 30 * MIN, SHA)
    record = validator("market-record")
    for name in ("observations.jsonl", "M1.jsonl", "M5.jsonl", "M15.jsonl"):
        for line in (out / name).read_text().splitlines():
            errors = list(record.iter_errors(json.loads(line)))
            assert not errors, (name, errors[0].message)
    manifest = json.loads((out / "manifest.json").read_text())
    errors = list(validator("manifest").iter_errors(manifest))
    assert not errors, errors[0].message


def test_receipt_and_qualification_schemas(tmp_path):
    fixture = Path(__file__).resolve().parents[1] / "phase02b_int" / "fixtures" / "jforex.receipts.json"
    assert not list(validator("source-receipts").iter_errors(json.loads(fixture.read_text())))
    ev = {"decision": "QUALIFIED", "dataset_content_sha256": "a" * 64, "provider": "p",
          "feed": "f", "instrument": "XAUUSD", "qualification_record": "r"}
    assert not list(validator("qualification").iter_errors(ev))
    assert list(validator("qualification").iter_errors(ev | {"decision": "MAYBE"}))


@pytest.mark.parametrize("mutation", [
    {"timestamp_utc": "2024-01-01T03:00:00+03:00"},
    {"raw_file_id": "XYZ"},
    {"source_sequence": -1},
    {"unexpected": 1},
])
def test_schema_rejects_contract_violations(mutation):
    good = {"timestamp_utc": "2024-01-01T00:00:00+00:00", "source_sequence": 0,
            "raw_file_id": "a" * 64, "bid": "2020.10000000", "ask": "2020.20000000",
            "spread": "0.10000000", "bid_size": None, "ask_size": None}
    v = validator("market-record")
    assert not list(v.iter_errors(good))
    assert list(v.iter_errors(good | mutation))


def test_limitation_schema_permits_negative_prices():
    """IQA-F09: pola desimal skema menerima harga negatif/nol; hanya runtime yang menolak."""
    v = validator("market-record")
    rec = {"timestamp_utc": "2024-01-01T00:00:00Z", "source_sequence": 0, "raw_file_id": "a" * 64,
           "bid": "-5", "ask": "0", "spread": "5", "bid_size": None, "ask_size": None}
    assert not list(v.iter_errors(rec))
