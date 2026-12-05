import io
import json
import lzma
import struct
import subprocess
import zipfile
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from tools.phase02b_int.adapters import Source, digest, read_source
from tools.phase02b_int.aggregate import aggregate
from tools.phase02b_int.engine import engine_csv
from tools.phase02b_int.publication import PRODUCTION, QUARANTINE, build, publish, verify
from tools.phase02b_int.reconcile import reconcile
from xauusd.data import load_csv
from xauusd.data_pipeline.storage import digest as manifest_digest

FIXTURES = Path(__file__).parent / "fixtures"
START = datetime(2024, 1, 1, tzinfo=UTC)
MIN = timedelta(minutes=1)
END = START + 15 * MIN
SHA = "435023090abda275938d0d1e59dbe5491943dcb4"


def receipt(path, layout="m1-csv", provider="fixture", kind="m1", **kwargs):
    defaults = {"timezone": "UTC", "stamp": "open" if kind == "m1" else "instant",
                "synthetic": True}
    return Source(provider, "demo/feed", "GOLD", layout, kind, digest(path.read_bytes()),
                  precision=2, tick_size="0.01", timestamp_evidence="synthetic fixture clock",
                  **(defaults | kwargs))


def minute_file(tmp_path, *, skip=(), name="m1.csv", identities=False, paired=False, extra=0):
    path = tmp_path / name
    header = "timestamp,open,high,low,close"
    if paired:
        header += ",ask_open,ask_high,ask_low,ask_close"
    if identities:
        header += ",provider,feed,symbol"
    rows = []
    for j in range(15 + extra):
        if j in skip:
            continue
        stamp = START + j * MIN
        row = f"{stamp.isoformat()},2020.10,2020.25,2020.00,2020.20"
        if paired:
            row += ",2020.20,2020.35,2020.10,2020.30"
        if identities:
            row += f",{('other' if j == 3 else 'fixture')},demo/feed,GOLD"
        rows.append(row)
    path.write_text(header + "\n" + "\n".join(rows) + "\n")
    return path


@pytest.fixture
def dataset(tmp_path):
    path = minute_file(tmp_path)
    return [(path, receipt(path))]


def test_xm_clock_and_volume():
    path = FIXTURES / "xm.fixture"
    source = receipt(path, "xm-mt5", "xm", epoch_offset_ms=7_200_000)
    rows, duplicates = read_source(path, source)
    assert rows[0]["timestamp_utc"] == START
    assert rows[0]["tick_volume"] == 50 and rows[0]["trade_volume"] is None
    assert rows[0]["ask_open"] is None and duplicates == 0


def test_jforex_half_open_boundaries():
    path = FIXTURES / "jforex.fixture"
    rows, _ = read_source(path, receipt(path, "jforex", "dukascopy", "tick"))
    assert rows[1]["timestamp_utc"].microsecond == 999000
    m1 = aggregate(rows, "tick", START, START + 2 * MIN, 1)
    assert [bar["tick_count"] for bar in m1] == [2, 1]
    assert m1[0]["bid_close"] == Decimal("2020.20")
    assert m1[0]["spread_close"] == Decimal("0.15")
    assert m1[0]["expected_tick_count"] is None and m1[0]["is_complete"] is None
    m5 = aggregate(rows, "tick", START, START + 5 * MIN, 5)
    assert m5[0]["tick_count"] == 3 and m5[0]["observed_m1_count"] == 2
    assert m5[0]["is_complete"] is False
    assert aggregate(rows, "tick", START, END, 15)[0]["tick_count"] == 4


def test_close_timestamp_normalizes_to_open(tmp_path):
    path = tmp_path / "close.csv"
    path.write_text("timestamp,open,high,low,close\n2024-01-01T00:01:00Z,1,2,1,2\n")
    rows, _ = read_source(path, receipt(path, stamp="close"))
    assert rows[0]["timestamp_utc"] == START


@pytest.mark.parametrize("stamp", ["2024-11-03T01:30:00", "2024-03-10T02:30:00"])
def test_dst_ambiguity_and_gap(tmp_path, stamp):
    path = tmp_path / "dst.csv"
    path.write_text(f"timestamp,open,high,low,close\n{stamp},1,2,1,2\n")
    with pytest.raises(ValueError, match="ambiguous or nonexistent"):
        read_source(path, receipt(path, timezone="America/New_York"))


def test_dst_valid_conversion_and_unknown_zone(tmp_path):
    path = tmp_path / "valid.csv"
    path.write_text("timestamp,open,high,low,close\n2024-07-01T00:00:00,1,2,1,2\n")
    rows, _ = read_source(path, receipt(path, timezone="America/New_York"))
    assert rows[0]["timestamp_utc"] == datetime(2024, 7, 1, 4, tzinfo=UTC)
    with pytest.raises(ValueError, match="unknown source timezone"):
        receipt(path, timezone="Unknown/X")


@pytest.mark.parametrize("original,replacement,error", [
    ("2020.25", "2019.00", "invalid OHLC"),
    ("2020.20,2020.35,2020.10,2020.30", "2019.00,2019.25,2018.90,2019.20", "crossed"),
    ("2024-01-01T00:01:00+00:00", "2024-01-01T00:01:01+00:00", "misaligned"),
    ("2024-01-01T00:01:00+00:00", "", "Invalid isoformat"),
    ("2024-01-01T00:02:00+00:00", "2023-12-31T23:59:00+00:00", "out of order"),
])
def test_invalid_records(tmp_path, original, replacement, error):
    path = minute_file(tmp_path, paired=True)
    path.write_text(path.read_text().replace(original, replacement, 1))
    with pytest.raises(ValueError, match=error):
        read_source(path, receipt(path, "paired-m1-csv"))


def test_duplicate_conflict_and_identical(tmp_path):
    path = minute_file(tmp_path)
    lines = path.read_text().splitlines()
    path.write_text("\n".join(lines[:2] + [lines[1]] + lines[2:]) + "\n")
    assert read_source(path, receipt(path))[1] == 1
    path.write_text("\n".join(lines[:2] + [lines[1][:-2] + "21"] + lines[2:]) + "\n")
    with pytest.raises(ValueError, match="conflicting duplicate"):
        read_source(path, receipt(path))


def test_same_millisecond_tick_policy(tmp_path):
    path = tmp_path / "ticks.csv"
    path.write_text("epoch_ms,bid,ask,bid_volume,ask_volume\n"
                    "1704067200000,1,2,1,2\n1704067200000,2,3,1,2\n")
    source = receipt(path, "jforex", "dukascopy", "tick")
    with pytest.raises(ValueError, match="conflicting duplicate"):
        read_source(path, source)
    rows, _ = read_source(path, replace(source, ordered_same_ms_ticks=True))
    assert aggregate(rows, "tick", START, START + MIN, 1)[0]["bid_close"] == 2


def test_partial_grid_and_no_fabrication(tmp_path):
    path = minute_file(tmp_path, skip=(1, 5, 6, 7, 8, 9))
    rows, _ = read_source(path, receipt(path))
    assert len(aggregate(rows, "m1", START, END, 1)) == 9
    m5 = aggregate(rows, "m1", START, END, 5)
    assert [row["observed_m1_count"] for row in m5] == [4, 5]
    assert m5[0]["is_complete"] is False and m5[1]["is_complete"] is None
    m15 = aggregate(rows, "m1", START, END, 15)[0]
    assert (m15["expected_m1_count"], m15["observed_m1_count"], m15["is_complete"]) == (15, 9, False)


def test_prefix_invariance_and_no_lookahead(tmp_path):
    path = minute_file(tmp_path, paired=True, extra=15)
    rows, _ = read_source(path, receipt(path, "paired-m1-csv"))
    for frame in (1, 5, 15):
        prefix = aggregate(rows[:15], "m1", START, END, frame)
        fixed = aggregate(rows, "m1", START, END, frame)
        extended = aggregate(rows, "m1", START, END + 15 * MIN, frame)
        assert prefix == fixed == extended[:len(prefix)]
    assert aggregate(rows, "m1", START, END - MIN / 2, 15) == []
    assert len(aggregate(rows, "m1", START, END - MIN / 2, 1)) == 14


def test_mixed_identity_and_checksum(tmp_path, dataset):
    mixed = minute_file(tmp_path, identities=True, name="mixed.csv")
    with pytest.raises(ValueError, match="mixed provider"):
        read_source(mixed, receipt(mixed))
    path, source = dataset[0]
    with pytest.raises(ValueError, match="mixed source identity"):
        build(dataset + [(mixed, receipt(mixed, provider="other"))], START, END, SHA)
    path.write_text("changed")
    with pytest.raises(ValueError, match="source checksum mismatch"):
        read_source(path, source)


@pytest.mark.parametrize("layout,provider,kind", [
    ("histdata", "histdata", "tick"), ("bi5", "dukascopy", "tick"),
    ("sepaul-zip", "sepaul", "m1"), ("mdl-m1", "market-data-lab", "m1"),
])
def test_audited_archive_adapters(tmp_path, layout, provider, kind):
    path = tmp_path / "archive"
    extra = {}
    if layout == "bi5":
        path.write_bytes(lzma.compress(struct.pack(">IIIff", 999, 202020, 202010, 2, 1)))
        extra = {"partition_start": START.isoformat(), "price_divisor": 100, "scale_evidence": "fixture"}
    elif layout == "mdl-m1":
        path.write_text("timestamp,open,high,low,close\n1704067200000,1,2,1,2\n")
    else:
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as archive:
            if layout == "histdata":
                archive.writestr("tick.csv", "20231231 190000999,2020.10,2020.20,0\n")
                extra = {"timezone": "fixed-EST"}
            else:
                for frame in ("m1", "m5", "m10", "m15", "m30", "h1"):
                    archive.writestr(f"xauusd_{frame}.csv", "time,open,high,low,close,tick_volume,spread,real_volume\n"
                                     "2024-01-01 00:00:00,1,2,1,2,7,10,0\n")
        path.write_bytes(raw.getvalue())
    rows, _ = read_source(path, receipt(path, layout, provider, kind, **extra))
    assert rows[0]["timestamp_utc"] == START + timedelta(milliseconds=999 if kind == "tick" else 0)


def test_reconciliation(tmp_path):
    path = minute_file(tmp_path)
    rows, _ = read_source(path, receipt(path))
    bars = aggregate(rows, "m1", START, END, 1)
    changed = dict(bars[1], bid_close=Decimal("2021"))
    compared = reconcile(bars + [changed], bars[1:], 1, START, END, price_threshold=Decimal("0.25"),
                         left_calendar={START: "open"}, right_calendar={START: "closed"})
    assert compared["coverage_overlap"] == 14 / 15
    assert compared["right_missing"] == [START]
    assert compared["left_conflicts"] == [START + MIN]
    assert compared["return_correlation"] is None
    assert len(compared["right_potential_carry_forward"]) == 0
    assert compared["calendar_discrepancies"][0]["right"] == "closed"


def test_repeatable_and_manifest_tampering(tmp_path, dataset):
    one = publish(tmp_path / "a", dataset, START, END, SHA)
    again = publish(tmp_path / "a", dataset, START, END, SHA)
    two = publish(tmp_path / "b", dataset, START, END, SHA)
    assert one == again and one.name == two.name
    assert {p.name: p.read_bytes() for p in one.iterdir()} == {
        p.name: p.read_bytes() for p in two.iterdir()}
    assert one.parent.name == QUARANTINE
    (one / "M5.jsonl").write_text("tampered")
    with pytest.raises(ValueError, match="checksum"):
        verify(one)
    manifest = verify(two)
    manifest["provider_qualification"] = "QUALIFIED"
    (two / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="invalid manifest"):
        verify(two)


def test_qualification_fail_closed(tmp_path, dataset):
    details, _ = build(dataset, START, END, SHA)
    evidence = {"decision": "QUALIFIED", "qualification_record": "mock review",
                "dataset_content_sha256": manifest_digest(details),
                "provider": "fixture", "feed": "demo/feed", "instrument": "XAUUSD"}
    with pytest.raises(ValueError, match="qualification"):
        publish(tmp_path, dataset, START, END, SHA, evidence=evidence,
                trusted_sha256=manifest_digest(evidence))
    path, source = dataset[0]
    candidate = [(path, replace(source, synthetic=False))]
    details, _ = build(candidate, START, END, SHA)
    evidence["dataset_content_sha256"] = manifest_digest(details)
    for supplied, trusted in [(evidence, None), (None, "0" * 64),
                              (dict(evidence, feed="wrong"), manifest_digest(evidence))]:
        with pytest.raises(ValueError, match="qualification"):
            publish(tmp_path, candidate, START, END, SHA, evidence=supplied, trusted_sha256=trusted)
    # The successful branch uses mock authority in a temporary directory only.
    trusted = manifest_digest(evidence)
    release = publish(tmp_path, candidate, START, END, SHA, evidence=evidence, trusted_sha256=trusted)
    assert release.parent.name == PRODUCTION
    assert verify(release, trusted_sha256=trusted)["provider_qualification"] == "QUALIFIED"
    with pytest.raises(ValueError, match="qualification"):
        verify(release)


def test_interrupted_publication(tmp_path, dataset, monkeypatch):
    namespace = tmp_path / QUARANTINE
    abandoned = namespace / ".partial-crash"
    abandoned.mkdir(parents=True)
    (abandoned / "M1.jsonl").write_text("incomplete")
    rename = Path.rename

    def crash(self, target):
        raise OSError("interrupted")

    monkeypatch.setattr(Path, "rename", crash)
    with pytest.raises(OSError, match="interrupted"):
        publish(tmp_path, dataset, START, END, SHA)
    assert not abandoned.exists() and not any(path.is_dir() for path in namespace.iterdir())
    monkeypatch.setattr(Path, "rename", rename)
    assert verify(publish(tmp_path, dataset, START, END, SHA))["namespace"] == QUARANTINE


@pytest.mark.parametrize("timeframe,count", [(1, 15), (15, 1)])
def test_approved_parser_compatibility(tmp_path, dataset, timeframe, count):
    release = publish(tmp_path, dataset, START, END, SHA)
    with pytest.raises(ValueError, match="qualified publication"):
        engine_csv(release)
    target = tmp_path / "fixture.csv"
    target.write_text(engine_csv(release, timeframe=timeframe, synthetic_fixture=True))
    frame = load_csv(target, source_tz="UTC")
    js = """
import {readFileSync} from 'node:fs';
import {parseCsv} from './web/js/data.js';
const rows = parseCsv(readFileSync(process.argv[1], 'utf8'), 0);
console.log(JSON.stringify(rows));
"""
    parsed = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", js, str(target)], text=True))
    assert len(frame) == len(parsed["ts"]) == count
    assert int(frame.index[0].timestamp() * 1000) == parsed["ts"]["0"]
    for key in ("open", "high", "low", "close"):
        assert list(frame[key]) == [parsed[key][str(i)] for i in range(count)]


def test_appending_new_partition_preserves_published_prefix(tmp_path, dataset):
    path = tmp_path / "future.csv"
    path.write_text("timestamp,open,high,low,close\n2024-01-01T00:15:00Z,3000,3100,2900,3000\n")
    future = (path, receipt(path))
    _, before = build(dataset, START, END, SHA)
    _, after = build([future, *dataset], START, END, SHA)
    assert before == after


def test_crossed_tick(tmp_path):
    path = tmp_path / "crossed.csv"
    path.write_text("epoch_ms,bid,ask,bid_volume,ask_volume\n1704067200000,4,3,1,2\n")
    with pytest.raises(ValueError, match="crossed tick"):
        read_source(path, receipt(path, "jforex", "dukascopy", "tick"))


def test_partial_engine_export_rejected(tmp_path):
    path = minute_file(tmp_path, skip=(3,))
    release = publish(tmp_path / "release", [(path, receipt(path))], START, END, SHA)
    with pytest.raises(ValueError, match="uninterrupted"):
        engine_csv(release, synthetic_fixture=True)


def test_comparable_spreads_and_returns():
    path = FIXTURES / "jforex.fixture"
    rows, _ = read_source(path, receipt(path, "jforex", "dukascopy", "tick"))
    bars = aggregate(rows, "tick", START, END, 1)
    right = [dict(row, bid_close=row["bid_close"] + 1,
                  spread_close=row["spread_close"] + Decimal("0.10")) for row in bars]
    compared = reconcile(bars, right, 1, START, END, price_threshold=Decimal("0.25"))
    assert len(compared["price_outliers"]) == 3
    assert set(compared["spread_close_differences"].values()) == {Decimal("-0.10")}
    assert compared["paired_return_count"] == 1
    assert compared["calendar_discrepancies"] is None
