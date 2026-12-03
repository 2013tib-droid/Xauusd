from contextlib import closing
from datetime import datetime, timedelta
from threading import Event
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from web.quantlab.serve import create_dashboard_app
from web.quantlab.tests.expired_fixture import make_v2
from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data.api import PATH
from xauusd.realtime.market_data.feed import Observation, Source, collect
from xauusd.realtime.market_data.journal import Journal, reader, replay, snapshot
from xauusd.realtime.market_data.mt5 import MT5SnapshotAdapter
from xauusd.realtime.storage import Journal as ExecutionJournal
from xauusd.research.market import UTC

BASE = datetime(2026, 8, 17, 12, tzinfo=UTC)
SOURCE = Source("TEST_MOCK", "XAUUSD.demo", "SYNTHETIC", 1000, "FIXTURE")


def at(seconds):
    return BASE + timedelta(seconds=seconds)


def control(kind, seconds):
    return Observation(kind, at(seconds))


def tick(seconds, bid=2300.0, ask=None, *, arrival=None, sequence=None):
    return Observation("QUOTE", at(seconds if arrival is None else arrival), at(seconds),
                       bid, bid + .2 if ask is None else ask, sequence)


def begin(journal):
    journal.record(control("RESTART", 0))
    journal.record(control("CONNECTED", 0))


def seed(journal, start, end):
    for i in range(start, end + 1, 15):
        journal.record(tick(i, 2300 + i / 100))


def rows(path, sql):
    with closing(reader(path)) as db:
        return db.execute(sql).fetchall()


def test_boundary_ohlc_prefix_and_replay(tmp_path):
    source, prefix, output = (tmp_path / name for name in ("source", "prefix", "replay"))
    with Journal(source, SOURCE) as journal, Journal(prefix, SOURCE) as independent:
        for target in (journal, independent):
            begin(target)
            seed(target, 0, 1785)
            # No 12:30 quote has arrived. Heartbeats alone cannot close the 12:29 bar.
            target.record(control("HEARTBEAT", 1786))
        for frame, expected in ((1, 28), (5, 4), (15, 0)):
            assert len(snapshot(source, frame, 96, at(1800))["candles"]) == expected
        before = snapshot(source, 1, 96, at(1800))["candles"]
        assert before == snapshot(prefix, 1, 96, at(1800))["candles"]
        # Mark the cross-boundary quote by using a large price, and deliver it two seconds late.
        journal.record(tick(1800, 2500, arrival=1802))
        minute = snapshot(source, 1, 96, at(1802))["candles"]
        assert minute[:-1] == before
        assert snapshot(source, 1, 96, at(1800))["candles"] == before
        last = minute[-1]
        assert last["opens_at"] == at(1740).isoformat()
        assert last["closes_at"] == at(1800).isoformat()
        assert last["available_at"] == at(1802).isoformat()
        assert last["bid"] == {"open": 2317.4, "high": 2317.85, "low": 2317.4, "close": 2317.85}
        assert last["ask"]["open"] == pytest.approx(2317.6)
        for frame, expected in ((5, 5), (15, 1)):
            bars = snapshot(source, frame, 96, at(1802))["candles"]
            assert len(bars) == expected
            assert bars[-1]["opens_at"] == at(1800 - frame * 60).isoformat()
            assert bars[-1]["bid"]["high"] == 2317.85
            assert bars[-1]["available_at"] == at(1802).isoformat()
    replay(source, output)
    for table in ("observations", "candles"):
        assert rows(source, f"SELECT * FROM {table}") == rows(output, f"SELECT * FROM {table}")
    assert snapshot(source, 1, 96, at(1802))["fresh"]
    assert not snapshot(output, 1, 96, at(1802))["fresh"]
    assert snapshot(output, 1, 96, at(1802))["mode"] == "REPLAY"
    with pytest.raises(FileExistsError):
        replay(source, output)


def test_duplicates_conflicts_out_of_order_and_strict_freshness(tmp_path):
    path = tmp_path / "feed"
    with Journal(path, SOURCE) as journal:
        begin(journal)
        assert journal.record(tick(1, sequence="42")) == "ACCEPTED"
        assert journal.record(tick(1, arrival=3, sequence="42")) == "DUPLICATE"
        assert snapshot(path, 1, 1, at(3))["quote_age_seconds"] == 2
        assert not snapshot(path, 1, 1, at(6))["fresh"]
        assert journal.record(tick(1, bid=2300.1, arrival=3, sequence="42")) == "SEQUENCE_CONFLICT"
        assert journal.record(tick(3)) == "ACCEPTED"
        assert journal.record(tick(2, arrival=4)) == "OUT_OF_ORDER"
        assert journal.record(tick(3, arrival=10)) == "DUPLICATE"
        assert not snapshot(path, 1, 1, at(10))["fresh"]
        assert journal.record(tick(6, arrival=11)) == "STALE_QUOTE"
        assert journal.record(tick(40)) == "QUOTE_GAP"
        assert snapshot(path, 1, 1, at(40))["health"]["counts"]["DUPLICATE"] == 2
        assert journal.record(tick(40, arrival=45)) == "DUPLICATE"
        assert snapshot(path, 1, 1, at(45))["health"]["reason"] == "STALE_QUOTE"


def test_validation_discards_unclosed_bucket(tmp_path):
    path = tmp_path / "feed"
    with pytest.raises(ValueError):
        Observation("QUOTE", datetime(2026, 1, 1), at(0), 2300, 2301)
    with pytest.raises(ValueError):
        tick(1, ask=float("inf"))
    with Journal(path, SOURCE) as journal:
        begin(journal)
        assert journal.record(tick(.001)) == "ACCEPTED"
        assert journal.record(tick(.0025)) == "TIMESTAMP_PRECISION"
        assert journal.record(tick(4, arrival=3)) == "CLOCK_SKEW"
        assert journal.record(tick(2)) == "CLOCK_SKEW"
        assert journal.record(tick(4, ask=2299)) == "INVALID_SPREAD"
        assert journal.record(tick(5, ask=2301.01)) == "ABNORMAL_SPREAD"
        assert journal.record(tick(6, bid=2299.2, ask=2300.2)) == "ACCEPTED"
        assert snapshot(path, 1, 1, at(5))["health"]["reason"] == "OBSERVATION_CLOCK_BEHIND"
        seed(journal, 15, 105)
        assert journal.record(tick(119, ask=2303)) == "ABNORMAL_SPREAD"
        seed(journal, 120, 240)
        bars = snapshot(path, 1, 10, at(240))["candles"]
        assert [bar["opens_at"] for bar in bars] == [at(180).isoformat()]
        assert not snapshot(path, 5, 10, at(240))["candles"]


def test_restart_continuity_and_atomic_writes(tmp_path):
    path, rebuilt = tmp_path / "feed", tmp_path / "replay"
    with Journal(path, SOURCE) as journal:
        begin(journal)
        seed(journal, 0, 165)
    with Journal(path, SOURCE) as journal, Journal(path, SOURCE) as competing:
        with pytest.raises(ValueError, match="RESTART"):
            journal.record(tick(166))
        assert journal.record(control("RESTART", 166)) == "RESTART"
        with pytest.raises(RuntimeError, match="Another market data writer"):
            competing.record(control("RESTART", 166))
        journal.record(control("CONNECTED", 166))
        assert journal.record(tick(165, arrival=166, bid=2301.65)) == "DUPLICATE"
        seed(journal, 180, 285)
        journal.db.execute("""CREATE TEMP TRIGGER reject_candle
            BEFORE INSERT ON candles BEGIN SELECT raise(ABORT, 'test rollback'); END""")
        checkpoint = snapshot(path, 1, 96, at(285))
        with pytest.raises(Exception, match="test rollback"):
            journal.record(tick(300))
        assert snapshot(path, 1, 96, at(285)) == checkpoint
        journal.db.execute("DROP TRIGGER reject_candle")
        journal.record(tick(300))
        assert [bar["opens_at"] for bar in snapshot(path, 1, 96, at(300))["candles"]] == [
            at(60).isoformat(), at(240).isoformat(),
        ]
    replay(path, rebuilt)
    assert rows(path, "SELECT * FROM candles") == rows(rebuilt, "SELECT * FROM candles")


def test_disconnect_reconnect_and_bounded_retries(tmp_path, caplog):
    stop, delays = Event(), []

    class Transport:
        source = SOURCE
        attempts = closed = 0

        def connect(self):
            self.attempts += 1
            if self.attempts <= 7:
                raise AdapterError("private upstream error")
            return self.source

        def observations(self, _stop):
            yield tick(0)
            # End-of-stream also reconnects, even without an adapter exception.
            if self.attempts == 9:
                stop.set()

        def close(self):
            self.closed += 1

    path = tmp_path / "feed"
    with Journal(path, SOURCE) as journal:
        provider = Transport()
        collect(journal, provider, stop, clock=lambda: at(0), wait=delays.append)
        assert delays == [1, 2, 4, 8, 16, 30, 30, 1]
        assert provider.attempts == provider.closed == 9
        status = snapshot(path, 1, 1, at(0))["health"]
        assert status["connection"] == "STOPPED"
        assert status["counts"]["DISCONNECTED"] == 8
        assert status["counts"]["DUPLICATE"] == 1
        assert status["quote"] is None
        assert "private upstream error" not in caplog.text


def test_mt5_stub_read_only_demo_and_account_guard(monkeypatch):
    moment = at(.123)
    account = SimpleNamespace(trade_mode=0, login=123, server="demo")
    terminal = SimpleNamespace(connected=True, tradeapi_disabled=True)
    info = SimpleNamespace(name="XAUUSD.demo", visible=True, currency_base="XAU", currency_profit="USD",
                           trade_contract_size=100, trade_tick_size=.01,
                           volume_min=.01, volume_step=.01, volume_max=10.0)
    raw = SimpleNamespace(time=int(moment.timestamp()), time_msc=int(moment.timestamp() * 1000),
                          bid=2300, ask=2300.2)
    api = SimpleNamespace(
        ACCOUNT_TRADE_MODE_DEMO=0, ACCOUNT_TRADE_MODE_REAL=2,
        initialize=lambda *, timeout: timeout == 5000, shutdown=lambda: None,
        symbol_info=lambda _: info, terminal_info=lambda: terminal,
        symbol_info_tick=lambda _: raw, account_info=lambda: account,
    )
    monkeypatch.setattr("xauusd.realtime.mt5.import_module", lambda name: api)
    adapter = MT5SnapshotAdapter(info.name, "DEMO LIVE", clock=lambda: at(1))
    assert adapter.connect().environment == "DEMO LIVE"
    assert next(adapter.observations(Event())).market_at == moment
    raw.time = 0
    assert next(adapter.observations(Event())).kind == "FAULT"
    raw.time = int(moment.timestamp())
    account.login += 1
    with pytest.raises(AdapterError, match="MT5_ACCOUNT_CHANGED"):
        next(adapter.observations(Event()))
    terminal.connected = False
    with pytest.raises(AdapterError, match="MT5_TERMINAL_DISCONNECTED"):
        adapter.connect()
    terminal.connected, terminal.tradeapi_disabled = True, False
    with pytest.raises(AdapterError, match="MT5_PYTHON_TRADING_ENABLED"):
        adapter.connect()
    terminal.tradeapi_disabled = True
    account.trade_mode = 2
    with pytest.raises(AdapterError, match="MT5_ACCOUNT_MODE_MISMATCH"):
        adapter.connect()
    live = MT5SnapshotAdapter(info.name, "LIVE")
    assert live.connect().environment == "LIVE"
    wall = iter((at(1), at(10)))
    monotonic_clock = iter((100, 101))
    live.clock, live.timer = lambda: next(wall), lambda: next(monotonic_clock)
    observations = live.observations(SimpleNamespace(is_set=lambda: False, wait=lambda _: None))
    assert next(observations).kind == "QUOTE"
    assert next(observations).kind == "CLOCK_SKEW"
    adapter.close()
    assert adapter.api is None


@pytest.mark.parametrize("environment", ["SYNTHETIC", "DEMO LIVE", "LIVE"])
def test_dashboard_api_opt_in_and_execution_isolation(tmp_path, environment):
    market, execution = tmp_path / "market", tmp_path / "execution"
    with ExecutionJournal(execution, make_v2()):
        pass
    with TestClient(create_dashboard_app(execution)) as client:
        assert PATH not in client.get("/openapi.json").json()["paths"]
    source = Source("STUB", "XAUUSD", environment, 1000,
                    "FIXTURE" if environment == "SYNTHETIC" else "SNAPSHOT")
    with Journal(market, source) as journal:
        begin(journal)
        seed(journal, 0, 120)
    with TestClient(create_dashboard_app(execution, market)) as client:
        routes = client.get("/openapi.json").json()["paths"]
        assert set(routes[PATH]) == {"get"}
        response = client.get(PATH, params={"frame": "M1", "limit": 1})
        assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
        body = response.json()
        assert body["source"]["environment"] == environment
        assert body["execution_allowed"] is False and body["qualified"] is False
        assert body["fresh"] is False
        assert body["candles"][0]["complete"]
        assert client.get(PATH, params={"frame": "H1"}).status_code == 422
        assert client.get(PATH, params={"limit": 0}).status_code == 422
        assert client.post(PATH).status_code == 405
        assert client.get("/api/v2/system/status").json()["dashboard_scope"] == "SYNTHETIC_ONLY"
        assert client.get("/api/v2/signals/latest").json()["items"] == []
    with TestClient(create_dashboard_app(execution, execution)) as client:
        assert client.get(PATH).status_code == 503
