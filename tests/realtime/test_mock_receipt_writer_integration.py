"""Synthetic-only integration: observed writer -> read-only API -> mock receipt.

No MT5, external transport, orders, historical data or actual pilot.
"""

from dataclasses import replace
from datetime import timedelta
import json

from fastapi.testclient import TestClient
import pytest

from synthetic_watermark import SyntheticWatermark
from test_phase_05a_latency_v2 import BUY, SELL, SOURCE, entry_quote, make_v2, warm_input
from test_phase_05a_writer_integration import ControlledClock
from xauusd.realtime import storage
from xauusd.realtime.adapters import event_for
from xauusd.realtime.api_v2 import create_v2_app
from xauusd.realtime.mock_receipt import MockReceiptConsumer, envelope_from_latest
from xauusd.realtime.storage import Journal


@pytest.mark.parametrize("case", (BUY, SELL), ids=("M5", "M15"))
def test_mock_receipt_from_observed_writer(case, tmp_path, monkeypatch):
    # Construct a real MOCK_V1 source before the journal is written. Never
    # rewrite API labels or accept rows from a real broker or imported dataset.
    source = replace(SOURCE, provider="MOCK_V1")
    prefix, strict = warm_input(case)
    close = strict.timestamp
    path = tmp_path / "receipt.db"
    watermark = SyntheticWatermark(path.with_suffix(".anchor"))
    watermark.provision()
    clock = ControlledClock(prefix[0].received_at, watermark)
    monkeypatch.setattr(storage, "monotonic_ns", lambda: clock.ns)
    url = f"/api/v2/signals/latest?timeframe={case[0]}&strategy_id=S01"

    def latest(client):
        response = client.get(url)
        assert response.status_code == 200
        row, = response.json()["items"]
        return row

    with Journal(path, make_v2(source), writer_timing=clock.timing) as journal:
        for event in prefix:
            clock.set(event.received_at)
            journal.append(replace(event, provider=source.provider))
        clock.set(close)
        assert journal.append(event_for(source, "HEARTBEAT", close))

        with TestClient(create_v2_app(path, clock=lambda: clock.wall,
                                      writer_timing=clock.timing)) as client:
            pending = latest(client)
            assert pending["current_eligibility"] == "PENDING"
            with pytest.raises(ValueError):
                envelope_from_latest(pending, observed_at=clock.wall)

            clock.set(close + timedelta(seconds=1))
            assert journal.append(replace(entry_quote(case, close, 1),
                                          provider=source.provider))
            offset = journal.offset
            row = latest(client)
            assert row["current_eligibility"] == "ELIGIBLE"
            assert row["source"]["synthetic"] is True
            assert row["source"]["provider"] == "MOCK_V1"
            assert row["historical_qualification"] == "NOT_QUALIFIED"
            assert row["published_direction"] == case[2]

            payload = json.loads(json.dumps(envelope_from_latest(row, observed_at=clock.wall)))
            assert set(payload) == {"schema", "scope", "config_hash", "signal_id",
                                    "experiment_id", "generation", "observed_at", "expires_at"}
            assert {key: payload[key] for key in ("config_hash", "signal_id", "experiment_id",
                                                  "generation")} == {
                key: row[key] for key in ("config_hash", "signal_id", "experiment_id", "generation")}
            sink = MockReceiptConsumer(config_hash=row["config_hash"], generation=row["generation"])
            result = sink.consume(payload, at=clock.wall)
            assert result == {"scope": "SYNTHETIC_RECEIPT_ONLY", "receipt": "RECEIVED_MOCK",
                              "order_created": False}
            assert sink.consume(payload, at=clock.wall)["receipt"] == "DUPLICATE"

            # The unbound reader must not provide a consumable receipt.
            with TestClient(create_v2_app(path, clock=lambda: clock.wall)) as unbound:
                invalid = latest(unbound)
                assert invalid["current_eligibility"] == "INVALIDATED"
                with pytest.raises(ValueError):
                    envelope_from_latest(invalid, observed_at=clock.wall)

            # Writer receipt is not authorization: API still says BLOCKED.
            system = client.get("/api/v2/system/status").json()
            assert system["live_broker_signal_readiness"] == "BLOCKED"
            assert system["live_broker_connectivity"] == "NOT_VERIFIED"
            assert client.post(url).status_code == 405
            assert journal.offset == offset

            sink.emergency_stop()
            assert sink.consume(payload, at=clock.wall)["receipt"] == "STOPPED"

            clock.set(close + timedelta(seconds=5))
            expired = latest(client)
            assert expired["current_eligibility"] == "EXPIRED"
            with pytest.raises(ValueError):
                envelope_from_latest(expired, observed_at=clock.wall)
            # New mock session is not a persistent idempotency claim.
            fresh_sink = MockReceiptConsumer(config_hash=row["config_hash"], generation=row["generation"])
            assert fresh_sink.consume(payload, at=clock.wall) == {
                "scope": "SYNTHETIC_RECEIPT_ONLY", "receipt": "EXPIRED", "order_created": False}
