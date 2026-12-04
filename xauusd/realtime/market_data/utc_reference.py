"""Acquire a fresh HTTPS UTC observation inside the pilot supervisor."""

from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from http.client import HTTPSConnection
from secrets import token_hex
from time import monotonic_ns

from .batch import ClockAnomaly, utc_ms

HOST = "www.google.com"
PATH = "/generate_204"
MAX_ROUND_TRIP_NS = 500_000_000
MAX_AGE_NS = 15_000_000_000
# HTTP Date has one-second resolution. The provider allowance is a pilot
# assumption to be qualified independently on the target host.
PROVIDER_ALLOWANCE_NS = 250_000_000


@dataclass(frozen=True)
class UTCObservation:
    reference_ms: int
    began_ns: int
    received_ns: int
    challenge: str

    def check(self, now_ms, observed_ns, accepted_ms):
        round_trip = self.received_ns - self.began_ns
        age = observed_ns - self.received_ns
        midpoint = self.began_ns + round_trip // 2
        uncertainty = 500_000_000 + PROVIDER_ALLOWANCE_NS + round_trip // 2
        if (not 0 <= round_trip <= MAX_ROUND_TRIP_NS or not 0 <= age <= MAX_AGE_NS
                or now_ms < accepted_ms or self.reference_ms <= 0
                or len(self.challenge) != 32 or any(c not in "0123456789abcdef" for c in self.challenge)
                or abs((now_ms - self.reference_ms) * 1_000_000 - (observed_ns - midpoint))
                > uncertainty):
            raise ClockAnomaly("CLOCK_ATTESTATION_MISMATCH")
        return {"source": f"https://{HOST}{PATH}", "reference_ms": self.reference_ms,
                "round_trip_ns": round_trip, "age_ns": age, "uncertainty_ns": uncertainty,
                "challenge": self.challenge}


def acquire(timer_ns=monotonic_ns):
    """Use a direct TLS connection with certificate and hostname verification."""
    from contextlib import closing

    challenge = token_hex(16)
    with closing(HTTPSConnection(HOST, timeout=2)) as connection:
        began = timer_ns()
        connection.request("GET", f"{PATH}?nonce={challenge}", headers={"Cache-Control": "no-cache, no-store"})
        response = connection.getresponse()
        received = timer_ns()
        dates = [value for key, value in response.getheaders() if key.lower() == "date"]
        if (response.status != 204 or response.getheader("Age") is not None or len(dates) != 1
                or not 0 <= received - began <= MAX_ROUND_TRIP_NS):
            raise ClockAnomaly("CLOCK_REFERENCE_UNAVAILABLE")
        try:
            reference = utc_ms(parsedate_to_datetime(dates[0])) + 500
        except (ValueError, TypeError, OverflowError, AttributeError):
            raise ClockAnomaly("CLOCK_REFERENCE_UNAVAILABLE") from None
    return UTCObservation(reference, began, received, challenge)
