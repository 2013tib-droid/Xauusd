"""Independent Phase 05A IQA. All prices, sessions and transports are synthetic."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import asdict, replace
from functools import lru_cache
from datetime import datetime, timedelta
import json
import multiprocessing
import os
import sqlite3
from threading import Event
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from test_realtime import (
    CONFIG, SOURCE, START, event, factory, ingest, instant, quote, rows, simple_stream,
)
from xauusd.research.calendar import Closure
from xauusd.research.config import EXPERIMENTS
from xauusd.research.replay import Replay
from xauusd.research.risk import RiskGate
from xauusd.research.signals import SignalEngine
from xauusd.research.synthetic import clear_synthetic_news, event_stream, fixtures
from xauusd.realtime.adapters import AdapterError, run_transport, ticks_from_research_bars
from xauusd.realtime.api import create_app
from xauusd.realtime.gates import CalendarSnapshot, Coverage
from xauusd.realtime.mt5 import MT5ReadOnlyAdapter
from xauusd.realtime.storage import Journal, ReconciliationError


LATEST = "/api/v1/signals/latest?timeframe=M5&strategy_id=S01"
HISTORY = "/api/v1/signals/history?timeframe=M5&strategy_id=S01"
ROUTES = ("/health", "/api/v1/system/status", "/api/v1/market",
          "/api/v1/candles", "/api/v1/signals/latest", "/api/v1/signals/history")


def controlled_factory(monkeypatch, directions=None):
    """Control only research proposals to isolate the realtime publication boundary."""
    directions = directions or {"S01": 1}

    def decide(engine, bar, *, equity, positions):
        side = directions.get(engine.strategy_id)
        risk = None
        if side:
            risk, reason = RiskGate(CONFIG, engine.risk.news).plan(
                bar.available_at, bar.bid.close, bar.ask.close, side, 2.0, equity, positions,
            )
            assert reason is None
        return SimpleNamespace(
            direction={1: "LONG", -1: "SHORT"}.get(side, "NO_TRADE"), risk=risk,
            feature_snapshot={"atr": 2.0}, reason_codes=(), session_end=None,
            source_strategy_id=engine.strategy_id if side else None,
            config_version=CONFIG.version, config_hash=CONFIG.hash, regime="IQA_FIXTURE",
        )

    monkeypatch.setattr("xauusd.realtime.processor.SignalEngine.on_candle", decide)
    return factory()


def latest(client, endpoint=LATEST):
    response = client.get(endpoint)
    assert response.status_code == 200, response.text
    return response.json()["items"][0]


@pytest.mark.parametrize("violation", ("spread", "entry_drift", "stop", "target"))
@pytest.mark.parametrize("side", (1, -1), ids=("buy", "sell"))
def test_published_signal_is_sticky_invalid_after_adverse_quote(tmp_path, monkeypatch, violation, side):
    path = tmp_path / "eligibility.db"
    make = controlled_factory(monkeypatch, {"S01": side})
    now = instant(300)
    client = TestClient(create_app(path, clock=lambda: now))
    with Journal(path, make) as journal:
        ingest(journal, [*tuple(simple_stream(300))[:-1], quote(300)])
        prior = latest(client)
        assert prior["direction"] == ("BUY" if side == 1 else "SELL")
        assert prior["actionable_now"]
        history_at_publish = client.get(HISTORY).json()
        if violation == "spread":
            bid, ask = (1999.0, 2000.02) if side == 1 else (2000.0, 2001.0)
        elif violation == "entry_drift":
            bid, ask = 2000.01, 2000.03
        else:
            trigger = prior["sl"] if violation == "stop" else prior["tp"]
            bid, ask = (trigger, trigger + .02) if side == 1 else (trigger - .02, trigger)

        now = instant(301)
        journal.append(quote(301, bid, ask))
        assert latest(client)["actionable_now"] is False
        now = instant(302)
        journal.append(quote(302))
        assert latest(client)["actionable_now"] is False
        assert client.get(HISTORY).json() == history_at_publish
    with Journal(path, make):
        assert latest(client)["actionable_now"] is False


@pytest.mark.parametrize("boundary_event", (
    event("HEARTBEAT", 300),
    quote(300, 2000.0, 2001.0),
    quote(300, 2001.0, 2001.02),  # Inside the bracket, beyond its published loss budget.
), ids=("heartbeat", "wide-spread", "over-budget"))
def test_boundary_quote_checks_published_risk_and_heartbeat_only(tmp_path, monkeypatch, boundary_event):
    make = controlled_factory(monkeypatch)
    path = tmp_path / "publish.db"
    with Journal(path, make) as journal:
        ingest(journal, [*tuple(simple_stream(300))[:-1], boundary_event])
        row = latest(TestClient(create_app(path, clock=lambda: instant(300))))
        assert row["direction"] == "BUY"
        assert row["actionable_now"] is False


def test_normalized_latest_quote_cannot_revive_prior_signal(tmp_path, monkeypatch):
    path = tmp_path / "sticky.db"
    with Journal(path, controlled_factory(monkeypatch)) as journal:
        ingest(journal, [*tuple(simple_stream(300))[:-1], quote(300),
                         quote(301, 2000.0, 2001.0), quote(302)])
        client = TestClient(create_app(path, clock=lambda: instant(302)))
        assert latest(client)["actionable_now"] is False


def test_numeric_sequence_uses_native_order_for_both_ohlc_sides(tmp_path):
    """Oracle computes each price vector directly from native integers."""
    path = tmp_path / "numeric.db"
    source_ticks = [(2, 2001.0, 2001.12), (10, 2002.0, 2002.06), (5, 2000.0, 2003.0)]
    native = sorted(source_ticks)
    expected = {}
    for index, side in enumerate(("bid", "ask"), start=1):
        points = [row[index] for row in native]
        expected[side] = dict(open=points[0], high=max(points), low=min(points), close=points[-1])
    with Journal(path, factory()) as journal:
        journal.append(event("CONNECTED", 0))
        journal.append(event("HEARTBEAT", 20))
        for sequence, bid, ask in reversed(source_ticks):
            journal.append(quote(45, bid, ask, sequence=str(sequence)))
        assert not journal.append(quote(46, 2002.0, 2002.06, market=45, sequence="10"))
        assert journal.processor.quote.sequence == "10"
        journal.append(event("HEARTBEAT", 60))
        candle, = rows(journal, "candles")
        assert {side: candle[side] for side in expected} == expected


def test_fault_downgrades_market_health_without_rewriting_last_quote(tmp_path):
    path = tmp_path / "fault.db"
    with Journal(path, factory()) as journal:
        ingest(journal, (event("CONNECTED", 0), quote(10), quote(9)))
        view = TestClient(create_app(path, clock=lambda: instant(10))).get("/api/v1/market").json()
        assert view["latest_quote"]["bid"] == 2000.0
        assert not view["usable"]
        assert rows(journal, "audit_logs")[-1]["code"] == "ARRIVAL_CLOCK_REGRESSION"


@pytest.mark.parametrize("closed_quote", (False, True))
def test_reopening_requires_a_new_open_session_quote(tmp_path, closed_quote):
    coverage = Coverage(START, instant(400), START)
    calendar = CalendarSnapshot("IQA_CLOSURE", coverage, (Closure(instant(60), instant(65), START),))
    path = tmp_path / "reopen.db"
    with Journal(path, factory(calendar=calendar)) as journal:
        ingest(journal, (event("CONNECTED", 0), quote(20), quote(45), quote(59)))
        journal.append(quote(63) if closed_quote else event("HEARTBEAT", 63))
        journal.append(event("HEARTBEAT", 65))
        client = TestClient(create_app(path, clock=lambda: instant(65)))
        assert client.get("/health").status_code == 503
        assert client.get("/api/v1/market").json()["latest_quote"]["market_at"] == instant(59).isoformat().replace("+00:00", "Z")
        journal.append(quote(65))
        assert client.get("/health").status_code == 200


@pytest.mark.parametrize("broken", ("{", "{}", "[]", "null"))
def test_api_corrupt_checkpoint_is_503_on_all_data_routes(tmp_path, broken):
    path = tmp_path / "invalid-checkpoint.db"
    with Journal(path, factory()) as journal:
        ingest(journal, simple_stream())
        journal.connection.execute("UPDATE checkpoint SET status = ?", (broken,))
    client = TestClient(create_app(path), raise_server_exceptions=False)
    for route in ROUTES:
        assert client.get(route).status_code == 503, route
    assert client.get("/health").json()["blocking_reasons"] == ["STORAGE_UNAVAILABLE"]
    with pytest.raises(ReconciliationError, match="checkpoint"):
        Journal(path, factory())


def test_corrupt_paged_projection_is_503(tmp_path):
    path = tmp_path / "schema.db"
    with Journal(path, factory()) as journal:
        ingest(journal, simple_stream(300))
        journal.connection.execute("UPDATE signals SET payload = '{}'")
        client = TestClient(create_app(path), raise_server_exceptions=False)
        for route in ("/api/v1/signals/latest", "/api/v1/signals/history"):
            assert client.get(route).status_code == 503


def test_recovery_rejects_modified_projection_cursor(tmp_path):
    path = tmp_path / "cursor.db"
    with Journal(path, factory()) as journal:
        ingest(journal, simple_stream())
        journal.connection.execute("UPDATE candles SET id = 100")
    with pytest.raises(ReconciliationError, match="candles projection"):
        Journal(path, factory())


def broker_info(**fields):
    return SimpleNamespace(**{
        "name": "GOLD.fixture", "visible": True, "trade_contract_size": 100.0,
        "trade_tick_size": .01, "volume_min": .01, "volume_step": .01,
        "volume_max": 100.0, "currency_base": "XAU", "currency_profit": "USD", **fields,
    })


def stub_mt5(monkeypatch, **overrides):
    api = SimpleNamespace(**{
        "initialize": lambda **kwargs: True,
        "symbol_info": lambda symbol: broker_info(),
        "terminal_info": lambda: SimpleNamespace(connected=True),
        "symbol_info_tick": lambda symbol: SimpleNamespace(
            time_msc=int(START.timestamp() * 1000), bid=2000.0, ask=2000.02),
        "shutdown": lambda: None,
        **overrides,
    })
    monkeypatch.setattr("xauusd.realtime.mt5.import_module", lambda name: api)
    return MT5ReadOnlyAdapter("GOLD.fixture", clock=lambda: START)


@pytest.mark.parametrize(("metadata", "code"), [
    (SimpleNamespace(visible=True), "MT5_INVALID_SPECIFICATION"),
    (broker_info(trade_contract_size=True), "MT5_INVALID_SPECIFICATION"),
    (broker_info(currency_base="XAG"), "MT5_UNSUPPORTED_INSTRUMENT"),
    (broker_info(currency_profit="EUR"), "MT5_UNSUPPORTED_INSTRUMENT"),
])
def test_mt5_fails_closed_on_malformed_or_unsupported_metadata(monkeypatch, metadata, code):
    adapter = stub_mt5(monkeypatch, symbol_info=lambda symbol: metadata)
    try:
        with pytest.raises(AdapterError, match=code):
            adapter.connect()
    finally:
        adapter.close()


def test_mt5_malformed_tick_yields_safe_fault(monkeypatch):
    adapter = stub_mt5(monkeypatch, symbol_info_tick=lambda symbol: SimpleNamespace(bid=2000))
    try:
        adapter.connect()
        result = next(adapter.events(Event()))
        assert (result.kind, result.reason) == ("FAULT", "MT5_INVALID_QUOTE")
    finally:
        adapter.close()


@pytest.mark.parametrize("query", (
    "stratgey_id=S01", "timframe=M5", "timeframe=M3&timeframe=M5", "limit=1&limit=2",
))
def test_invalid_and_ambiguous_filter_names_are_rejected(tmp_path, query):
    path = tmp_path / "filters.db"
    with Journal(path, factory()):
        client = TestClient(create_app(path))
        assert client.get("/api/v1/signals/latest?" + query).status_code == 422


@lru_cache(maxsize=2)
def warmed_replay_boundary(frame, scenario):
    bars = list(fixtures(scenario, frame))
    replay = Replay(CONFIG, frame, "S01", initial_equity=10_000, news=clear_synthetic_news)
    for research_event in event_stream(bars):
        replay.feed(research_event)
        if replay.signals and replay.signals[-1].risk:
            approved = replay.signals[-1]
            break
    else:
        pytest.fail("No real v1 setup in the latency fixture")

    processor = factory()()
    processor.apply(event("CONNECTED", (bars[0].opens_at - START).total_seconds()))
    for tick in ticks_from_research_bars(SOURCE, bars):
        if tick.received_at == approved.timestamp:
            return processor, tick, approved
        processor.apply(tick)
    pytest.fail("Synthetic stream did not reach the research boundary")


@pytest.mark.parametrize("frame, scenario, side", [
    (5, "bullish_reclaim", "BUY"),
    (15, "bearish_reclaim", "SELL"),
])
@pytest.mark.parametrize("kind", ("quote", "heartbeat"))
@pytest.mark.parametrize("delay_us", (0, 1, 100_000, 500_000, 1_000_000, 2_000_000, 5_000_000))
def test_actual_v1_setup_at_each_publication_latency(frame, scenario, side, kind, delay_us):
    template, original, approved = warmed_replay_boundary(frame, scenario)
    processor = deepcopy(template)
    received_at = original.received_at + timedelta(microseconds=delay_us)
    boundary = (replace(original, received_at=received_at) if kind == "quote" else
                event("HEARTBEAT", (received_at - START).total_seconds()))
    result = processor.apply(boundary)
    candle, = [bar for bar in result.candles if bar["timeframe"] == f"M{frame}"]
    row, = [row for row in result.signals
            if (row["timeframe"], row["strategy_id"]) == (f"M{frame}", "S01")]
    assert candle["closes_at"] == approved.timestamp
    assert candle["available_at"] == row["published_at"] == received_at
    assert "QUOTE_TRANSPORT_DELAY" not in {item["code"] for item in result.audit}
    if delay_us:
        assert row["direction"] == "NO_TRADE" and row["risk_plan"] is None
        assert "ENTRY_BOUNDARY_MISSED" in row["reason_codes"]
        assert any(code.startswith("EMA_RECLAIM") for code in row["reason_codes"])
    else:
        assert row["direction"] == side and row["risk_plan"] == asdict(approved.risk)
        assert processor.market()["signal_eligibility"][row["signal_id"]] == (
            "ENTRY_QUOTE_UNAVAILABLE" if kind == "heartbeat" else None
        )


@pytest.mark.parametrize("frame", (5, 15))
@pytest.mark.parametrize("scenario, experiment, expected_source", (
    ("bullish_reclaim", "S01", "S01"),
    ("bollinger_reentry", "S02", "S02"),
    ("donchian_expansion", "S03", "S03"),
    ("london_only", "S04", "S04"),
    ("bullish_reclaim", "S05", "S01"),
))
def test_actual_strategies_are_independent_and_equivalent_to_v1(frame, scenario, experiment, expected_source):
    bars = list(fixtures(scenario, frame))
    reference = SignalEngine(CONFIG, frame, experiment, clear_synthetic_news)
    expected_trace = [reference.on_candle(bar, equity=10_000, positions=0) for bar in bars]
    assert any(decision.risk and decision.source_strategy_id == expected_source
               for decision in expected_trace), (frame, scenario, experiment)

    processor = factory()()
    processor.apply(event("CONNECTED", (bars[0].opens_at - START).total_seconds()))
    observed_trace = []
    for tick in ticks_from_research_bars(SOURCE, bars):
        decisions = [row for row in processor.apply(tick).signals if row["timeframe"] == f"M{frame}"]
        if decisions:
            assert {row["strategy_id"] for row in decisions} == set(EXPERIMENTS)
            observed_trace.extend(row for row in decisions if row["strategy_id"] == experiment)
    for actual, expected in zip(observed_trace, expected_trace, strict=True):
        assert actual["published_at"] == expected.timestamp
        assert actual["direction"] == {"LONG": "BUY", "SHORT": "SELL", "NO_TRADE": "NO_TRADE"}[expected.direction]
        assert actual["source_strategy_id"] == expected.source_strategy_id
        assert actual["risk_plan"] == (asdict(expected.risk) if expected.risk else None)
        assert set(actual["reason_codes"]) - {"MISSING_DATA_LOCK"} == set(expected.reason_codes)
        assert actual["experimental_status"] == "EXPERIMENTAL"
        assert actual["historical_qualification"] == "NOT_QUALIFIED"
        assert "confidence" not in actual


def test_simultaneous_opposite_signals_stay_independent(tmp_path, monkeypatch):
    path = tmp_path / "simultaneous.db"
    make = controlled_factory(monkeypatch, {"S01": 1, "S02": -1, "S05": 1})
    now = instant(900)
    client = TestClient(create_app(path, clock=lambda: now))
    with Journal(path, make) as journal:
        ingest(journal, [*tuple(simple_stream(900))[:-1], quote(900)])
        page = client.get("/api/v1/signals/latest").json()
        records = {(row["timeframe"], row["strategy_id"]): row for row in page["items"]}
        assert len(records) == 10
        for timeframe in ("M5", "M15"):
            assert [records[timeframe, name]["direction"] for name in EXPERIMENTS] == [
                "BUY", "SELL", "NO_TRADE", "NO_TRADE", "BUY",
            ]
            assert sum(records[timeframe, name]["actionable_now"] for name in EXPERIMENTS) == 3
        assert {row["account_id"] for row in records.values()} == {"experimental-M5", "experimental-M15"}
        assert all(row["experimental_status"] == "EXPERIMENTAL"
                   and row["historical_qualification"] == "NOT_QUALIFIED"
                   and "confidence" not in row for row in records.values())
        now = instant(901)
        journal.append(quote(901, 1999.99, 2000.02))  # Unchanged BUY entry, changed SELL entry.
        assert latest(client)["actionable_now"]
        sell = latest(client, "/api/v1/signals/latest?timeframe=M5&strategy_id=S02")
        assert not sell["actionable_now"] and sell["eligibility_reason"] == "ENTRY_PRICE_CHANGED"


def test_expired_and_superseded_cannot_revive_via_a_pinned_page(tmp_path, monkeypatch):
    path = tmp_path / "expired.db"
    make = controlled_factory(monkeypatch)
    now = instant(300)
    client = TestClient(create_app(path, clock=lambda: now))
    with Journal(path, make) as journal:
        ingest(journal, [*tuple(simple_stream(300))[:-1], quote(300)])
        page = client.get(LATEST).json()
        sig = page["items"][0]
        assert sig["validated_entry_price"] == 2000.02
        expires = datetime.fromisoformat(sig["expires_at"])
        now = expires - timedelta(microseconds=1)
        assert latest(client)["actionable_now"]
        now = expires
        assert latest(client)["eligibility_reason"] == "EXPIRED"
        ingest(journal, (quote(s) for s in range(320, 601, 20)))
        now = instant(600)
        archived = latest(client, LATEST + f"&snapshot_id={page['snapshot_id']}")
        assert not archived["actionable_now"] and archived["eligibility_reason"] == "SUPERSEDED"
        assert archived["signal_id"] == sig["signal_id"]
        assert "actionable_now" not in client.get(HISTORY).json()["items"][0]
    with Journal(path, make):
        now = instant(631)
        assert not latest(client)["actionable_now"]
        assert client.get("/health").status_code == 503


def test_reconnect_invalidates_prior_generation_even_before_expiry(tmp_path, monkeypatch):
    path = tmp_path / "restarted.db"
    make = controlled_factory(monkeypatch)
    with Journal(path, make) as journal:
        ingest(journal, [*tuple(simple_stream(300))[:-1], quote(300)])
    with Journal(path, make) as resumed:
        ingest(resumed, (event("CONNECTING", 301), event("CONNECTED", 302), quote(302)))
        client = TestClient(create_app(path, clock=lambda: instant(302)))
        assert latest(client)["eligibility_reason"] == "GENERATION_CHANGED"
        assert client.get(HISTORY).json()["items"][0]["direction"] == "BUY"


def crash_during_append(path, after_commit):
    """Terminate without allowing exception handling or connection cleanup."""
    with Journal(path, factory()) as journal:
        if after_commit:
            journal.append(event("HEARTBEAT", 300))
            os._exit(81)
        persist = journal._persist

        def terminate(offset, result):
            persist(offset, result)
            os._exit(80)

        journal._persist = terminate
        journal.append(event("HEARTBEAT", 300))


@pytest.mark.parametrize("after_commit", (False, True))
def test_process_death_at_transaction_boundary(tmp_path, after_commit):
    path = tmp_path / "process.db"
    stream = tuple(simple_stream(300))
    with Journal(path, factory()) as journal:
        ingest(journal, stream[:-1])
        checkpoint = journal.offset
        prefix = rows(journal, "candles")
    child = multiprocessing.get_context("spawn").Process(
        target=crash_during_append, args=(path, after_commit),
    )
    child.start()
    child.join(15)
    if child.is_alive():
        child.kill()
        child.join()
        pytest.fail("Synthetic crash worker timed out")
    assert child.exitcode == (81 if after_commit else 80)
    with Journal(path, factory()) as recovered:
        assert recovered.offset == checkpoint + int(after_commit)
        assert len(rows(recovered, "signals")) == 5 * int(after_commit)
        assert recovered.append(stream[-1]) is (not after_commit)
        assert not recovered.append(stream[-1])
        assert rows(recovered, "candles")[:len(prefix)] == prefix
        actual = {table: rows(recovered, table) for table in ("candles", "signals", "health_events", "audit_logs")}
    with Journal(tmp_path / "clean.db", factory()) as clean:
        ingest(clean, stream)
        assert {table: rows(clean, table) for table in actual} == actual


def test_api_reader_observes_atomic_writer_commit(tmp_path, monkeypatch):
    path = tmp_path / "atomic.db"
    with Journal(path, factory()) as journal, ThreadPoolExecutor(max_workers=1) as pool:
        stream = tuple(simple_stream(300))
        ingest(journal, stream[:-1])
        client = TestClient(create_app(path, clock=lambda: instant(300)))
        persist = journal._persist

        def read_signals():
            response = client.get("/api/v1/signals/history")
            assert response.status_code == 200
            return response.json()["items"]

        def check_uncommitted_write(offset, result):
            persist(offset, result)
            assert pool.submit(read_signals).result(timeout=5) == []
            status = client.get("/api/v1/system/status").json()
            assert status["processed_events"] == journal.offset

        monkeypatch.setattr(journal, "_persist", check_uncommitted_write)
        journal.append(stream[-1])
        assert len(pool.submit(read_signals).result(timeout=5)) == 5


@pytest.mark.parametrize("payload", (None, b"not a sqlite database"))
def test_all_storage_routes_unavailable_without_valid_database(tmp_path, payload):
    path = tmp_path / "unavailable.db"
    if payload:
        path.write_bytes(payload)
    client = TestClient(create_app(path), raise_server_exceptions=False)
    assert client.get("/openapi.json").status_code == 200
    assert all(client.get(route).status_code == 503 for route in ROUTES)
    assert client.get("/health").json()["blocking_reasons"] == ["STORAGE_UNAVAILABLE"]


@pytest.mark.parametrize(("bid", "ask"), [
    (0, 2000), (-1, 2000), (2001, 2000), (float("nan"), 2000), (2000, float("inf")),
    (float("-inf"), 2000), ("2000", 2001), (True, 2001),
])
def test_invalid_numeric_quotes_are_rejected_before_journaling(bid, ask):
    with pytest.raises(ValueError, match="bid/ask"):
        quote(0, bid=bid, ask=ask)


def test_future_quote_and_malformed_replay_inputs_rejected():
    with pytest.raises(ValueError, match="before"):
        quote(0, market=0.000001)
    with pytest.raises(ValueError, match="kind"):
        event("UNRECOGNIZED", 0)
    with pytest.raises(ValueError, match="quote fields"):
        event("HEARTBEAT", 0, bid=2000)


def test_mt5_initialization_retries_and_stale_poll_is_never_verified(tmp_path, monkeypatch):
    initialization = iter((False, True))
    connected = iter((True, True, False))
    stops, waits, api_calls = Event(), [], []

    def initialize(**kwargs):
        api_calls.append(("initialize", kwargs))
        return next(initialization)

    def retry(seconds):
        waits.append(seconds)
        if len(waits) == 2:
            stops.set()

    clock = iter(instant(s) for s in (0, 1, 2, 3, 4, 34, 35, 36))
    adapter = stub_mt5(
        monkeypatch, initialize=initialize,
        terminal_info=lambda: SimpleNamespace(connected=next(connected)),
        symbol_info_tick=lambda symbol: SimpleNamespace(
            time_msc=int(instant(4).timestamp() * 1000), bid=2000.0, ask=2000.02,
        ),
        shutdown=lambda: api_calls.append(("shutdown", {})),
    )
    adapter.clock = lambda: next(clock)
    stops.wait = lambda _: None
    instrument = replace(SOURCE, provider="MT5_CANDIDATE", symbol="GOLD.fixture",
                         synthetic=False, stream_verified=False)
    with Journal(tmp_path / "mt5.db", factory(instrument)) as journal:
        run_transport(journal, adapter, stops, clock=adapter.clock, wait=retry)
        codes = [row["code"] for row in rows(journal, "audit_logs")]
        assert "MT5_INITIALIZE_FAILED" in codes and "MT5_TERMINAL_DISCONNECTED" in codes
        assert "STALE_MARKET_DATA" in codes
        assert journal.processor.connection == "STOPPED"
        assert "UNVERIFIED_MARKET_STREAM" in journal.processor.status()["blocking_reasons"]
    assert waits == [1, 1]
    assert api_calls == [("initialize", {"timeout": 5000}), ("shutdown", {})] * 2


def test_mt5_missing_symbol_is_explicit(monkeypatch):
    adapter = stub_mt5(monkeypatch, symbol_info=lambda symbol: None)
    try:
        with pytest.raises(AdapterError, match="^MT5_SYMBOL_UNAVAILABLE$"):
            adapter.connect()
    finally:
        adapter.close()


def test_legacy_checkpoint_keeps_history_read_only(tmp_path, monkeypatch):
    path = tmp_path / "legacy.db"
    with Journal(path, controlled_factory(monkeypatch)) as journal:
        ingest(journal, [*tuple(simple_stream(300))[:-1], quote(300)])
        market = journal.processor.market()
        del market["signal_eligibility"]
        journal.connection.execute("UPDATE checkpoint SET market = ?", (json.dumps(market, default=str),))
        client = TestClient(create_app(path, clock=lambda: instant(300)))
        assert client.get(HISTORY).json()["items"][0]["direction"] == "BUY"
        assert latest(client)["eligibility_reason"] == "ELIGIBILITY_UNAVAILABLE"


def test_all_candle_frames_match_independent_tick_oracle(tmp_path):
    ticks = []
    for minute in range(60):
        prices = (
            (2000.0 + minute / 10, 2000.5 + minute / 10),
            (1999.0 + minute / 10, 2001.8 + minute / 10),
            (2003.0 + minute / 10, 2003.2 + minute / 10),
        )
        market_seconds = (0, 18, 36)
        for index, (bid, ask) in enumerate(prices):
            minute_open = minute * 60
            ticks.append((minute_open + market_seconds[index], bid, ask))
    with Journal(tmp_path / "oracle.db", factory()) as journal:
        journal.append(event("CONNECTED", 0))
        for market, bid, ask in ticks:
            journal.append(quote(market, bid, ask))
        journal.append(quote(3600, 9000.0, 9001.0))
        actual = rows(journal, "candles")
    aggregates = {
        (bar["timeframe"], datetime.fromisoformat(bar["opens_at"])): bar
        for bar in actual
    }
    assert len(actual) == len(aggregates) == 60 + 12 + 4 + 1
    for timeframe, minutes in (("M1", 1), ("M5", 5), ("M15", 15), ("H1", 60)):
        width = minutes * 60
        for start in range(0, 3600, width):
            bar = aggregates[timeframe, instant(start)]
            bucket = [sample for sample in ticks if start <= sample[0] < start + width]
            for index, side in enumerate(("bid", "ask"), start=1):
                points = [sample[index] for sample in bucket]
                assert bar[side] == dict(open=points[0], close=points[-1], low=min(points), high=max(points))
            assert bar["available_at"] == instant(start + width).isoformat()
