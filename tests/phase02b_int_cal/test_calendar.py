import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from tools.phase02b_int.adapters import Source
from tools.phase02b_int.publication import publish
from tools.phase02b_int_cal.adapter import prepare
from tools.phase02b_int_cal.calendar import (
    CONTRACT, MINUTE, CalendarError, load_calendar, sha256, timezone_bytes,
)
from xauusd.data import load_csv
from xauusd.data_pipeline.storage import digest, json_bytes
from xauusd.engine import Backtest, Config
from xauusd.strategies.base import Strategy

ROOT = Path(__file__).resolve().parents[2]
BASE = "3cc61372ad2097982098efc49cc8e47183faa08c"
SOURCE = b"Synthetic session schedule for INT-CAL engineering tests only.\n"
START = datetime.fromisoformat("2024-01-05T08:00:00Z")


def schedule(spans, key="UTC", transitions=()):
    return {
        "contract": CONTRACT, "provider": "fixture", "feed": "fixture/int-cal",
        "instrument": "XAUUSD", "version": "fixture-v1", "status": "synthetic",
        "source": {"locator": "fixture:int-cal", "sha256": sha256(SOURCE),
                   "available_at": spans[0][0] - MINUTE},
        "timezone": {"key": key, "tzif_sha256": sha256(timezone_bytes(key))},
        "coverage": {"start": spans[0][0], "end": spans[-1][1]},
        "spans": [{"start": left, "end": right, "kind": kind, "reason": reason}
                  for left, right, kind, reason in spans],
        "transitions": list(transitions),
    }


def at_offset(offset):
    return START + offset * MINUTE


def standard(reason="weekend", reopen=3 * 24 * 60):
    return schedule([
        (START, at_offset(45), "open", "session"),
        (at_offset(45), at_offset(reopen), "closed", reason),
        (at_offset(reopen), at_offset(reopen + 60), "open", "session"),
    ])


def case_dataset(tmp_path, doc, *, skip=(), insert=(), duplicate=False, prices=None, cutoff=None):
    start = doc["coverage"]["start"]
    cutoff = cutoff or doc["coverage"]["end"]
    minutes = set(insert)
    for span in doc["spans"]:
        if span["kind"] != "open":
            continue
        cursor = span["start"]
        while cursor < min(cutoff, span["end"]):
            minutes.add(cursor)
            cursor += MINUTE
    rows = ["timestamp,open,high,low,close"]
    for stamp in sorted(minutes - set(skip)):
        values = prices(stamp) if prices else (100, 101, 99, 100)
        rows.append(",".join(map(str, (stamp.isoformat(), *values))))
    if duplicate:
        rows.insert(1, rows[1])
    path = tmp_path / "input.fixture"
    raw = ("\n".join(rows) + "\n").encode()
    path.write_bytes(raw)
    receipt = Source("fixture", "fixture/int-cal", "GOLD", "m1-csv", "m1",
                     sha256(raw), precision=2, tick_size="0.01",
                     timestamp_evidence="synthetic fixture UTC clock", timezone="UTC",
                     stamp="open", synthetic=True)
    return publish(tmp_path / "releases", [(path, receipt)], start, cutoff, BASE)


def run_handoff(path, doc, **kwargs):
    payload = json_bytes(doc) if doc is not None else None
    return prepare(path, expected_dataset_version=path.name, evidence=payload, source=SOURCE,
                   expected_calendar_sha256=sha256(payload) if payload else None, **kwargs)


@pytest.mark.parametrize("frame", [5, 15])
def test_continuous_ohlc(tmp_path, frame):
    doc = schedule([(START, at_offset(30), "open", "session")])

    def prices(stamp):
        i = int((stamp - START) / MINUTE)
        return (100 + i, 102 + i, 99 + i, 101 + i)

    handoff = run_handoff(case_dataset(tmp_path, doc, prices=prices), doc, frame=frame)
    assert len(handoff.candles) == 30 // frame
    assert handoff.candles[0].ohlc == (100, 101 + frame, 99, 100 + frame)
    assert handoff.candles[0].available_at == at_offset(frame)
    assert handoff.audit["observed_open_m1"] == handoff.audit["expected_open_m1"] == 30


@pytest.mark.parametrize("reason,reopen", [("weekend", 4320), ("holiday", 1440), ("early_close", 180)])
def test_explicit_closures(tmp_path, reason, reopen):
    doc = standard(reason, reopen)
    handoff = run_handoff(case_dataset(tmp_path, doc), doc)
    assert len(handoff.candles) == 7
    assert handoff.candles[3].start == at_offset(reopen)
    assert handoff.audit["closures"] == [{
        "start": at_offset(45), "end": at_offset(reopen), "minutes": reopen - 45,
        "reason": reason, "classification": "synthetic_scheduled_closure",
    }]
    assert handoff.audit["closed_m1"] + handoff.audit["observed_open_m1"] == reopen + 60


@pytest.mark.parametrize("transition,before,after", [
    ("2024-03-10T07:00:00Z", -18000, -14400),
    ("2024-11-03T06:00:00Z", -14400, -18000),
])
def test_dst(tmp_path, transition, before, after):
    at = datetime.fromisoformat(transition)
    doc = schedule([(at - 15 * MINUTE, at, "open", "session"),
                    (at, at + 15 * MINUTE, "open", "session")],
                   "America/New_York", [{"at": at, "before_seconds": before, "after_seconds": after}])
    path = case_dataset(tmp_path, doc)
    assert [candle.start for candle in run_handoff(path, doc).candles] == [at - 15 * MINUTE, at]
    doc["transitions"][0]["after_seconds"] = before
    with pytest.raises(CalendarError, match="DST transitions disagree"):
        run_handoff(path, doc)


def test_intraday_missing(tmp_path):
    doc = standard()
    path = case_dataset(tmp_path, doc, skip=(at_offset(27),))
    with pytest.raises(CalendarError, match="unexpected_missing_market_data"):
        run_handoff(path, doc)


def test_missing_and_expired(tmp_path):
    doc = standard()
    path = case_dataset(tmp_path, doc)
    with pytest.raises(CalendarError, match="unknown_calendar_coverage"):
        run_handoff(path, None)
    doc["spans"][-1]["end"] -= MINUTE
    doc["coverage"]["end"] -= MINUTE
    with pytest.raises(CalendarError, match="unknown_calendar_coverage"):
        run_handoff(path, doc)


def test_later_calendar_revision_cannot_change_earlier_run(tmp_path):
    doc = standard()
    path = case_dataset(tmp_path, doc)
    doc["source"]["available_at"] = at_offset(1)
    with pytest.raises(CalendarError, match="calendar unavailable at requested start"):
        run_handoff(path, doc)


@pytest.mark.parametrize("change,message", [
    ("overlap", "ambiguous_calendar_evidence"),
    ("uncovered", "unknown_calendar_coverage"),
    ("wrong_feed", "ambiguous_calendar_evidence"),
    ("subminute", "ambiguous_calendar_evidence"),
    ("wrong_timezone_hash", "ambiguous_calendar_evidence"),
])
def test_corrupt_evidence(tmp_path, change, message):
    doc = standard()
    path = case_dataset(tmp_path, doc)
    if change == "overlap":
        doc["spans"][1]["start"] -= MINUTE
    elif change == "uncovered":
        doc["spans"][1]["start"] += MINUTE
    elif change == "wrong_feed":
        doc["feed"] = "other/feed"
    elif change == "subminute":
        doc["spans"][1]["start"] += timedelta(seconds=30)
    else:
        doc["timezone"]["tzif_sha256"] = "0" * 64
    with pytest.raises(CalendarError, match=message):
        run_handoff(path, doc)


def test_observation_in_closure(tmp_path):
    doc = standard()
    path = case_dataset(tmp_path, doc, insert=(at_offset(46),))
    with pytest.raises(CalendarError, match="observed M1 during closure"):
        run_handoff(path, doc)


def test_partial_closure_has_missing_open_minutes(tmp_path):
    doc = standard()
    path = case_dataset(tmp_path, doc)
    doc["spans"][0]["end"] += MINUTE
    doc["spans"][1]["start"] += MINUTE
    with pytest.raises(CalendarError, match="unexpected_missing_market_data"):
        run_handoff(path, doc)


@pytest.mark.parametrize("frame", [5, 15])
def test_partial_boundaries(tmp_path, frame):
    doc = schedule([(START, at_offset(17), "open", "session"),
                    (at_offset(17), at_offset(30), "closed", "early_close"),
                    (at_offset(30), at_offset(50), "open", "session")])
    path = case_dataset(tmp_path, doc)
    with pytest.raises(CalendarError, match="partial_session_boundary"):
        run_handoff(path, doc, frame=frame)
    path = case_dataset(tmp_path, doc, cutoff=at_offset(17))
    handoff = run_handoff(path, doc, frame=frame)
    assert handoff.audit["omitted_open_m1"] == 2
    assert len(handoff.candles) == 15 // frame


@pytest.mark.parametrize("frame", [5, 15])
def test_adjacent_sessions_do_not_share_a_frame(tmp_path, frame):
    doc = schedule([(START, at_offset(17), "open", "session"),
                    (at_offset(17), at_offset(45), "open", "session")])
    with pytest.raises(CalendarError, match="partial_session_boundary"):
        run_handoff(case_dataset(tmp_path, doc), doc, frame=frame)


def repin_m1(path, data):
    (path / "M1.jsonl").write_bytes(data)
    manifest = json.loads((path / "manifest.json").read_bytes())
    manifest.pop("version")
    manifest["dataset"]["output_checksums"]["M1.jsonl"] = sha256(data)
    new = path.with_name(digest(manifest))
    (path / "manifest.json").write_bytes(json_bytes({**manifest, "version": new.name}) + b"\n")
    return path.rename(new)


@pytest.mark.parametrize("mutation,code", [
    ("duplicate", "duplicate_timestamp"),
    ("reverse", "invalid_timestamp_ordering"),
    ("availability", "invalid_m1_candle"),
    ("wrong_ohlc", "invalid_m1_candle"),
])
def test_malformed_m1(tmp_path, mutation, code):
    doc = standard()
    path = case_dataset(tmp_path, doc)
    rows = (path / "M1.jsonl").read_bytes().splitlines()
    if mutation == "duplicate":
        rows.insert(1, rows[0])
    elif mutation == "reverse":
        rows[0], rows[1] = rows[1], rows[0]
    else:
        row = json.loads(rows[0])
        if mutation == "availability":
            row["available_at_utc"] = row["bar_start_utc"]
        else:
            row["bid_high"] = "80"
        rows[0] = json_bytes(row)
    with pytest.raises(CalendarError, match=code):
        run_handoff(repin_m1(path, b"\n".join(rows) + b"\n"), doc)


def test_upstream_duplicate_receipt(tmp_path):
    doc = standard()
    path = case_dataset(tmp_path, doc, duplicate=True)
    with pytest.raises(CalendarError, match="duplicate_timestamp"):
        run_handoff(path, doc)


def test_external_pins_and_quarantine(tmp_path):
    doc = standard()
    payload = json_bytes(doc)
    pin = sha256(payload)
    path = case_dataset(tmp_path, doc)
    with pytest.raises(CalendarError, match="evidence hash mismatch"):
        load_calendar(payload + b" ", SOURCE, expected_sha256=pin)
    with pytest.raises(CalendarError, match="source bytes"):
        load_calendar(payload, SOURCE + b" ", expected_sha256=pin)
    with pytest.raises(CalendarError, match="research-only"):
        run_handoff(path, doc, mode="production")
    doc["status"] = "verified"
    with pytest.raises(CalendarError, match="no production authority"):
        run_handoff(path, doc)
    with pytest.raises(CalendarError, match="duplicate JSON key"):
        duplicate = b'{"contract":null,' + payload[1:]
        load_calendar(duplicate, SOURCE, expected_sha256=sha256(duplicate))
    doc["status"] = "synthetic"
    with pytest.raises(ValueError, match="invalid manifest"):
        prepare(path, expected_dataset_version="0" * 64, evidence=payload, source=SOURCE,
                expected_calendar_sha256=pin)
    (path / "M1.jsonl").write_bytes(b"altered")
    with pytest.raises(ValueError, match="checksum mismatch"):
        run_handoff(path, doc)


def test_deterministic_cli_and_hashes(tmp_path):
    doc = standard()
    path = case_dataset(tmp_path, doc)
    first = run_handoff(path, doc)
    second = run_handoff(case_dataset(tmp_path, doc), doc)
    assert first == second and first.audit_sha256 == second.audit_sha256
    payload = json_bytes(doc)
    evidence_file = tmp_path / "calendar.json"
    source_file = tmp_path / "source.fixture"
    evidence_file.write_bytes(payload)
    source_file.write_bytes(SOURCE)
    cli = subprocess.check_output([
        sys.executable, "-m", "tools.phase02b_int_cal", str(path), str(evidence_file),
        str(source_file), "--dataset-version", path.name, "--calendar-sha256", sha256(payload),
    ], cwd=ROOT)
    assert json.loads(cli) == {
        "audit": json.loads(json_bytes(first.audit)), "audit_sha256": first.audit_sha256,
        "csv": first.csv_bytes.decode(),
    }
    print(json.dumps({
        "fixture_m1_source": sha256((tmp_path / "input.fixture").read_bytes()),
        "fixture_calendar_source": sha256(SOURCE), "fixture_calendar_evidence": sha256(payload),
        "fixture_engine_csv": first.audit["csv_sha256"], "fixture_normalized_m1": first.audit["m1_sha256"],
        "fixture_tzif": first.audit["timezone_sha256"], "fixture_audit": first.audit_sha256,
    }, sort_keys=True))


class CalendarFixtureStrategy(Strategy):
    name = "calendar_fixture"

    def __init__(self, signals):
        self.signals = signals

    def generate(self, df):
        output = self.empty_signals(df)
        for index, stop, target in self.signals:
            if index < len(df):
                output.loc[df.index[index], ["side", "sl", "tp"]] = [1, stop, target]
        return output


def milliseconds(ts):
    return int(ts.timestamp() * 1000)


def replay_both(tmp_path, handoff, signals, **overrides):
    csv_path = tmp_path / "engine.fixture"
    csv_path.write_bytes(handoff.csv_bytes)
    cfg = dict(initial_equity=10000, spread=0, commission_per_lot=0, partial_at_r=None,
               breakeven_at_r=None, trail_at_r=None, time_stop_bars=None,
               timeframe_minutes=handoff.audit["frame"]) | overrides
    frame = load_csv(csv_path)
    result = Backtest(frame, CalendarFixtureStrategy(signals), Config(**cfg)).run()
    py = {
        "timestamps": [milliseconds(at) for at in frame.index],
        "balance": list(result.balance_curve), "equity": list(result.equity_curve),
        "trades": [{
            "entry": milliseconds(trade.entry_time), "exit": milliseconds(trade.exit_time),
            "reason": trade.exit_reason, "lot": trade.lot, "pnl": trade.pnl,
            "bars": trade.bars_held, "fills": [{
                "time": milliseconds(fill["time"]), **{key: fill[key] for key in ("price", "lot", "reason", "pnl")},
            } for fill in trade.fills],
        } for trade in result.trades],
    }
    js = json.loads(subprocess.check_output(
        ["node", str(Path(__file__).with_name("engine_probe.mjs"))],
        input=json_bytes({"csv": handoff.csv_bytes.decode(), "signals": signals, "config": cfg}),
    ))
    assert py == js
    assert py["timestamps"] == [milliseconds(bar.start) for bar in handoff.candles]
    return py


@pytest.mark.parametrize("frame", [5, 15])
def test_open_position_reopening_and_no_intermediate_liquidation(tmp_path, frame):
    doc = standard()
    reopen = doc["spans"][2]["start"]

    def prices(stamp):
        return (95, 97, 94, 96) if stamp >= reopen else (100, 101, 99, 100)

    handoff = run_handoff(case_dataset(tmp_path, doc, prices=prices), doc, frame=frame)
    results = replay_both(tmp_path, handoff, [(0, 98, 110)])
    trade, = results["trades"]
    assert trade["entry"] == milliseconds(at_offset(frame))
    assert trade["exit"] == milliseconds(reopen)
    assert trade["reason"] == "sl"
    assert trade["fills"][0]["price"] == 95
    assert results["balance"][45 // frame - 1] == 10000


def test_risk_state_continuity_and_prefix(tmp_path):
    doc = standard("scheduled", 90)
    reopen = at_offset(90)

    def prices(stamp):
        if at_offset(30) <= stamp < at_offset(45):
            return (97, 99, 96, 98)
        if stamp >= at_offset(135):
            return (108, 111, 107, 110)
        return (100, 101, 99, 100)

    path = case_dataset(tmp_path, doc, prices=prices)
    long = run_handoff(path, doc)
    short = run_handoff(case_dataset(tmp_path, doc, cutoff=reopen + 30 * MINUTE, prices=prices), doc)
    assert short.candles == long.candles[:len(short.candles)]
    signals = [(0, 98, 110), (3, 98, 110)]
    halted = replay_both(tmp_path, long, signals, daily_loss_limit_r=1)
    prefix = replay_both(tmp_path, short, signals, daily_loss_limit_r=1)
    assert prefix["trades"] == halted["trades"]
    assert prefix["equity"] == halted["equity"][:len(prefix["equity"])]
    loss, = halted["trades"]
    assert loss["pnl"] == -150 and loss["exit"] == milliseconds(at_offset(30))
    control = replay_both(tmp_path, long, signals, daily_loss_limit_r=None)
    control_prefix = replay_both(tmp_path, short, signals, daily_loss_limit_r=None)
    assert control["trades"][1]["entry"] == milliseconds(at_offset(105))
    assert control["trades"][1]["reason"] == "tp"
    assert control_prefix["trades"][1]["reason"] == "end_of_data"
    assert control_prefix["trades"][0] == control["trades"][0]


def test_calendar_rejects_partition_ending_before_declared_coverage():
    doc = standard()
    doc["coverage"]["end"] += MINUTE
    evidence = json_bytes(doc)
    with pytest.raises(CalendarError, match="calendar ends before its effective range"):
        load_calendar(evidence, SOURCE, expected_sha256=sha256(evidence), mode="research")


@pytest.mark.parametrize("field, value", [("namespace", "production"), ("synthetic", False)])
def test_handoff_rejects_publications_outside_synthetic_quarantine(tmp_path, monkeypatch, field, value):
    from tools.phase02b_int_cal import adapter

    doc = standard()
    path = case_dataset(tmp_path, doc)
    manifest = adapter.verify(path, expected_version=path.name)
    target = manifest if field == "namespace" else manifest["dataset"]["identity"]
    target[field] = value
    monkeypatch.setattr(adapter, "verify", lambda *args, **kwargs: manifest)
    with pytest.raises(CalendarError, match="production_calendar_not_verified"):
        run_handoff(path, doc)


def test_structurally_invalid_m1_row_is_rejected():
    from tools.phase02b_int_cal.adapter import ordered_m1

    with pytest.raises(CalendarError, match="expected an M1 object"):
        next(ordered_m1(b"[]", START, at_offset(1)))
