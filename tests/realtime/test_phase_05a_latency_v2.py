"""Synthetic-only boundary, lifecycle, risk and adapter parity checks for execution v2."""

from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
from functools import lru_cache
import json
from threading import Event

from fastapi.testclient import TestClient
import pytest

from test_phase_05a_iqa import warmed_replay_boundary
from test_realtime import CONFIG, SOURCE, START, factory, ingest, instant, quote, rows, simple_stream
from xauusd.research.calendar import Closure
from xauusd.research.risk import RiskGate
from xauusd.realtime.adapters import event_for, run_transport, synthetic_gates
from xauusd.realtime.adapters_v2 import WatermarkedMockAdapter, replay_synthetic
from xauusd.realtime.api import create_app
from xauusd.realtime.api_v2 import create_v2_app
from xauusd.realtime.execution_v2 import EPSILON, VERSION, ProcessorV2, load_contract
from xauusd.realtime.gates import NewsSnapshot
from xauusd.realtime.models import MarketEvent, digest, load_policy
from xauusd.realtime.storage import Journal, ReconciliationError

BUY = ("M5", "bullish_reclaim", "BUY")
SELL = ("M15", "bearish_reclaim", "SELL")
DELAYS = (0, 1, 100_000, 500_000, 1_000_000, 2_000_000, 4_999_999, 5_000_000, 5_000_001)
LIMIT = 5_000_000
LATEST = "/api/v2/signals/latest?timeframe=M5&strategy_id=S01"
HISTORY = "/api/v2/signals/history?timeframe=M5&strategy_id=S01"


def make_v2(source=SOURCE, *, calendar=None, news=None):
    default_calendar, default_news = synthetic_gates()
    return lambda: ProcessorV2(source, load_policy(), CONFIG, calendar or default_calendar, news or default_news)


@lru_cache(maxsize=2)
def warm_input(case):
    tf, scenario, _ = case
    _, _, strict = warmed_replay_boundary(int(tf[1:]), scenario)
    adapter = WatermarkedMockAdapter(scenario, int(tf[1:]))
    prefix = []
    for event in adapter.events(Event()):
        if event.received_at >= strict.timestamp:
            break
        prefix.append(replace(event, provider=SOURCE.provider))
    return (event_for(SOURCE, "CONNECTED", prefix[0].received_at), *prefix), strict


@lru_cache(maxsize=2)
def warm_processor(case):
    process = make_v2()()
    prefix, _ = warm_input(case)
    for event in prefix:
        process.apply(event)
    return process


def publish(process, case, delay=0):
    tf, _, _ = case
    _, strict = warm_input(case)
    projection = process.apply(event_for(SOURCE, "HEARTBEAT", strict.timestamp + delay * EPSILON))
    row, = (row for row in projection.signals if (row["timeframe"], row["strategy_id"]) == (tf, "S01"))
    return row


def entry_quote(case, market_at, delay=0, *, sequence="1", spread=None, drift=0):
    _, strict = warm_input(case)
    price = strict.risk.reference_price + drift
    if spread is None:
        bid, ask = (price - .01, price) if case == BUY else (price, price + .01)
    else:
        bid, ask = (price - spread, price) if case == BUY else (price, price + spread)
    return event_for(SOURCE, "QUOTE", market_at + delay * EPSILON,
                     market_at=market_at, bid=bid, ask=ask, sequence=sequence)


@pytest.mark.parametrize("case", (BUY, SELL), ids=("BUY-M5", "SELL-M15"))
@pytest.mark.parametrize("candle_delay", DELAYS)
@pytest.mark.parametrize("quote_delay", DELAYS)
def test_independent_and_combined_latency_matrix(case, candle_delay, quote_delay):
    process = deepcopy(warm_processor(case))
    tf, _, direction = case
    row = publish(process, case, candle_delay)
    entry = process.entries[tf, "S01"]
    assert row["published_direction"] == direction
    assert row["publication_delay_us"] == candle_delay
    assert row["candle_available_at"] == row["published_at"]
    assert row["entry_deadline"] - row["candle_closed_at"] == LIMIT * EPSILON
    assert entry.plan is None and entry.first_quote is None

    observed = entry_quote(case, row["published_at"], quote_delay)
    result = process.apply(observed)
    assert not result.signals
    assert ("QUOTE_TRANSPORT_DELAY" in {item["code"] for item in result.audit}) == (quote_delay > LIMIT)
    if candle_delay > LIMIT:
        assert entry.reason == "CANDLE_PUBLICATION_DELAY"
    elif candle_delay == LIMIT:
        assert entry.reason == "ENTRY_DEADLINE_ELAPSED"
    elif candle_delay + quote_delay >= LIMIT:
        assert entry.reason == "ENTRY_QUOTE_MISSING"
    else:
        assert entry.reason is None
        assert entry.first_quote is observed and entry.first_quote_order > row["publication_event_order"]
        _, strict = warm_input(case)
        expected, why = RiskGate(CONFIG, process.news).plan(
            observed.received_at, observed.bid, observed.ask, entry.direction,
            strict.feature_snapshot["atr"], 10_000, 0,
        )
        assert why is None and expected == entry.plan
        assert entry.plan.budget_usd == 25
        assert entry.plan.planned_loss_usd <= 25
        assert entry.plan.stop_distance == 1.5 * strict.feature_snapshot["atr"]
        assert entry.plan.tp == pytest.approx(entry.plan.reference_price
                                              + entry.direction * 2 * entry.plan.stop_distance)


@pytest.mark.parametrize("case", (BUY, SELL), ids=("BUY-M5", "SELL-M15"))
def test_received_before_publication_is_never_reused_even_at_same_timestamp(case):
    process = deepcopy(warm_processor(case))
    _, strict = warm_input(case)
    tf = case[0]
    at = strict.timestamp + timedelta(microseconds=100)
    earlier = entry_quote(case, at)
    assert not process.apply(earlier).signals
    row = publish(process, case, 100)
    entry = process.entries[tf, "S01"]
    assert entry.first_quote is None
    exchanged_before_publication = replace(
        entry_quote(case, at - EPSILON, sequence="2"), received_at=at + EPSILON,
    )
    process.apply(exchanged_before_publication)
    assert entry.first_quote is None
    later = replace(entry_quote(case, at, sequence="3"), received_at=at + EPSILON)
    process.apply(later)
    assert entry.plan is not None and entry.first_quote is later
    assert entry.first_quote_order == row["publication_event_order"] + 2


def test_unsealed_previous_minute_uses_all_received_ticks_and_never_revises():
    process = make_v2()()
    for item in tuple(simple_stream())[:-1]:
        process.apply(item)
    close = instant(60)
    next_minute_quote = quote(60, 2001, 2001.01)
    assert not process.apply(next_minute_quote).candles
    preclose_last = quote(61, 2002, 2002.01, market=59)
    assert not process.apply(preclose_last).candles
    late = process.apply(event_for(SOURCE, "HEARTBEAT", close + timedelta(seconds=2)))
    assert len(late.candles) == 1
    assert late.candles[0]["bid"]["close"] == preclose_last.bid
    assert late.candles[0]["available_at"] == close + timedelta(seconds=2)
    rejected = process.apply(quote(62, 2005, 2005.01, market=59))
    assert not rejected.candles
    assert "QUOTE_AFTER_SEAL" in {row["code"] for row in rejected.audit}
    assert process.gap_locked == {"M5", "M15"}


@pytest.mark.parametrize("case", (BUY, SELL), ids=("BUY-M5", "SELL-M15"))
@pytest.mark.parametrize(("spread", "drift", "expected"), (
    (1.0, 0, "SPREAD_ATR_LIMIT"), (None, .01, "ENTRY_PRICE_DRIFT"),
    (None, -.01, "ENTRY_PRICE_DRIFT"),
))
@pytest.mark.parametrize("previously_valid", (False, True), ids=("first-quote", "after-validation"))
def test_adverse_quote_invalidates_signal_without_retry(case, spread, drift, expected, previously_valid):
    process = deepcopy(warm_processor(case))
    row = publish(process, case, 100)
    entry = process.entries[case[0], "S01"]
    if previously_valid:
        process.apply(entry_quote(case, row["published_at"]))
        assert entry.plan is not None
    bad = entry_quote(case, row["published_at"] + EPSILON, spread=spread, drift=drift, sequence="2")
    process.apply(bad)
    assert entry.reason == expected
    process.apply(entry_quote(case, row["published_at"] + 2 * EPSILON, sequence="3"))
    assert entry.reason == expected
    assert (entry.plan is not None) == previously_valid


@pytest.mark.parametrize(("atr", "bad_price", "expected"), (
    (50.0, None, "UNDERSIZED_OR_OVER_BUDGET"), (10.0, 10.0, "INVALID_BRACKET"),
))
def test_risk_recomputation_rejects_infeasible_brackets_and_budgets(atr, bad_price, expected):
    # Isolate the risk revalidation with a synthetic execution context after a warmed setup.
    process = deepcopy(warm_processor(BUY))
    row = publish(process, BUY, 100)
    entry = process.entries["M5", "S01"]
    entry.atr = atr
    candidate = entry_quote(BUY, row["published_at"])
    if bad_price is not None:
        candidate = replace(candidate, bid=bad_price - .01, ask=bad_price)
        entry.reference_price = bad_price
    process.apply(candidate)
    assert entry.plan is None and entry.reason == expected


@pytest.mark.parametrize("case", (BUY, SELL), ids=("BUY-M5", "SELL-M15"))
@pytest.mark.parametrize(("kind", "reason"), (
    ("DISCONNECTED", "TRANSPORT_DISCONNECTED"), ("FAULT", "FEED_INCOMPLETE"),
))
def test_transport_break_cannot_be_recovered_by_later_quote(case, kind, reason):
    process = deepcopy(warm_processor(case))
    row = publish(process, case, 1)
    at = row["published_at"]
    entry = process.entries[case[0], "S01"]
    process.apply(event_for(SOURCE, kind, at + EPSILON, reason=reason))
    process.apply(event_for(SOURCE, "CONNECTED", at + 2 * EPSILON))
    process.apply(entry_quote(case, at + 3 * EPSILON))
    assert entry.reason == reason and entry.plan is None


@pytest.mark.parametrize(("gate", "expected"), (
    ("blackout", "NEWS_BLACKOUT"), ("short-blackout", "GATE_RECHECK_REQUIRED"),
    ("news-unavailable", "NEWS_UNAVAILABLE"), ("session-boundary", "MARKET_CLOSED_ENTRY"),
    ("calendar-unavailable", "CALENDAR_UNKNOWN"), ("unverified", "UNVERIFIED_MARKET_STREAM"),
))
def test_context_gates_on_warmed_setups(gate, expected):
    prefix, strict = warm_input(BUY)
    calendar, news = synthetic_gates()
    start = strict.timestamp + 100 * EPSILON
    if gate in ("blackout", "short-blackout"):
        end = start + (EPSILON if gate == "short-blackout" else timedelta(seconds=1))
        news = replace(news, blackouts=(Closure(start, end, START),))
    elif gate == "news-unavailable":
        news = NewsSnapshot("UNKNOWN_FIXTURE")
    elif gate == "session-boundary":
        calendar = replace(calendar, closures=(Closure(start, start + timedelta(seconds=30), START),))
    elif gate == "calendar-unavailable":
        calendar = replace(calendar, coverage=replace(calendar.coverage, end=strict.timestamp))
    source = replace(SOURCE, stream_verified=gate != "unverified")
    process = make_v2(source, calendar=calendar, news=news)()
    for event in prefix:
        process.apply(event)
    row = publish(process, BUY, 1)
    assert row["published_direction"] == "BUY"
    entry = process.entries["M5", "S01"]
    process.apply(entry_quote(BUY, start + 10 * EPSILON))
    assert entry.plan is None and entry.reason == expected


def test_no_entry_quote_expires_at_the_exclusive_deadline():
    process = deepcopy(warm_processor(BUY))
    row = publish(process, BUY, 100)
    entry = process.entries["M5", "S01"]
    deadline = row["entry_deadline"]
    process.apply(event_for(SOURCE, "HEARTBEAT", deadline - EPSILON))
    assert entry.reason is None and entry.first_quote is None
    result = process.apply(event_for(SOURCE, "HEARTBEAT", deadline))
    assert entry.reason == "ENTRY_QUOTE_MISSING" and entry.plan is None
    assert any(item["code"] == entry.reason and item["signal_id"] == row["signal_id"] for item in result.audit)
    process.apply(entry_quote(BUY, deadline + EPSILON))
    assert entry.reason == "ENTRY_QUOTE_MISSING" and entry.first_quote is None


def test_missing_minute_holds_data_lock():
    process = deepcopy(warm_processor(BUY))
    _, strict = warm_input(BUY)
    # Replace the last minute of the warm history with an empty, unsealed bucket.
    process.builder.minute = type(process.builder.minute)()
    result = process.apply(event_for(SOURCE, "HEARTBEAT", strict.timestamp))
    assert not result.signals
    assert set(process.gap_locked) == {"M5", "M15"}
    assert "MISSING_M1" in {row["code"] for row in result.audit}


def latest(client):
    response = client.get(LATEST)
    assert response.status_code == 200, response.text
    return response.json()["items"][0]


def test_dashboard_restart_duplicate_and_prefix_invariance(tmp_path):
    path = tmp_path / "v2.db"
    prefix, strict = warm_input(BUY)
    now = strict.timestamp + 100_000 * EPSILON
    heartbeat = event_for(SOURCE, "HEARTBEAT", now)
    client = TestClient(create_v2_app(path, clock=lambda: now))
    make = make_v2()
    with Journal(path, make) as journal:
        replay_synthetic(journal, (*prefix, heartbeat))
        config_hash = journal.processor.config_hash
        assert journal.processor.manifest["execution_contract_version"] == VERSION
        assert len(journal.processor.experiment_ids) == len(set(journal.processor.experiment_ids.values())) == 10
        history = client.get(HISTORY).json()
        prior_audit = rows(journal, "audit_logs")
        pending = latest(client)
        assert pending["published_direction"] == "BUY"
        assert pending["publication_delay_us"] == 100_000
        assert pending["current_eligibility"] == "PENDING"
        assert pending["remaining_entry_window_us"] == 4_900_000
        assert pending["candidate_entry_plan"] is None
        assert pending["validated_executable_reference"] is None
        assert pending["historical_qualification"] == "NOT_QUALIFIED"
        assert pending["experimental_status"] == "EXPERIMENTAL"

    with Journal(path, make) as journal:
        assert latest(client) == pending
        assert not journal.append(heartbeat)
        now += EPSILON
        first = entry_quote(BUY, now - EPSILON, delay=1)
        assert journal.append(first)
        assert not journal.append(replace(first, received_at=now + EPSILON))
        assert journal.processor.event_order == journal.offset
        valid = latest(client)
        assert valid["current_eligibility"] == "ELIGIBLE"
        assert valid["execution_contract_version"] == VERSION
        assert valid["config_hash"] == config_hash
        assert valid["candidate_entry_plan"]["reference_price"] == first.ask
        ref = valid["validated_executable_reference"]
        assert ref["transport_delay_us"] == 1 and ref["price"] == first.ask
        assert ref["event_order"] == valid["publication_event_order"] + 1
        assert valid["remaining_entry_window_us"] == 4_899_999
        assert client.get(HISTORY).json() == history
        assert rows(journal, "audit_logs")[:len(prior_audit)] == prior_audit
        assert all(item["config_hash"] == config_hash and item["execution_contract_version"] == VERSION
                   for item in rows(journal, "audit_logs"))
        assert client.get("/api/v2/system/status").json()["live_broker_signal_readiness"] == "BLOCKED"
        assert client.get("/api/v2/market").json()["config_hash"] == config_hash
        assert client.get("/api/v2/candles").json()["execution_contract_version"] == VERSION
        assert client.get("/health").status_code == 200
        assert client.get("/openapi.json").json()["info"]["version"] == VERSION
        assert client.get(LATEST + "&limit=1&limit=2").status_code == 422
        assert client.post(LATEST).status_code == 405
        assert client.get("/api/v1/signals/latest").status_code == 404
        assert TestClient(create_app(path)).get("/api/v1/signals/latest").status_code == 503

    with Journal(path, make) as journal:
        assert latest(client) == valid
        now = strict.timestamp + timedelta(seconds=5)
        expired = latest(client)
        assert expired["current_eligibility"] == "EXPIRED"
        assert expired["remaining_entry_window_us"] == 0
        assert expired["validated_executable_reference"] is None
        assert expired["invalidation_reason"] == "ENTRY_WINDOW_EXPIRED"
        assert expired["candidate_entry_plan"] == valid["candidate_entry_plan"]
        journal.append(event_for(SOURCE, "HEARTBEAT", now))
        assert latest(client) == expired
        assert client.get(HISTORY).json() == history

    with pytest.raises(ReconciliationError, match="identity changed"):
        Journal(path, factory())


@pytest.mark.parametrize("case", (BUY, SELL), ids=("BUY-M5", "SELL-M15"))
def test_offline_replay_and_realtime_fixture_transport_have_identical_journal(case, tmp_path):
    prefix, strict = warm_input(case)
    now = prefix[0].received_at
    at = strict.timestamp + 100_000 * EPSILON
    heartbeat = event_for(SOURCE, "HEARTBEAT", at)
    executable = entry_quote(case, at, 100_000)

    class FixtureAdapter:
        def connect(self):
            return SOURCE

        def events(self, _stop):
            nonlocal now
            for item in (*prefix[1:], heartbeat, executable):
                now = item.received_at
                yield item

        def close(self):
            pass

    make = make_v2()
    with Journal(tmp_path / "online.db", make) as online:
        run_transport(online, FixtureAdapter(), Event(), clock=lambda: now)
        normalized = [MarketEvent.from_payload(item) for item in rows(online, "market_events")]
        assert any(item["code"] == "ENTRY_VALIDATED" for item in rows(online, "audit_logs"))
        with Journal(tmp_path / "offline.db", make) as offline:
            replay_synthetic(offline, normalized)
            assert list(offline.connection.iterdump()) == list(online.connection.iterdump())
            assert offline.processor.market() == online.processor.market()
            assert offline.processor.status() == online.processor.status()


def test_contract_is_frozen_and_version_identity_separates_journals(tmp_path):
    with pytest.raises(ValueError, match="synthetic"):
        make_v2(replace(SOURCE, synthetic=False))()
    with pytest.raises(ValueError, match="unsupported"):
        replace(load_contract(), entry_window_seconds=6)
    with pytest.raises(ValueError, match="policy"):
        ProcessorV2(SOURCE, replace(load_policy(), equity_m5=100), CONFIG, *synthetic_gates())
    strict = factory()()
    candidate = make_v2()()
    assert strict.config_hash == digest(strict.manifest)
    assert candidate.config_hash == digest(candidate.manifest) != strict.config_hash
    with Journal(tmp_path / "v1.db", factory()) as journal:
        ingest(journal, simple_stream())
    with pytest.raises(ReconciliationError, match="identity changed"):
        Journal(tmp_path / "v1.db", make_v2())
    client = TestClient(create_v2_app(tmp_path / "v1.db"))
    assert client.get("/health").status_code == 503
    assert client.get("/api/v2/signals/latest").status_code == 503
