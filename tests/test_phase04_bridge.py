"""Jembatan Phase 04: trade replay 03C -> unit simulator USD 100, peta skip, kesiapan.

Semua input di sini sintetis. Tes ini menguji integrasi dan sikap fail-closed, bukan
strategi.
"""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

from xauusd.engine import CONTRACT_SIZE
from xauusd.phase04 import pipeline
from xauusd.phase04.bridge import count_nights, units_from_account
from xauusd.phase04.skipmap import CATEGORIES, NOT_AN_OPPORTUNITY, REJECTION_REASONS, SkipMap
from xauusd.phase04.synthetic import PROPOSAL_MAP, make_bridged_units, verify_bridged
from xauusd.research.market import Quote
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate
from xauusd.smallcap.units import validate_stream

ROOT = Path(__file__).resolve().parents[1]
UTC = timezone.utc
T0 = datetime(2024, 3, 5, 8, 0, tzinfo=UTC)  # Selasa


@pytest.fixture(scope="module")
def stream():
    return make_bridged_units()


@pytest.fixture
def proposal():
    return SkipMap.load(PROPOSAL_MAP)


# --- daftar alasan dikunci terhadap kode 03C ------------------------------------------

NON_REJECT = {
    # nama event, alasan exit/abaikan, fallback, resolusi, status berita, arah
    "ENTRY", "EXIT", "REJECTED", "INCOMPLETE", "QUOTE_IGNORED", "MINUTE_IGNORED", "LATE_QUOTE",
    "DATA_GAP", "STOP", "STOP_GAP", "TARGET", "TIME_STOP", "EXECUTION_COVERAGE_MISSING",
    "LATE_TICK_STOP_MODEL", "OHLC_STOP_MODEL", "TICK_ORDER_UNAVAILABLE", "TICK_OBSERVED",
    "M1_BOUNDS", "M1_OPEN_ONLY", "M1_COVERAGE_UNVERIFIED", "CLEAR", "BLOCKED", "UNKNOWN",
    "LONG", "SHORT",
}


def test_rejection_reasons_match_03c_source():
    text = "".join((ROOT / p).read_text() for p in (
        "xauusd/research/phase03c/execution.py", "xauusd/research/risk.py"))
    literals = set(re.findall(r'"([A-Z][A-Z0-9_]{3,})"', text))
    assert literals - NON_REJECT == set(REJECTION_REASONS)


def test_proposal_map_is_complete_and_unapproved(proposal):
    assert set(proposal.mapping) == set(REJECTION_REASONS)
    assert set(proposal.mapping.values()) <= set(CATEGORIES)
    assert proposal.approved is False
    with pytest.raises(PermissionError, match="D-B16-2"):
        proposal.require_for(synthetic=False)
    assert proposal.require_for(synthetic=True) is proposal


def test_skip_map_rejects_incomplete_unknown_and_unreferenced_approval(proposal):
    m = dict(proposal.mapping)
    m.pop("NEWS_BLACKOUT")
    with pytest.raises(ValueError, match="hilang"):
        SkipMap(m, approved=False)
    with pytest.raises(ValueError, match="tidak dikenal"):
        SkipMap({**proposal.mapping, "NEW_REASON": "BLACKOUT"}, approved=False)
    with pytest.raises(ValueError, match="kategori salah"):
        SkipMap({**proposal.mapping, "SUPERSEDED": "IGNORE"}, approved=False)
    with pytest.raises(ValueError, match="decision_ref"):
        SkipMap(proposal.mapping, approved=True)
    with pytest.raises(ValueError, match="tidak dikenal oleh peta"):
        proposal.category("BRAND_NEW")


def test_approved_map_file_requires_date(tmp_path, proposal):
    raw = json.loads(PROPOSAL_MAP.read_text())
    raw.update(approved=True, decision_ref="D-B16-2 owner 2027-01-02")
    path = tmp_path / "map.json"
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="approved_at"):
        SkipMap.load(path)
    raw["approved_at"] = "2027-01-02"
    path.write_text(json.dumps(raw))
    assert SkipMap.load(path).require_for(synthetic=False).approved


# --- konversi pada replay 03C sungguhan ------------------------------------------------

def test_real_replay_stream_is_valid_and_pnl_identity_holds(stream):
    validate_stream(list(stream))
    ledger = stream.ledger
    assert ledger["trades"] + sum(ledger["skips"].values()) + sum(ledger["excluded"].values()) \
        == ledger["opportunities"] > 0
    assert len({u.fold for u in stream}) >= 3


def test_bridge_reproduces_03c_executable_pnl():
    from xauusd.phase04.synthetic import DEFAULTS, ROOT as R, _replay, load_config, load_strategy
    from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
    from xauusd.research.synthetic import START

    config = load_config()
    cfg = load_strategy(R / "configs" / config["strategy_config"])
    for scenario, strategy in (("bullish_reclaim", "S01"), ("bearish_reclaim", "S01")):
        rows = scenario_inputs(START, DEFAULTS["timeframe"], scenario=scenario)
        run = _replay(cfg, config["execution"], DEFAULTS["timeframe"], strategy, rows)
        quotes = [r.event for r in rows if type(r.event) is Quote]
        units, ledger = units_from_account(run, quotes, SkipMap.load(PROPOSAL_MAP), segment=0, fold=0,
                                           rollover_hour_utc=22, triple_weekday=2)
        trades = [u for u in units if not u.skip_reason]
        assert len(trades) == len(run.trades) == ledger.trades >= 1
        entries = {e["trade_id"]: e for e in run.events if e["event"] == "ENTRY"}
        for unit, trade in zip(trades, run.trades):
            lot = entries[trade["trade_id"]]["plan"]["lot"]
            s = unit.side
            entry_side = unit.entry_mid + s * unit.entry_spread / 2
            exit_side = unit.exit_mid - s * unit.exit_spread / 2
            assert s * (exit_side - entry_side) * lot * CONTRACT_SIZE == pytest.approx(
                trade["executable_gross"], abs=1e-6)
            assert unit.stop == entries[trade["trade_id"]]["plan"]["sl"]


# --- konversi pada akun buatan (jalur yang tidak muncul di fixture) ---------------------

def _signal(stamp, direction="LONG"):
    return SimpleNamespace(timestamp=stamp, entry_at=stamp, direction=direction)


def _quotes(*rows):
    return [Quote(T0 + timedelta(minutes=m), bid, ask) for m, bid, ask in rows]


def _account(*, exit_reason="STOP", fallback=None, ambiguous=False, exit_price=98.0, mae=None,
             mfe=0.5, rejected=(), incomplete=False, finished=True, extra_signals=0):
    """Long 0,01 lot di ask 100,2 (slippage 0), SL 98, TP 103,5."""
    lot, ref = 0.01, 100.2
    size = lot * CONTRACT_SIZE
    sig = _signal(T0 - timedelta(minutes=15))
    entry = dict(event="ENTRY", trade_id=1, observed_at=T0.isoformat(), direction="LONG",
                 signal_timestamp=sig.timestamp.isoformat(),
                 plan=dict(reference_price=ref, sl=98.0, tp=103.5, lot=lot))
    trade = dict(trade_id=1, direction="LONG", opened=T0, closed=T0 + timedelta(minutes=30),
                 executable_gross=(exit_price - ref) * size,
                 mae=(min(exit_price, 99.9) - ref) * size if mae is None else mae, mfe=mfe)
    events = [entry, dict(event="EXIT", trade_id=1, reason=exit_reason, fallback=fallback,
                          ambiguous=ambiguous, observed_at=trade["closed"].isoformat())]
    signals = [sig]
    for i, reason in enumerate(rejected):
        s = _signal(T0 + timedelta(minutes=45 + 15 * i), "SHORT")
        signals.append(s)
        events.append(dict(event="REJECTED", reason=reason, signal_timestamp=s.timestamp.isoformat(),
                           observed_at=(s.timestamp + timedelta(minutes=1)).isoformat()))
    if incomplete:
        s = _signal(T0 + timedelta(hours=3))
        signals.append(s)
        events.append(dict(entry, trade_id=2, observed_at=(T0 + timedelta(hours=3, minutes=1)).isoformat(),
                           signal_timestamp=s.timestamp.isoformat()))
        events.append(dict(event="INCOMPLETE", reason="INPUT_ENDED_OPEN", trade_id=2, direction=s.direction,
                           signal_timestamp=s.timestamp.isoformat(),
                           observed_at=(s.timestamp + timedelta(minutes=2)).isoformat()))
    signals += [_signal(T0 + timedelta(days=1, minutes=i)) for i in range(extra_signals)]
    return SimpleNamespace(finished=finished, events=events, trades=[trade], signals=signals)


QUOTES = _quotes((0, 100.0, 100.2), (15, 99.0, 99.3), (30, 97.9, 98.1))


def _convert(account, quotes=QUOTES, skip_map=None):
    return units_from_account(account, quotes, skip_map or SkipMap.load(PROPOSAL_MAP), segment=0, fold=0,
                              rollover_hour_utc=22, triple_weekday=2)


def test_stop_gap_becomes_stop_and_marks_wrap_conservatively():
    units, ledger = _convert(_account(exit_reason="STOP_GAP", exit_price=97.9))
    (u,) = units
    assert u.exit_reason == "STOP" and not u.censored
    assert u.entry_mid == pytest.approx(100.1) and u.entry_spread == pytest.approx(0.2)
    assert u.adverse_spread == pytest.approx(0.3)  # spread terlebar selama posisi terbuka
    assert u.adverse_mid - u.adverse_spread / 2 <= u.stop  # LOW-1b
    assert u.adverse_mid <= min(u.entry_mid, u.exit_mid) and u.favorable_mid >= max(u.entry_mid, u.exit_mid)
    assert ledger.source_reasons == {"EXIT:STOP_GAP": 1}


def test_target_and_censoring_flags():
    (u,), _ = _convert(_account(exit_reason="TARGET", exit_price=103.5, mae=-0.5, mfe=3.3))
    assert u.exit_reason == "TARGET" and not u.censored
    (u,), led = _convert(_account(fallback="OHLC_STOP_MODEL"))
    assert u.censored and led.censored == 1
    (u,), _ = _convert(_account(exit_reason="STOP", ambiguous=True))
    assert u.censored


def test_rejections_map_to_skips_and_exclusions():
    units, ledger = _convert(_account(rejected=("NEWS_BLACKOUT", "POSITION_RESERVED_AT_QUOTE", "SUPERSEDED"),
                                      incomplete=True))
    validate_stream(units)
    assert [u.skip_reason for u in units] == ["", "BLACKOUT", "EXPOSURE_CAP", "MISSING_EVIDENCE"]
    assert ledger.excluded == {"SUPERSEDED": 1}
    assert ledger.skips == {"BLACKOUT": 1, "EXPOSURE_CAP": 1, "MISSING_EVIDENCE": 1}
    assert ledger.opportunities == 5 == ledger.trades + 3 + 1
    assert units[1].side == -1 and units[1].exit_reason == "SKIPPED"
    assert all(u.skip_reason or True for u in units)
    assert NOT_AN_OPPORTUNITY not in {u.skip_reason for u in units}


@pytest.mark.parametrize("kw, match", [
    (dict(finished=False), "finish"),
    (dict(extra_signals=1), "pembukuan peluang"),
    (dict(rejected=("TOTALLY_NEW",)), "tidak dikenal oleh peta"),
])
def test_fail_closed_on_inconsistent_accounts(kw, match):
    with pytest.raises(ValueError, match=match):
        _convert(_account(**kw))


def test_missing_entry_quote_is_refused():
    with pytest.raises(ValueError, match="quote entry"):
        _convert(_account(), quotes=QUOTES[1:])


def test_count_nights_weekdays_weekend_and_triple():
    tue = datetime(2024, 3, 5, 10, tzinfo=UTC)
    kw = dict(rollover_hour_utc=22, triple_weekday=2)
    assert count_nights(tue, tue + timedelta(hours=1), **kw) == 0
    assert count_nights(tue, tue + timedelta(hours=12), **kw) == 1          # Selasa 22:00
    assert count_nights(tue, tue + timedelta(days=1, hours=12), **kw) == 4  # + Rabu triple
    fri = datetime(2024, 3, 8, 10, tzinfo=UTC)
    assert count_nights(fri, fri + timedelta(days=3, hours=1), **kw) == 1   # hanya Jumat
    with pytest.raises(ValueError):
        count_nights(tue, tue, rollover_hour_utc=24, triple_weekday=2)


# --- bukti asal sintetis --------------------------------------------------------------

def test_bridged_stream_is_accepted_only_with_provenance(stream):
    rep = evaluate(stream, ILLUSTRATIVE_SPEC, paths=50, synthetic=True)
    assert rep["label"].startswith("SYNTHETIC")
    assert rep["synthetic"]["generator"].startswith("xauusd.phase04.synthetic")
    with pytest.raises(PermissionError):
        evaluate(list(stream), ILLUSTRATIVE_SPEC, paths=50, synthetic=True)


def test_tampered_bridged_stream_is_refused(stream):
    from dataclasses import replace

    from xauusd.phase04.synthetic import BridgedSyntheticStream

    bad = list(stream)
    bad[0] = replace(bad[0], exit_mid=bad[0].exit_mid + 1)
    forged = BridgedSyntheticStream(bad, stream.params, stream.digest, stream.ledger)
    with pytest.raises(PermissionError, match="berubah"):
        verify_bridged(forged)


def test_non_synthetic_evaluation_still_refused(stream):
    with pytest.raises(PermissionError, match="belum qualified"):
        evaluate(list(stream), ILLUSTRATIVE_SPEC, paths=50, synthetic=False)


# --- kesiapan --------------------------------------------------------------------------

def test_readiness_default_is_blocked_with_exit_3(capsys):
    assert pipeline.main(["kesiapan"]) == 3
    out = capsys.readouterr().out
    assert "BELUM SIAP" in out and out.count("BLOCKED") == 6


def _owner_files(tmp_path, *, window_end="2023-01-01"):
    data = tmp_path / "ticks.csv"
    data.write_text("synthetic placeholder\n")
    digest = pipeline._sha256(data)
    manifest = dict(qualified=True, reviewer_independent=True, files={"ticks.csv": digest})
    (tmp_path / "data.json").write_text(json.dumps(manifest))
    (tmp_path / "cal.json").write_text(json.dumps(manifest))
    auth = dict(scope=pipeline.AUTH_SCOPE, authorized_by="owner", decision_ref="D-P04",
                authorized_at="2027-01-05", development_window_end=window_end, holdout_access=False)
    (tmp_path / "auth.json").write_text(json.dumps(auth))
    raw = json.loads(PROPOSAL_MAP.read_text())
    raw.update(approved=True, approved_at="2027-01-05", decision_ref="D-B16-2")
    (tmp_path / "map.json").write_text(json.dumps(raw))
    return dict(authorization=tmp_path / "auth.json", data_manifest=tmp_path / "data.json",
                calendar_manifest=tmp_path / "cal.json", skip_map=tmp_path / "map.json")


def test_readiness_owner_files_pass_but_code_gate_stays_closed(tmp_path):
    rep = pipeline.readiness(**_owner_files(tmp_path))
    status = {r["id"]: r["status"] for r in rep["checks"]}
    assert status == dict(P1="PASS", P2="PASS", P3="PASS", P4="PASS", P5="BLOCKED", P6="BLOCKED", P7="PASS")
    assert rep["ready"] is False


def test_readiness_refuses_holdout_window_and_tampered_data(tmp_path):
    files = _owner_files(tmp_path, window_end="2025-06-01")
    assert pipeline.check_authorization(files["authorization"])[0] == "BLOCKED"
    (tmp_path / "ticks.csv").write_text("changed\n")
    status, why = pipeline.check_manifest(files["data_manifest"], "data")
    assert status == "BLOCKED" and "sha256" in why


def test_synthetic_pipeline_writes_labelled_report(tmp_path):
    rep = pipeline.run_synthetic(tmp_path, paths=50, params={"reps": 1})
    assert rep["phase04_status"] == "IMPLEMENTED — AWAITING VALIDATION"
    md = (tmp_path / "phase04_sintetis.md").read_text()
    assert "SYNTHETIC" in md and "BUKAN bukti edge" in md
