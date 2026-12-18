"""Synthetic-only integration: observed writer -> read-only API -> mock receipt.

No MT5, external transport, orders, historical data or actual pilot.
"""

from dataclasses import replace
from datetime import timedelta
import json
import os
import subprocess

from fastapi.testclient import TestClient
import pytest

from synthetic_watermark import SyntheticWatermark
from test_phase_05a_latency_v2 import BUY, SELL, SOURCE, entry_quote, make_v2, warm_input
from test_phase_05a_writer_integration import ControlledClock
from xauusd.realtime import storage
from xauusd.realtime.adapters import event_for
from xauusd.realtime.api_v2 import create_v2_app
from xauusd.realtime.mock_receipt import MockReceiptConsumer, envelope_from_latest, export_summary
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
            duplicate = sink.consume(payload, at=clock.wall)
            assert duplicate["receipt"] == "DUPLICATE"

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
            stops = [sink.consume(payload, at=clock.wall) for _ in range(2)]
            assert all(r["receipt"] == "STOPPED" for r in stops)

            clock.set(close + timedelta(seconds=5))
            expired = latest(client)
            assert expired["current_eligibility"] == "EXPIRED"
            with pytest.raises(ValueError):
                envelope_from_latest(expired, observed_at=clock.wall)
            # New mock session is not a persistent idempotency claim.
            fresh_sink = MockReceiptConsumer(config_hash=row["config_hash"], generation=row["generation"])
            late = fresh_sink.consume(payload, at=clock.wall)
            assert late == {
                "scope": "SYNTHETIC_RECEIPT_ONLY", "receipt": "EXPIRED", "order_created": False}

            args = dict(git_sha=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
                        timeframe=case[0], row=row, observed_at=payload["observed_at"],
                        payload=payload, invalidated=invalid, expired=expired,
                        receipts=[result, duplicate, *stops, late])
            summary = export_summary(**args)
            assert summary["rejected_events"] == 5 and summary["sticky_stop"]
            assert summary["authorized"] is False and summary["pilot"] == "NO-GO"
            assert summary["statuses"] == ["RECEIVED_MOCK", "DUPLICATE", "INVALIDATED", "EXPIRED"]
            assert set(summary) == {"schema", "scope", "git_sha", "timeframe", "config_hash",
                                    "generation", "signal_id", "experiment_id", "statuses",
                                    "sticky_stop", "rejected_events", "pilot", "authorized"}
            for change in (dict(git_sha="bad"), dict(timeframe="M1"),
                           dict(expired=dict(expired, signal_id="0"*64)),
                           dict(invalidated=dict(invalid, scope="LIVE")),
                           dict(receipts=[result, duplicate, *stops, result])):
                with pytest.raises(ValueError):
                    export_summary(**(args | change))
            # Always exercise actual exclusive creation and readback in the
            # isolated test directory; optional external export is additional.
            output = tmp_path / (case[0] + ".json")
            with output.open("x", encoding="utf8") as stream:
                json.dump(summary, stream, sort_keys=True)
            assert json.loads(output.read_text(encoding="utf8")) == summary
            with pytest.raises(FileExistsError):
                with output.open("x", encoding="utf8"):
                    pytest.fail("existing receipt was overwritten")
            assert json.loads(output.read_text(encoding="utf8")) == summary
            if directory := os.getenv("P8_OUTPUT_DIR"):
                with open(os.path.join(directory, case[0]+".json"), "x", encoding="utf8") as stream:
                    json.dump(summary, stream, sort_keys=True)
