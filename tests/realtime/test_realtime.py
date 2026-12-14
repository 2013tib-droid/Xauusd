from dataclasses import asdict, replace
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
from threading import Event
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from xauusd.research.calendar import Closure
from xauusd.research.config import EXPERIMENTS
from xauusd.research.market import UTC
from xauusd.research.phase03c import protocol
from xauusd.research.replay import Replay
from xauusd.research.synthetic import clear_synthetic_news, event_stream, fixtures
from xauusd.realtime.adapters import (
    AdapterError, MockMarketDataAdapter, RecordedSyntheticAdapter, WarmupRequest, event_for,
    run_transport, synthetic_gates, synthetic_instrument, ticks_from_research_bars,
)
from xauusd.realtime.api import create_app
from xauusd.realtime.gates import CalendarSnapshot, Coverage, NewsSnapshot, Session
from xauusd.realtime.models import MarketEvent, approved_config, encode, load_policy
from xauusd.realtime.mt5 import MT5ReadOnlyAdapter
from xauusd.realtime.processor import Processor
from xauusd.realtime.storage import Journal, ReconciliationError

START = datetime(2026, 3, 26, tzinfo=UTC)
SOURCE = synthetic_instrument("TEST_FIXTURE")
MINUTE = timedelta(minutes=1)
CONFIG = approved_config()
RECORDING = Path(__file__).resolve().parents[2] / "examples/phase_05a/synthetic-events.v1.json"


def instant(seconds):
    return START + timedelta(seconds=seconds)


def event(kind, seconds, *, source=SOURCE, **kwargs):
    return event_for(source, kind, instant(seconds), **kwargs)


def quote(seconds, bid=2000.0, ask=2000.02, *, market=None, source=SOURCE, sequence=None):
    return event("QUOTE", seconds, source=source, market_at=instant(seconds if market is None else market),
                 bid=bid, ask=ask, sequence=sequence)


def factory(source=SOURCE, *, calendar=None, news=None, policy=None):
    mock_calendar, mock_news = synthetic_gates()
    return lambda: Processor(source, policy or load_policy(), CONFIG, calendar or mock_calendar, news or mock_news)


def ingest(journal, events):
    for row in events:
        journal.append(row)


def rows(journal, table, condition=""):
    return [json.loads(row[0]) for row in journal.connection.execute(
        f"SELECT payload FROM {table} {condition} ORDER BY id"
    )]


def simple_stream(last_boundary=60):
    yield event("CONNECTED", 0)
    for second in range(0, last_boundary, 20):
        yield quote(second)
    yield event("HEARTBEAT", last_boundary)


def test_recorded_bid_ask_out_of_order_and_recovery(tmp_path):
    adapter = RecordedSyntheticAdapter(RECORDING.read_text())
    path = tmp_path / "recorded.db"
    with Journal(path, factory(adapter.connect())) as journal:
        events = tuple(adapter.events(Event()))
        ingest(journal, events)
        assert not journal.append(replace(events[1], received_at=instant(80)))
        assert journal.offset == 6
        bar, = rows(journal, "candles")
        assert bar["bid"] == {"open": 2000.0, "high": 2001.0, "low": 1999.5, "close": 2000.5}
        assert bar["ask"] == {"open": 2000.12, "high": 2001.18, "low": 1999.68, "close": 2000.57}
        assert bar["available_at"] == instant(60).isoformat()
        assert "OUT_OF_ORDER_QUOTE_ACCEPTED" in {row["code"] for row in rows(journal, "audit_logs")}
    with Journal(path, factory(adapter.connect())) as recovered:
        assert recovered.offset == 6
        assert rows(recovered, "candles") == [bar]
        assert tuple(adapter.events(Event())) == events


def test_no_partial_open_candles_or_forward_fill(tmp_path):
    with Journal(tmp_path / "test.db", factory()) as journal:
        ingest(journal, (event("CONNECTED", 10), quote(20), quote(40), event("HEARTBEAT", 60),
                         quote(65), quote(85), quote(105), event("HEARTBEAT", 120)))
        bar, = rows(journal, "candles")
        assert bar["opens_at"] == instant(60).isoformat()
        assert set(journal.processor.gap_locked) == {"M5", "M15"}
        assert any(log["code"] == "MISSING_M1" for log in rows(journal, "audit_logs"))


def test_stale_feed_detected_by_heartbeat_and_api_clock(tmp_path):
    path = tmp_path / "stale.db"
    with Journal(path, factory()) as journal:
        ingest(journal, (event("CONNECTED", 0), quote(0), event("HEARTBEAT", 20)))
        client = TestClient(create_app(path, clock=lambda: instant(30)))
        assert client.get("/health").status_code == 503
        assert "MARKET_DATA_STALE" in client.get("/health").json()["blocking_reasons"]
        assert journal.append(event("HEARTBEAT", 30))
        assert any(log["code"] == "STALE_MARKET_DATA" for log in rows(journal, "audit_logs"))
        journal.append(event("HEARTBEAT", 75))
        assert journal.processor.connection == "DISCONNECTED"
        assert "CONNECTION_UNHEALTHY" in journal.processor.status()["blocking_reasons"]


def test_missing_intervals_while_connected_and_quote_unavailable(tmp_path):
    with Journal(tmp_path / "missing.db", factory()) as journal:
        ingest(journal, (event("CONNECTED", 0), event("HEARTBEAT", 20),
                         event("HEARTBEAT", 40), event("HEARTBEAT", 60)))
        assert rows(journal, "candles") == []
        missing = [row for row in rows(journal, "audit_logs") if row["code"] == "MISSING_M1"]
        assert len(missing) == 1 and missing[0]["start"] == START.isoformat()


def test_late_quote_never_revises_finalized_output(tmp_path):
    with Journal(tmp_path / "late.db", factory()) as journal:
        ingest(journal, simple_stream(300))
        before = rows(journal, "candles"), rows(journal, "signals")
        journal.append(quote(301, 3000, 3000.05, market=299))
        assert (rows(journal, "candles"), rows(journal, "signals")) == before
        assert journal.processor.gap_locked == {"M5", "M15"}
        assert rows(journal, "audit_logs")[-1]["code"] == "LATE_QUOTE"


def test_delayed_same_bucket_quote_is_discarded(tmp_path):
    with Journal(tmp_path / "delay.db", factory()) as journal:
        ingest(journal, (event("CONNECTED", 0), quote(0), quote(20, 5000, 5000.12, market=14)))
        assert rows(journal, "audit_logs")[-1]["code"] == "QUOTE_TRANSPORT_DELAY"
        assert journal.processor.builder.minute.first is None


def test_same_sequence_conflict_and_wrong_source_lock_accounts(tmp_path):
    with Journal(tmp_path / "conflict.db", factory()) as journal:
        ingest(journal, (event("CONNECTED", 0), quote(0, sequence="4"), quote(1, 3000, 3000.1, market=0, sequence="4")))
        assert rows(journal, "audit_logs")[-1]["code"].startswith("QUOTE_IDENTITY_CONFLICT:")
        other = synthetic_instrument("OTHER_FIXTURE")
        journal.append(quote(2, source=other))
        assert rows(journal, "audit_logs")[-1]["code"] == "SOURCE_IDENTITY_MISMATCH"
        assert journal.processor.circuit_until is not None
        assert journal.processor.quote.bid == 2000


def test_connection_circuit_cooldown_and_half_open_probes(tmp_path):
    with Journal(tmp_path / "circuit.db", factory()) as journal:
        ingest(journal, (event("CONNECTED", 0), event("DISCONNECTED", 1), event("CONNECTED", 2),
                         event("DISCONNECTED", 3), event("CONNECTED", 4), quote(20)))
        assert journal.processor.status()["circuit"] == "OPEN"
        journal.append(quote(33))
        assert journal.processor.status()["circuit"] == "HALF_OPEN"
        journal.append(quote(34))
        assert journal.processor.status()["circuit"] == "CLOSED"
        assert journal.processor.gap_locked == {"M5", "M15"}


def test_transport_retries_are_bounded_and_shutdown_closes_adapter(tmp_path):
    policy = replace(load_policy(), retry_cap_seconds=4)
    stop, waits, calls = Event(), [], []
    timestamps = iter(instant(seconds) for seconds in range(100))

    class BrokenTransport:
        def connect(self):
            calls.append("connect")
            raise AdapterError("FIXTURE_DISCONNECT")

        def close(self):
            calls.append("close")

    def wait(seconds):
        waits.append(seconds)
        if len(waits) == 5:
            stop.set()

    with Journal(tmp_path / "retry.db", factory(policy=policy)) as journal:
        run_transport(journal, BrokenTransport(), stop, clock=lambda: next(timestamps), wait=wait)
        assert waits == [1, 2, 4, 4, 4]
        assert calls == ["connect", "close"] * 5
        assert journal.processor.connection == "STOPPED"
        assert journal.processor.status()["data_valid_until"] is None


def test_transport_can_reconnect_and_resume_using_the_same_contract(tmp_path):
    stop = Event()
    timestamps = iter(instant(second) for second in (0, 1, 2, 3, 61))
    waits = []

    class FlakyTransport:
        attempts = 0
        closed = 0

        def connect(self):
            self.attempts += 1
            if self.attempts == 1:
                raise AdapterError("FIXTURE_DISCONNECT")
            return SOURCE

        def close(self):
            self.closed += 1

        def events(self, stopping):
            yield quote(5)
            yield quote(25)
            yield quote(45)
            yield event("HEARTBEAT", 60)

    adapter = FlakyTransport()
    with Journal(tmp_path / "reconnect.db", factory()) as journal:
        run_transport(journal, adapter, stop, clock=lambda: next(timestamps), wait=waits.append)
        assert waits == [1] and adapter.closed == 2
        assert journal.processor.connection == "STOPPED"
        assert rows(journal, "candles") == []  # connection began inside the minute
        assert "CONNECTED" in [row["code"] for row in rows(journal, "audit_logs")]


def test_session_boundaries_and_verified_closures(tmp_path):
    coverage = Coverage(START, instant(1800), START)
    closures = (Closure(instant(300), instant(600), START),)
    calendar = CalendarSnapshot("SYNTHETIC_SESSION_TEST", coverage, closures)
    assert calendar.status(instant(299), instant(301), instant(301)) is Session.BOUNDARY
    assert calendar.status(instant(300), instant(600), instant(300)) is Session.CLOSED
    assert calendar.status(instant(1799), instant(1801), instant(1799)) is Session.UNKNOWN
    with Journal(tmp_path / "sessions.db", factory(calendar=calendar)) as journal:
        ingest(journal, [event("CONNECTED", 0)] + [
            quote(s) if not 300 <= s < 600 else event("HEARTBEAT", s) for s in range(0, 900, 20)
        ] + [event("HEARTBEAT", 900)])
        bars = rows(journal, "candles", "WHERE timeframe = 'M5'")
        assert [bar["opens_at"] for bar in bars] == [START.isoformat(), instant(600).isoformat()]
        assert not any(row["code"] == "MISSING_M1" for row in rows(journal, "audit_logs"))
        assert all("MARKET_CLOSED_ENTRY" in row["reason_codes"]
                   for row in rows(journal, "signals")[:5])


@pytest.mark.parametrize("kind, reason", [
    ("calendar", "CALENDAR_UNKNOWN"), ("news", "NEWS_UNAVAILABLE"),
    ("blackout", "NEWS_BLACKOUT"), ("instrument", "UNVERIFIED_MARKET_STREAM"),
])
def test_fail_closed_gates(tmp_path, kind, reason):
    calendar = CalendarSnapshot("NO_CALENDAR") if kind == "calendar" else None
    coverage = Coverage(START, instant(800), START)
    if kind == "blackout":
        news = NewsSnapshot("FIXTURE_BLACKOUT", coverage, (Closure(instant(299), instant(601), START),))
    else:
        news = NewsSnapshot("NO_NEWS") if kind == "news" else None
    source = replace(SOURCE, stream_verified=False) if kind == "instrument" else SOURCE
    with Journal(tmp_path / "nullable.db", factory(source, calendar=calendar, news=news)) as journal:
        ingest(journal, simple_stream(300))
        assert reason in journal.processor.status()["blocking_reasons"]
        decisions = rows(journal, "signals")
        if kind == "calendar":
            assert decisions == [] and rows(journal, "candles") == []
        else:
            assert len(decisions) == 5
            assert all(row["direction"] == "NO_TRADE" and reason in row["reason_codes"] for row in decisions)
            assert all(row["risk_plan"] is None and row["expires_at"] is None for row in decisions)


def test_missing_exact_boundary_produces_no_trade(tmp_path):
    with Journal(tmp_path / "deadline.db", factory()) as journal:
        ingest(journal, tuple(simple_stream(300))[:-1] + (event("HEARTBEAT", 305),))
        assert rows(journal, "candles", "WHERE timeframe='M5'")[0]["available_at"] == instant(305).isoformat()
        assert all("ENTRY_BOUNDARY_MISSED" in row["reason_codes"] and row["risk_plan"] is None
                   for row in rows(journal, "signals"))


def test_transaction_rolls_back_even_after_partial_projection_write(tmp_path, monkeypatch):
    path = tmp_path / "rollback.db"
    stream = tuple(simple_stream(300))
    with Journal(path, factory()) as journal:
        ingest(journal, stream[:-1])
        write = journal._persist
        checkpoint = journal.offset

        def interrupted(offset, result):
            write(offset, result)
            raise sqlite3.OperationalError("fixture interrupted transaction")

        monkeypatch.setattr(journal, "_persist", interrupted)
        with pytest.raises(sqlite3.OperationalError):
            journal.append(stream[-1])
        assert journal.offset == checkpoint
        assert not rows(journal, "signals")
        assert len(rows(journal, "market_events")) == checkpoint
        monkeypatch.setattr(journal, "_persist", write)
        assert journal.append(stream[-1])
        assert not journal.append(stream[-1])
        assert len(rows(journal, "signals")) == 5
    with Journal(path, factory()) as recovered:
        assert recovered.offset == checkpoint + 1
        assert len(rows(recovered, "signals")) == 5


def test_restart_rejects_inconsistent_config_and_projection(tmp_path):
    path = tmp_path / "corrupt.db"
    with Journal(path, factory()) as journal:
        ingest(journal, simple_stream())
    with pytest.raises(ReconciliationError, match="configuration"):
        Journal(path, factory(policy=replace(load_policy(), signal_ttl_seconds=10)))
    with sqlite3.connect(path) as db:
        db.execute("UPDATE candles SET payload = '{}'")
    with pytest.raises(ReconciliationError, match="candles projection"):
        Journal(path, factory())


def test_concurrent_writer_does_not_overwrite_checkpoint(tmp_path):
    path = tmp_path / "writer.db"
    with Journal(path, factory()) as stale, Journal(path, factory()) as writer:
        writer.append(event("CONNECTED", 0))
        with pytest.raises(ReconciliationError, match="concurrent writer"):
            stale.append(event("CONNECTING", 0))
        assert writer.offset == 1


@pytest.mark.parametrize(("frame", "scenario", "expected"), [
    (5, "bullish_reclaim", "BUY"), (15, "bearish_reclaim", "SELL"),
])
def test_approved_offline_equivalence_and_replay_prefix(tmp_path, frame, scenario, expected):
    bars = list(fixtures(scenario, frame))
    replay = Replay(CONFIG, frame, "S01", initial_equity=10_000, news=clear_synthetic_news)
    for item in event_stream(bars):
        replay.feed(item)
        if replay.signals and replay.signals[-1].risk:
            break
    offline = replay.signals[-1]
    assert offline.direction == {"BUY": "LONG", "SELL": "SHORT"}[expected]

    adapter = MockMarketDataAdapter(scenario, frame)
    source = adapter.connect()
    events = [event_for(source, "CONNECTED", bars[0].opens_at), *adapter.events(Event())]
    split = next(i for i, row in enumerate(events) if row.received_at == offline.timestamp) + 1
    condition = f"WHERE timeframe = 'M{frame}' AND strategy_id = 'S01'"
    path = tmp_path / "resumed.db"
    with Journal(path, factory(source)) as journal:
        ingest(journal, events[:split])
        trace = rows(journal, "signals", condition)
        latest = trace[-1]
        assert latest["direction"] == expected
        for actual, approved in zip(trace, replay.signals, strict=True):
            assert actual["published_at"] == approved.timestamp.isoformat()
            assert actual["regime"] == approved.regime
            assert actual["risk_plan"] == (asdict(approved.risk) if approved.risk else None)
            assert set(actual["reason_codes"]) - {"MISSING_DATA_LOCK"} == set(approved.reason_codes)
        projected = rows(journal, "candles", f"WHERE timeframe = 'M{frame}'")
        assert [{k: v for k, v in candle.items() if k != "timeframe"} for candle in projected] == [
            json.loads(encode(asdict(bar))) for bar in bars[:len(trace)]
        ]
        status = journal.processor.status()["accounts"]
        assert status["M5"]["account_id"] != status["M15"]["account_id"]
        assert journal.processor.engines["M5", "S01"] is not journal.processor.engines["M15", "S01"]
        latest_url = f"/api/v1/signals/latest?timeframe=M{frame}&strategy_id=S01"
        client = TestClient(create_app(path, clock=lambda: offline.timestamp))
        assert client.get(latest_url).json()["items"][0]["actionable_now"] is True
        client = TestClient(create_app(path, clock=lambda: datetime.fromisoformat(latest["expires_at"])))
        assert client.get(latest_url).json()["items"][0]["actionable_now"] is False

    with Journal(path, factory(source)) as resumed:
        ingest(resumed, events[split:])
        final = rows(resumed, "signals")
        assert rows(resumed, "signals", condition)[:len(trace)] == trace
        assert len({row["signal_id"] for row in final}) == len(final)
        assert {row["strategy_id"] for row in final} == set(EXPERIMENTS)
        assert all(row["experimental_status"] == "EXPERIMENTAL" for row in final)
        assert all(not resumed.append(event) for event in events[:split])
    with Journal(tmp_path / "independent.db", factory(source)) as fresh:
        ingest(fresh, events)
        assert rows(fresh, "signals") == final


def test_h1_alignment_and_independent_tf_partitioning(tmp_path):
    with Journal(tmp_path / "alignment.db", factory()) as journal:
        ingest(journal, [event("CONNECTED", 0)] + [
            quote(s, 2000 + s / 600, 2000.02 + s / 600) for s in range(0, 3600, 20)
        ])
        assert not rows(journal, "candles", "WHERE timeframe = 'H1'")
        assert all(engine.features.hour_closes_at is None for engine in journal.processor.engines.values())
        journal.append(quote(3600))
        bar, = rows(journal, "candles", "WHERE timeframe = 'H1'")
        assert bar["opens_at"] == START.isoformat()
        assert bar["available_at"] == instant(3600).isoformat()
        assert bar["bid"]["high"] < 2006
        assert all(engine.features.hour_closes_at == instant(3600)
                   for engine in journal.processor.engines.values())
        assert len(rows(journal, "candles", "WHERE timeframe = 'M5'")) == 12
        assert len(rows(journal, "candles", "WHERE timeframe = 'M15'")) == 4


def test_api_contract_pagination_validation_and_read_only(tmp_path):
    path = tmp_path / "api.db"
    with Journal(path, factory()) as journal:
        ingest(journal, simple_stream(900))
        client = TestClient(create_app(path, clock=lambda: instant(900)))
        expected = {"/health", "/api/v1/market", "/api/v1/candles",
                    "/api/v1/signals/latest", "/api/v1/signals/history", "/api/v1/system/status"}
        contract = client.get("/openapi.json").json()
        assert set(contract["paths"]) == expected
        assert all(set(path) == {"get"} for path in contract["paths"].values())
        for route in expected:
            response = client.get(route)
            assert response.status_code == 200, (route, response.text)
            assert response.json()["experimental_status"] == "EXPERIMENTAL"
            assert client.post(route).status_code == 405
        for query in ("limit=0", "limit=201", "timeframe=M3", "after=-1",
                      "snapshot_id=-1", "after=9999", "snapshot_id=9999"):
            assert client.get("/api/v1/candles?" + query).status_code == 422
        assert client.get("/api/v1/signals/history?strategy_id=S06").status_code == 422
        endpoint = "/api/v1/candles?timeframe=M1&limit=2"
        first = client.get(endpoint).json()
        second = client.get(endpoint + f"&after={first['next_after']}&snapshot_id={first['snapshot_id']}").json()
        assert first["snapshot_id"] == second["snapshot_id"]
        assert first["items"][-1]["closes_at"] == second["items"][0]["opens_at"]
        endpoint = "/api/v1/signals/latest?limit=2"
        result = client.get(endpoint).json()
        latest = result["items"]
        while result["next_after"] is not None:
            result = client.get(f"{endpoint}&after={result['next_after']}&snapshot_id={result['snapshot_id']}").json()
            latest.extend(result["items"])
        assert len(latest) == len({(row["timeframe"], row["strategy_id"]) for row in latest}) == 10
        assert all(not row["actionable_now"] and row["entry_reference"] is None for row in latest)
    missing = TestClient(create_app(tmp_path / "missing.db"))
    assert missing.get("/health").json()["blocking_reasons"] == ["STORAGE_UNAVAILABLE"]


def test_historical_inputs_and_locked_holdout_are_rejected_before_iteration():
    with pytest.raises(ValueError, match="synthetic"):
        WarmupRequest(START, instant(60), purpose="HOLDOUT")
    mock = MockMarketDataAdapter()
    warmup = mock.historical_warmup(WarmupRequest(START, instant(60)))
    assert len(warmup) == 4
    assert all(event.received_at < instant(60) for event in warmup)
    with pytest.raises(ValueError, match="synthetic"):
        RecordedSyntheticAdapter('{"format":"1.0.0","data_class":"HISTORICAL","events":[]}')
    with pytest.raises(AdapterError, match="HISTORY_DISABLED"):
        MT5ReadOnlyAdapter("explicit-test-symbol").historical_warmup(WarmupRequest(START, instant(60)))

    def unreadable():
        pytest.fail("holdout inputs were touched")
        yield None

    with pytest.raises(protocol.Blocked, match="HISTORICAL_QUALIFICATION_UNAVAILABLE"):
        protocol.partition(None, unreadable(), source="historical")
    with pytest.raises(protocol.Blocked, match="FINAL_HOLDOUT_LOCKED"):
        protocol.qualification_gate("synthetic", holdout=True)


def test_mt5_import_is_isolated_and_read_only_calls_are_mocked(monkeypatch):
    names = []
    stub = SimpleNamespace(
        initialize=lambda **kwargs: names.append(("initialize", kwargs)) or True,
        symbol_info=lambda symbol: SimpleNamespace(
            name=symbol, visible=True, trade_contract_size=100, trade_tick_size=.01,
            volume_min=.01, volume_step=.01, volume_max=100, currency_base="XAU", currency_profit="USD"),
        terminal_info=lambda: SimpleNamespace(connected=True),
        symbol_info_tick=lambda symbol: SimpleNamespace(time_msc=int(START.timestamp() * 1_000),
                                                        bid=2000, ask=2000.01),
        shutdown=lambda: names.append(("shutdown", {})),
    )
    monkeypatch.setattr("xauusd.realtime.mt5.import_module", lambda name: stub)
    adapter = MT5ReadOnlyAdapter("explicit-test-symbol", clock=lambda: START)
    instrument = adapter.connect()
    assert not instrument.synthetic and not instrument.stream_verified
    assert next(adapter.events(Event())).symbol == "explicit-test-symbol"
    adapter.close()
    assert [name for name, _ in names] == ["initialize", "shutdown"]


def test_utc_normalization_and_invalid_quote_inputs():
    aware = datetime.fromisoformat("2026-03-26T07:00:00+07:00")
    assert event_for(SOURCE, "QUOTE", aware, market_at=aware, bid=2000, ask=2001).market_at == START
    with pytest.raises(ValueError, match="timezone-aware"):
        event_for(SOURCE, "HEARTBEAT", datetime(2026, 3, 26))
    with pytest.raises(ValueError, match="before"):
        quote(0, market=1)
    with pytest.raises(ValueError, match="bid/ask"):
        quote(0, 2001, 2000)
    with pytest.raises(ValueError, match="bid/ask"):
        MarketEvent("QUOTE", START, SOURCE.provider, SOURCE.symbol, START, float("nan"), 2000)


def test_processor_refuses_strategy_parameter_drift():
    calendar, news = synthetic_gates()
    with pytest.raises(ValueError, match="approved v1"):
        Processor(SOURCE, load_policy(), replace(CONFIG, risk_pct=0.5), calendar, news)


def test_news_outage_blocks_a_warmed_offline_buy():
    bars = list(fixtures("bullish_reclaim", 5))
    calendar, _ = synthetic_gates()
    news = NewsSnapshot("SYNTHETIC_NEWS_EXPIRY", Coverage(START, bars[-4].closes_at, START))
    processor = factory(calendar=calendar, news=news)()
    processor.apply(event("CONNECTED", 0))
    at_expiry = None
    for tick in ticks_from_research_bars(SOURCE, bars):
        projection = processor.apply(tick)
        if tick.received_at == news.coverage.end:
            at_expiry = next(row for row in projection.signals
                             if (row["timeframe"], row["strategy_id"]) == ("M5", "S01"))
            break
    assert processor.warmup["M5"]
    assert at_expiry["direction"] == "NO_TRADE" and at_expiry["risk_plan"] is None
    assert "NEWS_UNAVAILABLE" in at_expiry["reason_codes"]
    assert "EMA_RECLAIM_LONG" in at_expiry["reason_codes"]
