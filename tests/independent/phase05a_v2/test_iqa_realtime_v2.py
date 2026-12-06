"""Independent QA suite for Phase 05A realtime execution contract v2.

Target: candidate 16fe479b3c2d280f906d64a4cee2e32996ab92f6 (codex/phase-05a-latency-v2).
Run from the root of a checkout of that candidate with this file's directory on the
command line; see ../README.md. The suite is synthetic/offline only: no broker, no MT5
terminal, no historical data, no orders.

Only the warm synthetic fixture builders (warm_input/warm_processor/publish/entry_quote)
are borrowed from the candidate's own tests so the warm-up state is identical to the
state the implementer reported on. Every oracle and assertion below is independent.
"""

from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import threading

ROOT = Path.cwd()
sys.path[:0] = [str(ROOT / "tests" / "realtime"), str(ROOT)]

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import test_phase_05a_latency_v2 as fx  # noqa: E402  (fixture builders only)
from test_realtime import SOURCE, factory, simple_stream  # noqa: E402
from xauusd.realtime import __main__ as cli  # noqa: E402
from xauusd.realtime.adapters import event_for, synthetic_gates, synthetic_instrument  # noqa: E402
from xauusd.realtime.api import create_app  # noqa: E402
from xauusd.realtime.api_v2 import create_v2_app  # noqa: E402
from xauusd.realtime.execution_v2 import ExecutionContract, ProcessorV2, load_contract  # noqa: E402
from xauusd.realtime.gates import NewsSnapshot  # noqa: E402
from xauusd.realtime.models import MarketEvent, Policy, approved_config, load_policy  # noqa: E402
from xauusd.realtime.storage import Journal, ReconciliationError  # noqa: E402
from xauusd.research.market import UTC  # noqa: E402

US = timedelta(microseconds=1)
S = 1_000_000  # microseconds per second
BUY, SELL = fx.BUY, fx.SELL
CASES = pytest.mark.parametrize("case", (BUY, SELL), ids=("BUY-M5", "SELL-M15"))


# ---------------------------------------------------------------- independent oracle
def oracle(pub_us, transport_us, *, deadline_us=5 * S, max_pub_us=5 * S, max_transport_us=5 * S):
    """Contract v2 as written in docs/PHASE_05A_LATENCY_V2_SPEC.md, derived independently.

    The quote is formed exactly at publication (market_at == published_at) and received
    after `transport_us`. Entry deadline is exclusive on received time; transport limit is
    inclusive; publication at or after the deadline can never be eligible.
    """
    if pub_us > max_pub_us:
        return "CANDLE_PUBLICATION_DELAY"
    if pub_us >= deadline_us:
        return "ENTRY_DEADLINE_ELAPSED"
    if pub_us + transport_us >= deadline_us:
        return "ENTRY_QUOTE_MISSING"
    if transport_us > max_transport_us:  # unreachable while transport limit == window
        return "QUOTE_TRANSPORT_DELAY"
    return None


def fresh(case):
    return deepcopy(fx.warm_processor(case))


def entry_of(process, case):
    return process.entries[case[0], "S01"]


def codes(result):
    return [item["code"] for item in result.audit]


def run_cell(case, pub_us, transport_us):
    process = fresh(case)
    row = fx.publish(process, case, pub_us)
    entry = entry_of(process, case)
    result = process.apply(fx.entry_quote(case, row["published_at"], transport_us))
    return row, entry, result


# ---------------------------------------------------------------- Track A: reported matrix
REPORTED = fx.DELAYS


def test_reported_76_of_162_is_reproduced_by_independent_oracle():
    eligible = sum(oracle(p, t) is None for p in REPORTED for t in REPORTED) * 2
    assert len(REPORTED) ** 2 * 2 == 162
    assert eligible == 76


@CASES
@pytest.mark.parametrize("pub_us", REPORTED)
@pytest.mark.parametrize("transport_us", REPORTED)
def test_reported_matrix_matches_oracle(case, pub_us, transport_us):
    row, entry, result = run_cell(case, pub_us, transport_us)
    expected = oracle(pub_us, transport_us)
    assert entry.reason == expected
    assert (entry.plan is not None) == (expected is None)
    assert row["entry_deadline"] == row["candle_closed_at"] + 5 * S * US


# Cells absent from the implementer matrix, concentrated on the deadline diagonal.
EXTRA = [(2_500_000, 2_499_999), (2_500_000, 2_500_000), (4_999_998, 1), (4_999_998, 2),
         (1, 4_999_998), (3, 4_999_997), (3, 4_999_996), (0, 4_999_999), (4_999_999, 0)]


@CASES
@pytest.mark.parametrize(("pub_us", "transport_us"), EXTRA)
def test_deadline_diagonal_outside_reported_matrix(case, pub_us, transport_us):
    _, entry, _ = run_cell(case, pub_us, transport_us)
    assert entry.reason == oracle(pub_us, transport_us)


# ---------------------------------------------------------------- Track B: clock integrity
@CASES
def test_quote_received_exactly_at_deadline_cannot_validate(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    deadline = row["entry_deadline"]
    quote = replace(fx.entry_quote(case, deadline - US), received_at=deadline)
    process.apply(quote)
    entry = entry_of(process, case)
    assert entry.plan is None and entry.reason == "ENTRY_QUOTE_MISSING"


@CASES
def test_eligible_signal_expires_at_exact_expiry_not_one_us_before(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    process.apply(fx.entry_quote(case, row["published_at"], 1, sequence="1"))
    entry = entry_of(process, case)
    assert entry.plan is not None and entry.reason is None
    process.apply(event_for(SOURCE, "HEARTBEAT", entry.expires_at - US))
    assert entry.reason is None
    process.apply(event_for(SOURCE, "HEARTBEAT", entry.expires_at))
    assert entry.reason == "ENTRY_WINDOW_EXPIRED"


@CASES
@pytest.mark.parametrize("stage", ("pending", "eligible"))
def test_backward_arrival_clock_faults_and_never_revives(case, stage):
    process = fresh(case)
    row = fx.publish(process, case, 1_000_000)
    entry = entry_of(process, case)
    if stage == "eligible":
        process.apply(fx.entry_quote(case, row["published_at"], 1, sequence="1"))
        assert entry.plan is not None
    regress = replace(fx.entry_quote(case, row["published_at"], 0, sequence="2"),
                      received_at=process.clock - US, market_at=process.clock - 2 * US)
    result = process.apply(regress)
    assert "ARRIVAL_CLOCK_REGRESSION" in codes(result)
    assert entry.reason == "ARRIVAL_CLOCK_REGRESSION"
    process.apply(fx.entry_quote(case, process.clock, 1, sequence="3"))
    assert entry.reason == "ARRIVAL_CLOCK_REGRESSION"


@CASES
def test_equal_arrival_timestamp_is_not_a_regression(case):
    process = fresh(case)
    row = fx.publish(process, case, 100)
    same = fx.entry_quote(case, row["published_at"], 0, sequence="1")
    assert same.received_at == process.clock
    result = process.apply(same)
    assert "ARRIVAL_CLOCK_REGRESSION" not in codes(result)
    assert entry_of(process, case).plan is not None


@CASES
def test_forward_clock_jump_past_heartbeat_timeout_fails_closed(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    timeout = timedelta(seconds=load_policy().heartbeat_timeout_seconds)
    jump = fx.entry_quote(case, row["published_at"] + timeout, 0)
    result = process.apply(jump)
    entry = entry_of(process, case)
    assert entry.plan is None and entry.reason in ("ENTRY_QUOTE_MISSING", "HEARTBEAT_TIMEOUT")
    assert "HEARTBEAT_TIMEOUT" in codes(result)


@CASES
def test_forward_clock_jump_inside_window_is_indistinguishable(case):
    """Documented limitation: a forward wall-clock step of < window is not detectable."""
    process = fresh(case)
    row = fx.publish(process, case, 0)
    process.apply(fx.entry_quote(case, row["published_at"] + 4_999_998 * US, 1))
    assert entry_of(process, case).plan is not None


def test_market_clock_ahead_of_receipt_is_rejected_at_construction():
    at = datetime(2026, 3, 29, 7, 10, tzinfo=UTC)
    with pytest.raises(ValueError):
        MarketEvent("QUOTE", at, "P", "XAUUSD", market_at=at + US, bid=1.0, ask=1.0)
    MarketEvent("QUOTE", at, "P", "XAUUSD", market_at=at, bid=1.0, ask=1.0)


@pytest.mark.parametrize("stamp", (datetime(2026, 3, 29, 7, 10), "2026-03-29T07:10:00Z"))
def test_naive_or_untyped_timestamps_rejected(stamp):
    with pytest.raises((ValueError, TypeError, AttributeError)):
        MarketEvent("HEARTBEAT", stamp, "P", "XAUUSD")


def test_non_utc_offsets_normalize_to_same_instant():
    from zoneinfo import ZoneInfo
    local = datetime(2026, 3, 29, 10, 10, tzinfo=ZoneInfo("Etc/GMT-3"))
    event = MarketEvent("HEARTBEAT", local, "P", "XAUUSD")
    assert event.received_at == datetime(2026, 3, 29, 7, 10, tzinfo=UTC)
    assert event.received_at.utcoffset() == timedelta(0)


@CASES
def test_quote_formed_before_publication_is_never_first_quote(case):
    process = fresh(case)
    row = fx.publish(process, case, 2_000)
    early = replace(fx.entry_quote(case, row["published_at"] - US, 0, sequence="1"),
                    received_at=row["published_at"] + US)
    process.apply(early)
    entry = entry_of(process, case)
    assert entry.first_quote is None and entry.reason is None


@CASES
def test_quote_received_before_publication_with_equal_stamp_is_not_used(case):
    process = fresh(case)
    _, strict = fx.warm_input(case)
    at = strict.timestamp + 300 * US
    process.apply(fx.entry_quote(case, at, 0, sequence="1"))
    fx.publish(process, case, 300)
    assert entry_of(process, case).first_quote is None


@CASES
def test_out_of_order_after_validation_invalidates(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    process.apply(fx.entry_quote(case, row["published_at"], 10, sequence="5"))
    entry = entry_of(process, case)
    assert entry.plan is not None
    process.apply(fx.entry_quote(case, row["published_at"], 20, sequence="3"))
    assert entry.reason == "QUOTE_OUT_OF_ORDER"


@CASES
def test_quote_for_sealed_minute_faults(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    stale = replace(fx.entry_quote(case, row["candle_closed_at"] - S * US, 0),
                    received_at=row["published_at"] + 10 * US)
    result = process.apply(stale)
    assert "QUOTE_AFTER_SEAL" in codes(result)
    assert entry_of(process, case).reason == "QUOTE_AFTER_SEAL"


@CASES
def test_transport_limit_inclusive_at_5s_and_fault_above(case):
    # Probe the transport limit on a heartbeat-sealed minute away from any entry window.
    for extra_us, faults in ((5 * S, False), (5 * S + 1, True)):
        process = fresh(case)
        row = fx.publish(process, case, 0)
        market = row["published_at"] + 10 * S * US
        process.apply(event_for(SOURCE, "HEARTBEAT", market))
        result = process.apply(fx.entry_quote(case, market, extra_us, sequence="9"))
        assert ("QUOTE_TRANSPORT_DELAY" in codes(result)) is faults


def _walk(process, case, row, seconds):
    for index, second in enumerate(seconds):
        at = row["candle_closed_at"] + timedelta(seconds=second)
        process.apply(replace(fx.entry_quote(case, at, 0, sequence=str(100 + index)), received_at=at))


@CASES
def test_missing_heartbeat_watermark_faults(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    _walk(process, case, row, range(10, 120, 10))  # <30 s steps: no STALE fault; next minute buffered unsealed
    result = process.apply(event_for(SOURCE, "HEARTBEAT", row["candle_closed_at"] + timedelta(seconds=121)))
    assert "MISSING_HEARTBEAT_WATERMARK" in codes(result)
    assert "HEARTBEAT_TIMEOUT" not in codes(result)


@CASES
def test_quote_skipping_a_minute_faults(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    _walk(process, case, row, range(10, 120, 10))
    skip = row["candle_closed_at"] + timedelta(seconds=125)
    result = process.apply(replace(fx.entry_quote(case, skip, 0, sequence="200"), received_at=skip))
    assert "MISSING_HEARTBEAT_WATERMARK" in codes(result)


# ---------------------------------------------------------------- Track D: signal safety
@CASES
@pytest.mark.parametrize("drift", (-0.01, 0.01))
def test_any_price_drift_rejected(case, drift):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    process.apply(fx.entry_quote(case, row["published_at"], 1, drift=drift))
    entry = entry_of(process, case)
    assert entry.plan is None and entry.reason == "ENTRY_PRICE_DRIFT"


@CASES
def test_spread_widening_rejected(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    entry = entry_of(process, case)
    spread = round(entry.atr * approved_config().max_spread_atr + 0.05, 2)
    process.apply(fx.entry_quote(case, row["published_at"], 1, spread=spread))
    assert entry.plan is None and entry.reason == "SPREAD_ATR_LIMIT"


@CASES
@pytest.mark.parametrize("kind", ("DISCONNECTED", "CONNECTED", "CONNECTING", "STOPPED", "FAULT"))
def test_connection_events_invalidate_and_reconnect_does_not_revive(case, kind):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    process.apply(fx.entry_quote(case, row["published_at"], 1, sequence="1"))
    entry = entry_of(process, case)
    assert entry.plan is not None
    at = process.clock + US
    process.apply(event_for(SOURCE, kind, at))
    assert entry.reason is not None
    process.apply(event_for(SOURCE, "CONNECTED", at + US))
    process.apply(fx.entry_quote(case, at + 2 * US, 0, sequence="2"))
    assert entry.reason is not None


@CASES
def test_unverified_stream_cannot_validate(case):
    process = fresh(case)
    process.instrument = replace(process.instrument, stream_verified=False)
    row = fx.publish(process, case, 0)
    assert "UNVERIFIED_MARKET_STREAM" in row["reason_codes"]
    process.apply(fx.entry_quote(case, row["published_at"], 1))
    assert entry_of(process, case).plan is None


@CASES
def test_unverified_stream_after_publication_invalidates_pending(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    process.instrument = replace(process.instrument, stream_verified=False)
    process.apply(fx.entry_quote(case, row["published_at"], 1))
    entry = entry_of(process, case)
    assert entry.plan is None and entry.reason == "UNVERIFIED_MARKET_STREAM"


@CASES
@pytest.mark.parametrize("news", ("unknown", "blackout"))
def test_news_loss_or_blackout_at_quote_time_invalidates(case, news):
    from xauusd.research.calendar import Closure
    process = fresh(case)
    row = fx.publish(process, case, 0)
    start = row["published_at"] - timedelta(hours=1)
    coverage = synthetic_gates()[1].coverage
    process.news = (NewsSnapshot("IQA_UNKNOWN") if news == "unknown" else NewsSnapshot(
        "IQA_BLACKOUT", coverage, (Closure(start, start + timedelta(hours=2), start - timedelta(hours=1)),)))
    process.risk.news = process.news
    process.apply(fx.entry_quote(case, row["published_at"], 1))
    entry = entry_of(process, case)
    assert entry.plan is None
    assert entry.reason in ("NEWS_UNAVAILABLE", "NEWS_BLACKOUT")


@pytest.mark.parametrize("override", [
    {"entry_window_seconds": 6}, {"entry_window_seconds": 4}, {"entry_window_seconds": 5.0},
    {"entry_window_seconds": True}, {"entry_window_seconds": "5"},
    {"max_quote_transport_delay_seconds": 10}, {"max_candle_publication_delay_seconds": 0},
    {"entry_drift_policy": "TOLERANCE_0_05"}, {"coverage_protocol": "BROKER_STREAM"},
    {"execution_contract_version": "2.0.1"}, {"execution_contract_version": "1.0.0"},
])
def test_malformed_contract_rejected(tmp_path, override):
    values = json.loads((ROOT / "configs/phase_05a.v2.json").read_text())
    values.update(override)
    path = tmp_path / "c.json"
    path.write_text(json.dumps(values))
    with pytest.raises((ValueError, TypeError)):
        load_contract(path)


@pytest.mark.parametrize("mutation", ("missing", "extra"))
def test_contract_with_missing_or_extra_keys_rejected(tmp_path, mutation):
    values = json.loads((ROOT / "configs/phase_05a.v2.json").read_text())
    if mutation == "missing":
        values.pop("entry_window_seconds")
    else:
        values["allow_live"] = True
    path = tmp_path / "c.json"
    path.write_text(json.dumps(values))
    with pytest.raises((ValueError, TypeError)):
        load_contract(path)


def test_processor_v2_refuses_live_source_and_modified_policy():
    calendar, news = synthetic_gates()
    live = replace(synthetic_instrument("BROKER"), synthetic=False)
    with pytest.raises(ValueError):
        ProcessorV2(live, load_policy(), approved_config(), calendar, news)
    tampered = replace(load_policy(), heartbeat_timeout_seconds=60)
    with pytest.raises(ValueError):
        ProcessorV2(SOURCE, tampered, approved_config(), calendar, news)
    with pytest.raises(ValueError):
        ExecutionContract(**{**load_contract().__dict__, "entry_window_seconds": 60})


def test_cli_cannot_route_mt5_into_v2(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["realtime", "mt5", "--db", "x.db", "--symbol", "GOLD",
                                      "--execution-contract", "v2"])
    with pytest.raises(SystemExit) as raised:
        cli.main()
    assert raised.value.code != 0
    live = replace(synthetic_instrument("BROKER"), synthetic=False, stream_verified=False)
    make = cli.processor_factory(live, synthetic=False, execution_contract="v2")
    with pytest.raises(ValueError):
        make()


def test_realtime_package_has_no_order_routing_symbols():
    pattern = re.compile(r"order_send|order_check|positions_get|TRADE_ACTION|ORDER_TYPE|order_calc")
    hits = [str(path) for path in (ROOT / "xauusd/realtime").rglob("*.py")
            if pattern.search(path.read_text(encoding="utf-8"))]
    assert hits == []


# ---------------------------------------------------------------- journal / API fixtures
@pytest.fixture(scope="session")
def warm_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("warm") / "buy.db"
    prefix, _ = fx.warm_input(BUY)
    with Journal(path, fx.make_v2()) as journal:
        for event in prefix:
            journal.append(event)
    return path


@pytest.fixture
def journal_copy(warm_db, tmp_path):
    target = tmp_path / "j.db"
    shutil.copy(warm_db, target)
    return target


def heartbeat(case, delay_us):
    _, strict = fx.warm_input(case)
    return event_for(SOURCE, "HEARTBEAT", strict.timestamp + delay_us * US)


def latest_row(database, at):
    client = TestClient(create_v2_app(database, clock=lambda: at))
    response = client.get(fx.LATEST)
    assert response.status_code == 200, response.text
    row, = response.json()["items"]
    return row


def test_api_observation_clock_decides_actionability(journal_copy):
    with Journal(journal_copy, fx.make_v2()) as journal:
        journal.append(heartbeat(BUY, 1_000_000))
        published = journal.processor.clock
        deadline = journal.processor.entries["M5", "S01"].expires_at
        journal.append(replace(fx.entry_quote(BUY, published, 0), received_at=deadline - US))
        assert journal.processor.entries["M5", "S01"].plan is not None
    # Validated by received_at < deadline; actionability judged against observation clock.
    assert latest_row(journal_copy, deadline - US)["current_eligibility"] == "ELIGIBLE"
    assert latest_row(journal_copy, deadline - US)["remaining_entry_window_us"] == 1
    for later in (deadline, deadline + US, deadline + timedelta(hours=1)):
        row = latest_row(journal_copy, later)
        assert row["current_eligibility"] == "EXPIRED"
        assert row["validated_executable_reference"] is None and row["remaining_entry_window_us"] == 0
    row = latest_row(journal_copy, published - US)
    assert row["current_eligibility"] == "INVALIDATED"
    assert row["invalidation_reason"] == "OBSERVATION_CLOCK_BEHIND"


def test_restart_reconstructs_pending_and_late_resume_is_stale(journal_copy):
    with Journal(journal_copy, fx.make_v2()) as journal:
        journal.append(heartbeat(BUY, 0))
        before = deepcopy(journal.processor.entries["M5", "S01"])
        offset = journal.offset
    with Journal(journal_copy, fx.make_v2()) as journal:
        after = journal.processor.entries["M5", "S01"]
        assert (after.signal_id, after.reason, after.plan, after.expires_at) == \
               (before.signal_id, before.reason, before.plan, before.expires_at)
        assert journal.offset == offset
        late = journal.processor.clock + timedelta(seconds=60)
        journal.append(replace(fx.entry_quote(BUY, late, 0), received_at=late))
        assert after.plan is None and after.reason is not None


def test_duplicate_is_idempotent_and_conflict_faults(journal_copy):
    with Journal(journal_copy, fx.make_v2()) as journal:
        journal.append(heartbeat(BUY, 0))
        entry = journal.processor.entries["M5", "S01"]
        published = journal.processor.clock
        first = fx.entry_quote(BUY, published, 5, sequence="7")
        journal.append(first)
        offset, order = journal.offset, journal.processor.event_order
        assert journal.append(first) is False
        assert (journal.offset, journal.processor.event_order) == (offset, order)
        assert entry.plan is not None and entry.reason is None
        conflict = replace(first, bid=first.bid - 0.5, ask=first.ask - 0.5, received_at=first.received_at + US)
        journal.append(conflict)
        assert entry.reason is not None


def test_second_writer_cannot_advance_shared_journal(journal_copy):
    with Journal(journal_copy, fx.make_v2()) as one, Journal(journal_copy, fx.make_v2()) as two:
        one.append(heartbeat(BUY, 0))
        with pytest.raises(ReconciliationError):
            two.append(heartbeat(BUY, 10))


def test_concurrent_readers_never_see_actionable_after_deadline(journal_copy):
    with Journal(journal_copy, fx.make_v2()) as journal:
        journal.append(heartbeat(BUY, 0))
        published = journal.processor.clock
        deadline = journal.processor.entries["M5", "S01"].expires_at
    observed, errors = [], []
    clock = {"now": deadline}

    def reader():
        client = TestClient(create_v2_app(journal_copy, clock=lambda: clock["now"]))
        for _ in range(25):
            response = client.get(fx.LATEST)
            if response.status_code != 200:
                errors.append(response.status_code)
                continue
            observed.append(response.json()["items"][0]["current_eligibility"])

    threads = [threading.Thread(target=reader) for _ in range(4)]
    for thread in threads:
        thread.start()
    with Journal(journal_copy, fx.make_v2()) as journal:
        for index in range(40):
            journal.append(fx.entry_quote(BUY, published, 1 + index, sequence=str(index + 1)))
    for thread in threads:
        thread.join()
    assert errors == []
    assert observed and "ELIGIBLE" not in observed and "PENDING" not in observed


def test_api_versions_do_not_cross_read(tmp_path):
    v1, v2 = tmp_path / "v1.db", tmp_path / "v2.db"
    with Journal(v1, factory()) as journal:
        for event in simple_stream():
            journal.append(event)
    with Journal(v2, fx.make_v2()) as journal:
        for event in simple_stream():
            journal.append(event)
    at = datetime(2026, 3, 26, 0, 1, 1, tzinfo=UTC)
    assert TestClient(create_v2_app(v1, clock=lambda: at)).get(fx.LATEST).status_code == 503
    v1_latest = "/api/v1/signals/latest?timeframe=M5&strategy_id=S01"
    assert TestClient(create_app(v2, clock=lambda: at)).get(v1_latest).status_code == 503
    with pytest.raises(ReconciliationError):
        Journal(v1, fx.make_v2())


@pytest.mark.parametrize("method", ("post", "put", "patch", "delete"))
def test_v2_api_is_read_only(tmp_path, method):
    path = tmp_path / "v2.db"
    with Journal(path, fx.make_v2()) as journal:
        for event in simple_stream():
            journal.append(event)
    client = TestClient(create_v2_app(path))
    assert getattr(client, method)(fx.LATEST).status_code == 405


def test_tampered_checkpoint_eligibility_is_not_served(journal_copy):
    with Journal(journal_copy, fx.make_v2()) as journal:
        journal.append(heartbeat(BUY, 0))
        published = journal.processor.clock
        journal.append(fx.entry_quote(BUY, published, 1, sequence="1"))
    connection = sqlite3.connect(journal_copy)
    market = json.loads(connection.execute("SELECT market FROM checkpoint").fetchone()[0])
    for item in market["entries"].values():
        item["reason"] = None
        if item["candidate_entry_plan"]:
            item["candidate_entry_plan"]["lot"] = 99.0
    connection.execute("UPDATE checkpoint SET market = ?", (json.dumps(market),))
    connection.commit()
    connection.close()
    with pytest.raises(ReconciliationError):
        Journal(journal_copy, fx.make_v2())


@pytest.mark.xfail(strict=True, reason="RT2-IQA-03: read-only API trusts the mutable checkpoint projection")
def test_api_rejects_tampered_checkpoint_eligibility(journal_copy):
    with Journal(journal_copy, fx.make_v2()) as journal:
        journal.append(heartbeat(BUY, 0))
        published = journal.processor.clock
        journal.append(fx.entry_quote(BUY, published, 1, drift=0.5))  # adverse drift: invalidated
        assert journal.processor.entries["M5", "S01"].reason == "ENTRY_PRICE_DRIFT"
    connection = sqlite3.connect(journal_copy)
    market = json.loads(connection.execute("SELECT market FROM checkpoint").fetchone()[0])
    for item in market["entries"].values():
        if item["reason"] == "ENTRY_PRICE_DRIFT":
            ask = item["first_quote"]["ask"]
            item["reason"] = None
            item["candidate_entry_plan"] = {
                "reference_price": ask, "sl": ask - 5, "tp": ask + 10, "stop_distance": 5.0,
                "equity": 10_000.0, "budget_usd": 25.0, "planned_loss_usd": 25.0, "lot": 0.05}
    connection.execute("UPDATE checkpoint SET market = ?", (json.dumps(market),))
    connection.commit()
    connection.close()
    client = TestClient(create_v2_app(journal_copy, clock=lambda: published + 2 * US))
    response = client.get(fx.LATEST)
    assert response.status_code == 503 or response.json()["items"][0]["current_eligibility"] != "ELIGIBLE"


@CASES
def test_signal_grid_alignment(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    minutes = int(case[0][1:])
    opened, closed = row["candle_open_at"], row["candle_closed_at"]
    assert closed - opened == timedelta(minutes=minutes)
    assert closed.minute % minutes == 0 and closed.second == 0 and closed.microsecond == 0
    assert closed.utcoffset() == timedelta(0)


# ---------------------------------------------------------------- strengthened after mutation round 1
@CASES
def test_spread_widening_after_validation_invalidates(case):
    process = fresh(case)
    row = fx.publish(process, case, 0)
    process.apply(fx.entry_quote(case, row["published_at"], 1, sequence="1"))
    entry = entry_of(process, case)
    assert entry.plan is not None
    spread = round(entry.atr * approved_config().max_spread_atr + 0.05, 2)
    process.apply(fx.entry_quote(case, row["published_at"], 2, sequence="2", spread=spread))
    assert entry.reason == "SPREAD_ATR_LIMIT"


@CASES
def test_transient_unverified_stream_is_sticky(case):
    process = fresh(case)
    row = fx.publish(process, case, 1_000)
    verified = process.instrument
    process.instrument = replace(verified, stream_verified=False)
    early = replace(fx.entry_quote(case, row["published_at"] - US, 0, sequence="1"),
                    received_at=row["published_at"] + US)  # not a candidate first quote
    process.apply(early)
    entry = entry_of(process, case)
    assert entry.reason == "UNVERIFIED_MARKET_STREAM"
    process.instrument = verified
    process.apply(fx.entry_quote(case, row["published_at"], 2, sequence="2"))
    assert entry.plan is None and entry.reason == "UNVERIFIED_MARKET_STREAM"


@CASES
@pytest.mark.parametrize("news", ("unknown", "blackout"))
def test_news_loss_after_validation_invalidates(case, news):
    from xauusd.research.calendar import Closure
    process = fresh(case)
    row = fx.publish(process, case, 0)
    process.apply(fx.entry_quote(case, row["published_at"], 1, sequence="1"))
    entry = entry_of(process, case)
    assert entry.plan is not None
    start = row["published_at"] - timedelta(hours=1)
    process.news = (NewsSnapshot("IQA_UNKNOWN") if news == "unknown" else NewsSnapshot(
        "IQA_BLACKOUT", synthetic_gates()[1].coverage,
        (Closure(start, start + timedelta(hours=2), start - timedelta(hours=1)),)))
    process.apply(fx.entry_quote(case, row["published_at"], 2, sequence="2"))
    assert entry.reason in ("NEWS_UNAVAILABLE", "NEWS_BLACKOUT")


def _eligible_parts():
    from types import SimpleNamespace as NS
    at = datetime(2026, 3, 29, 7, 10, tzinfo=UTC)
    row = NS(published_direction="BUY", publication_invalidation_reason=None, expires_at=at + 5 * S * US,
             published_at=at, generation=3, timeframe="M5")
    entry = NS(reason=None, candidate_entry_plan=object(), gate_recheck_at=at + timedelta(days=1))
    status = {"blocking_reasons": [], "generation": 3, "ok": True,
              "accounts": {"M5": {"missing_data_lock": False, "warmup_ready": True}}}
    return row, entry, status, at + US


@pytest.mark.parametrize("breach", ("generation", "gate_recheck", "gate_unknown", "not_ok", "lock", "warmup"))
def test_read_time_eligibility_rejects_every_degraded_state(breach):
    from xauusd.realtime.api_v2 import eligibility
    row, entry, status, now = _eligible_parts()
    assert eligibility(row, entry, status, now, True) == ("ELIGIBLE", None)
    if breach == "generation":
        status["generation"] = 4
    elif breach == "gate_recheck":
        entry.gate_recheck_at = now
    elif breach == "gate_unknown":
        entry.gate_recheck_at = None
    elif breach == "not_ok":
        status["ok"] = False
    elif breach == "lock":
        status["accounts"]["M5"]["missing_data_lock"] = True
    else:
        status["accounts"]["M5"]["warmup_ready"] = False
    state, reason = eligibility(row, entry, status, now, True)
    assert state == "INVALIDATED" and reason is not None
