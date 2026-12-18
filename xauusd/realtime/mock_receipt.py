"""Receipt-only bridge rehearsal for generated Phase 05A v2 mock snapshots.

No broker, network, order, price or execution interface. This exercises message
handling, not eligibility, qualification, risk or trade execution.
"""

from datetime import datetime, timedelta, timezone
import re

SCHEMA = "quantlab.mock-receipt.v1"
SCOPE = "SYNTHETIC_RECEIPT_ONLY"
_FIELDS = {"schema", "scope", "config_hash", "signal_id", "experiment_id",
           "generation", "observed_at", "expires_at"}
_SHA = re.compile(r"[0-9a-f]{64}")


def _hash(value):
    if type(value) is not str or not _SHA.fullmatch(value):
        raise ValueError("invalid fixture identity")
    return value


def _stamp(value):
    if type(value) is str:
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("fixture clock must be aware")
    return value.astimezone(timezone.utc)


def _generation(value):
    if type(value) is not int or value < 0:
        raise ValueError("invalid fixture generation")
    return value


def envelope_from_latest(row, *, observed_at):
    """Project one generated mock API v2 latest row into receipt metadata.

    observed_at MUST be the fixture clock used for that API read, not the
    consumer's wall clock. Labels are validation guards, not proof of source.
    The caller must use the generated mock fixture; no API IO is performed.
    """
    try:
        source = row["source"]
        if (row["execution_contract_version"] != "2.0.0"
                or row["experimental_status"] != "EXPERIMENTAL"
                or row["historical_qualification"] != "NOT_QUALIFIED"
                or source["synthetic"] is not True
                or source["provider"] != "MOCK_V1"
                or source["symbol"] != "XAUUSD"
                or source["instrument"] != "XAUUSD"
                or row["current_eligibility"] != "ELIGIBLE"
                or row["published_direction"] not in ("BUY", "SELL")
                or row["publication_invalidation_reason"] is not None
                or row["invalidation_reason"] is not None
                or not isinstance(row["candidate_entry_plan"], dict)
                or not row["candidate_entry_plan"]
                or not isinstance(row["validated_executable_reference"], dict)
                or not row["validated_executable_reference"]):
            raise ValueError("fixture row is not eligible for receipt rehearsal")
        observed = _stamp(observed_at)
        published = _stamp(row["published_at"])
        expires = _stamp(row["expires_at"])
        deadline = _stamp(row["entry_deadline"])
        remaining = row["remaining_entry_window_us"]
        if not published <= observed < expires <= deadline:
            raise ValueError("invalid fixture time window")
        if type(remaining) is not int or remaining <= 0:
            raise ValueError("fixture window unavailable")
        cutoff = min(expires, observed + timedelta(microseconds=remaining))
        return {
            "schema": SCHEMA, "scope": SCOPE,
            "config_hash": _hash(row["config_hash"]),
            "signal_id": _hash(row["signal_id"]),
            "experiment_id": _hash(row["experiment_id"]),
            "generation": _generation(row["generation"]),
            "observed_at": observed.isoformat(), "expires_at": cutoff.isoformat(),
        }
    except (KeyError, AttributeError, TypeError, OverflowError) as exc:
        raise ValueError("invalid fixture snapshot") from exc


class MockReceiptConsumer:
    """A single-session offline sink; no callbacks, trades or external IO.

    Successful receipt means only that metadata arrived once within a virtual
    time window. It does not authorize a trade or revalidate current gates.
    Session restart deliberately does not claim persistent idempotence.
    """

    def __init__(self, *, config_hash, generation):
        self._config_hash = _hash(config_hash)
        self._generation = _generation(generation)
        self._seen = set()
        self._clock = None
        self._stopped = False

    def emergency_stop(self):
        self._stopped = True

    def consume(self, payload, *, at):
        def result(code):
            return {"scope": SCOPE, "receipt": code, "order_created": False}

        if self._stopped:
            return result("STOPPED")
        try:
            now = _stamp(at)
        except (ValueError, TypeError, OverflowError):
            self.emergency_stop()
            return result("INVALID_CLOCK")
        if self._clock is not None and now < self._clock:
            self.emergency_stop()
            return result("CLOCK_REGRESSION")
        self._clock = now
        try:
            if (type(payload) is not dict or set(payload) != _FIELDS
                    or payload["schema"] != SCHEMA or payload["scope"] != SCOPE):
                raise ValueError("invalid fixture envelope")
            config = _hash(payload["config_hash"])
            signal = _hash(payload["signal_id"])
            _hash(payload["experiment_id"])
            generation = _generation(payload["generation"])
            observed, expires = _stamp(payload["observed_at"]), _stamp(payload["expires_at"])
            if not observed < expires:
                raise ValueError("invalid fixture window")
        except (ValueError, TypeError, OverflowError):
            return result("INVALID_ENVELOPE")
        if config != self._config_hash or generation != self._generation:
            return result("IDENTITY_MISMATCH")
        if now < observed:
            return result("NOT_YET_OBSERVED")
        if now >= expires:
            return result("EXPIRED")
        if signal in self._seen:
            return result("DUPLICATE")
        self._seen.add(signal)
        return result("RECEIVED_MOCK")


def export_summary(*, git_sha, timeframe, row, observed_at, payload, invalidated,
                   expired, receipts):
    """Summarize one #140 rehearsal. Only emit allowlisted metadata."""
    if (type(git_sha) is not str or not re.fullmatch("[0-9a-f]{40}", git_sha)
            or timeframe not in ("M5", "M15")):
        raise ValueError("invalid rehearsal identity")
    if envelope_from_latest(row, observed_at=observed_at) != payload:
        raise ValueError("receipt does not match snapshot")
    keys = ("source", "config_hash", "signal_id", "experiment_id", "generation",
            "execution_contract_version", "experimental_status", "historical_qualification")
    for snapshot, state in ((row, "ELIGIBLE"), (invalidated, "INVALIDATED"), (expired, "EXPIRED")):
        if (type(snapshot) is not dict or snapshot.get("timeframe") != timeframe
                or snapshot.get("current_eligibility") != state
                or snapshot.get("scope", "SYNTHETIC_ONLY") != "SYNTHETIC_ONLY"
                or snapshot.get("source", {}).get("synthetic") is not True
                or type(snapshot.get("generation")) is not int
                or any(snapshot.get(k) != row[k] for k in keys)):
            raise ValueError("inconsistent mock snapshot")

    codes = ("RECEIVED_MOCK", "DUPLICATE", "STOPPED", "STOPPED", "EXPIRED")
    if len(receipts) != len(codes):
        raise ValueError("incomplete rehearsal")
    for result, code in zip(receipts, codes):
        if (result != {"scope": SCOPE, "receipt": code, "order_created": False}
                or result["order_created"] is not False):
            raise ValueError("unexpected receipt")
    # INVALIDATED is refused before consumption. EXPIRED is counted once
    # via the fresh session. Both post-stop attempts are rejected.
    return {"schema": "quantlab.mock-summary.v1", "scope": "SYNTHETIC_ONLY",
            "git_sha": git_sha, "timeframe": timeframe, "config_hash": payload["config_hash"],
            "generation": payload["generation"], "signal_id": payload["signal_id"],
            "experiment_id": payload["experiment_id"],
            "statuses": [codes[0], codes[1], invalidated["current_eligibility"], codes[-1]],
            "sticky_stop": True, "rejected_events": len(codes) - codes.count("RECEIVED_MOCK") + 1,
            "pilot": "NO-GO", "authorized": False}
