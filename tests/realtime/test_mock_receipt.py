from datetime import datetime, timedelta, timezone
import json

import unittest

from xauusd.realtime.mock_receipt import envelope_from_latest, MockReceiptConsumer

NOW = datetime(2026, 3, 26, 10, tzinfo=timezone.utc)
CONFIG = "a" * 64
SIGNAL = "b" * 64
EXPERIMENT = "c" * 64


def row():
    # Constructed fixture: not broker data, not a qualified signal.
    return {
        "execution_contract_version": "2.0.0",
        "experimental_status": "EXPERIMENTAL",
        "historical_qualification": "NOT_QUALIFIED",
        "source": {"synthetic": True, "provider": "MOCK_V1",
                   "symbol": "XAUUSD", "instrument": "XAUUSD"},
        "current_eligibility": "ELIGIBLE",
        "published_direction": "BUY",
        "publication_invalidation_reason": None,
        "invalidation_reason": None,
        "candidate_entry_plan": {"fixture_only": True},
        "validated_executable_reference": {"fixture_only": True},
        "published_at": NOW.isoformat(),
        "expires_at": (NOW + timedelta(seconds=5)).isoformat(),
        "entry_deadline": (NOW + timedelta(seconds=5)).isoformat(),
        "remaining_entry_window_us": 2_000_000,
        "config_hash": CONFIG,
        "signal_id": SIGNAL,
        "experiment_id": EXPERIMENT,
        "generation": 2,
    }


def envelope():
    return envelope_from_latest(row(), observed_at=NOW)


def consumer():
    return MockReceiptConsumer(config_hash=CONFIG, generation=2)


class TestMockReceipt(unittest.TestCase):
    def test_receipt_projection_and_json_round_trip(self):
        projected = envelope()
        assert projected["expires_at"] == (NOW + timedelta(seconds=2)).isoformat()
        assert "published_direction" not in projected
        assert "candidate_entry_plan" not in projected
        assert "validated_executable_reference" not in projected
        sink = consumer()
        payload = json.loads(json.dumps(projected))
        assert sink.consume(payload, at=NOW) == {
            "scope": "SYNTHETIC_RECEIPT_ONLY", "receipt": "RECEIVED_MOCK", "order_created": False}
        assert sink.consume(payload, at=NOW)["receipt"] == "DUPLICATE"


    def test_invalid_snapshot_is_rejected(self):
        for change in [
        {"source": {"synthetic": False, "provider": "MOCK_V1", "symbol": "XAUUSD", "instrument": "XAUUSD"}},
        {"source": {"synthetic": True, "provider": "BROKER", "symbol": "XAUUSD", "instrument": "XAUUSD"}},
        {"historical_qualification": "QUALIFIED"},
        {"experimental_status": "LIVE"},
        {"current_eligibility": "PENDING"},
        {"published_direction": "NO_TRADE"},
        {"publication_invalidation_reason": "GATE"},
        {"invalidation_reason": "SUPERSEDED"},
        {"remaining_entry_window_us": 0},
        {"remaining_entry_window_us": True},
        {"generation": True},
        {"candidate_entry_plan": None},
        {"validated_executable_reference": None},
        {"signal_id": "not-sha"},
        {"expires_at": NOW.isoformat()},
        {"published_at": (NOW + timedelta(seconds=1)).isoformat()},
    ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                envelope_from_latest({**row(), **change}, observed_at=NOW)


    def test_missing_input_rejects(self):
        source = row()
        source.pop("config_hash")
        with self.assertRaises(ValueError):
            envelope_from_latest(source, observed_at=NOW)


    def test_naive_clock_rejected(self):
        with self.assertRaises(ValueError):
            envelope_from_latest(row(), observed_at=NOW.replace(tzinfo=None))


    def test_exclusive_expiry_and_future_observation(self):
        payload = envelope()
        assert consumer().consume(payload, at=NOW - timedelta(microseconds=1))["receipt"] == "NOT_YET_OBSERVED"
        assert consumer().consume(payload, at=NOW + timedelta(seconds=2))["receipt"] == "EXPIRED"


    def test_payload_fail_closed(self):
        for field, value, reason in [
        ("generation", 3, "IDENTITY_MISMATCH"),
        ("config_hash", "d" * 64, "IDENTITY_MISMATCH"),
        ("scope", "LIVE", "INVALID_ENVELOPE"),
        ("price", 123, "INVALID_ENVELOPE"),
        ("expires_at", "invalid", "INVALID_ENVELOPE"),
        ("signal_id", "bad", "INVALID_ENVELOPE"),
    ]:
            with self.subTest(field=field):
                assert consumer().consume({**envelope(), field: value}, at=NOW)["receipt"] == reason


    def test_stop_is_sticky_with_no_resume(self):
        sink = consumer()
        sink.emergency_stop()
        assert sink.consume(envelope(), at=NOW)["receipt"] == "STOPPED"
        assert sink.consume(envelope(), at=NOW + timedelta(seconds=1))["receipt"] == "STOPPED"


    def test_clock_regression_permanently_stops_session(self):
        sink = consumer()
        assert sink.consume(envelope(), at=NOW + timedelta(seconds=1))["receipt"] == "RECEIVED_MOCK"
        assert sink.consume(envelope(), at=NOW)["receipt"] == "CLOCK_REGRESSION"
        assert sink.consume(envelope(), at=NOW + timedelta(seconds=1))["receipt"] == "STOPPED"


    def test_invalid_clock_permanently_stops_session(self):
        sink = consumer()
        assert sink.consume(envelope(), at=NOW.replace(tzinfo=None))["receipt"] == "INVALID_CLOCK"
        assert sink.consume(envelope(), at=NOW)["receipt"] == "STOPPED"


if __name__ == '__main__':
    unittest.main()
