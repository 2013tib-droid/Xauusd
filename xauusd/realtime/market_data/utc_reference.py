"""Acquire fresh HTTPS UTC observations inside the pilot supervisor.

Every attestation queries all configured providers with one fresh challenge
and accepts only if each provider independently places the host clock inside
its own uncertainty and the providers agree with one another. One provider
failing, being slow or disagreeing rejects the attestation (no fallback).
"""

from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from http.client import HTTPSConnection
from itertools import combinations
from secrets import token_hex
from time import monotonic_ns
from urllib.parse import urlsplit

from .batch import ClockAnomaly, utc_ms

HOST = "www.google.com"
PATH = "/generate_204"
MAX_ROUND_TRIP_NS = 500_000_000
MAX_AGE_NS = 15_000_000_000
# HTTP Date has one-second resolution. The provider allowance is a pilot
# assumption to be qualified independently on the target host.
PROVIDER_ALLOWANCE_NS = 250_000_000
MIN_PROVIDERS = 2
# Periodic re-attestation while the collector runs. The default keeps the
# cumulative wall/monotonic envelope (batch.ANCHOR_TOLERANCE_NS) above the
# maximum NTP slew; the ceiling keeps re-attestation at most 15 minutes apart.
REATTEST_DEFAULT_S = 300
REATTEST_MIN_S = 60
REATTEST_MAX_S = 900


@dataclass(frozen=True)
class Provider:
    """One disclosed HTTPS endpoint whose HTTP Date header is read."""

    host: str
    path: str
    status: int

    @property
    def url(self):
        return f"https://{self.host}{self.path}"

    @classmethod
    def parse(cls, url, status=None):
        parts = urlsplit(url)
        if (parts.scheme != "https" or not parts.hostname or parts.username or parts.password
                or parts.port or parts.query or parts.fragment or not parts.path.startswith("/")):
            raise ValueError("UTC provider must be a plain https://host/path URL")
        path = parts.path
        return cls(parts.hostname.lower(), path, status or (204 if path.endswith("/generate_204") else 200))


# Disclosed defaults: two operators with independent infrastructure.
DEFAULT_PROVIDERS = (
    Provider("www.google.com", "/generate_204", 204),
    Provider("www.cloudflare.com", "/cdn-cgi/trace", 200),
)


def check_providers(providers):
    providers = tuple(providers)
    if len(providers) < MIN_PROVIDERS or len({p.host for p in providers}) != len(providers):
        raise ValueError("At least two distinct UTC provider hosts are required")
    return providers


def check_reattest_seconds(seconds):
    if not REATTEST_MIN_S <= seconds <= REATTEST_MAX_S:
        raise ValueError(f"Re-attestation interval must be {REATTEST_MIN_S}-{REATTEST_MAX_S} s")
    return seconds


@dataclass(frozen=True)
class UTCObservation:
    reference_ms: int
    began_ns: int
    received_ns: int
    challenge: str
    source: str = f"https://{HOST}{PATH}"

    @property
    def midpoint_ns(self):
        return self.began_ns + (self.received_ns - self.began_ns) // 2

    @property
    def uncertainty_ns(self):
        return 500_000_000 + PROVIDER_ALLOWANCE_NS + (self.received_ns - self.began_ns) // 2

    def check(self, now_ms, observed_ns, accepted_ms):
        round_trip = self.received_ns - self.began_ns
        age = observed_ns - self.received_ns
        uncertainty = self.uncertainty_ns
        if (not 0 <= round_trip <= MAX_ROUND_TRIP_NS or not 0 <= age <= MAX_AGE_NS
                or now_ms < accepted_ms or self.reference_ms <= 0
                or len(self.challenge) != 32 or any(c not in "0123456789abcdef" for c in self.challenge)
                or abs((now_ms - self.reference_ms) * 1_000_000 - (observed_ns - self.midpoint_ns))
                > uncertainty):
            raise ClockAnomaly("CLOCK_ATTESTATION_MISMATCH")
        return {"source": self.source, "reference_ms": self.reference_ms,
                "round_trip_ns": round_trip, "age_ns": age, "uncertainty_ns": uncertainty,
                "challenge": self.challenge}


@dataclass(frozen=True)
class UTCConsensus:
    """Observations from distinct providers sharing one attestation challenge."""

    observations: tuple
    challenge: str

    def check(self, now_ms, observed_ns, accepted_ms):
        observations = tuple(self.observations)
        hosts = [urlsplit(o.source).hostname for o in observations]
        if (len(observations) < MIN_PROVIDERS or None in hosts or len(set(hosts)) != len(hosts)
                or any(o.challenge != self.challenge for o in observations)):
            raise ClockAnomaly("CLOCK_ATTESTATION_QUORUM")
        # Offset of UTC against the monotonic clock implied by each provider.
        disagreement = 0
        for a, b in combinations(observations, 2):
            spread = abs((a.reference_ms - b.reference_ms) * 1_000_000 - (a.midpoint_ns - b.midpoint_ns))
            if spread > a.uncertainty_ns + b.uncertainty_ns:
                raise ClockAnomaly("CLOCK_ATTESTATION_DISAGREEMENT")
            disagreement = max(disagreement, spread)
        evidence = [o.check(now_ms, observed_ns, accepted_ms) for o in observations]
        return {"source": " + ".join(o.source for o in observations), "quorum": len(evidence),
                "providers": evidence, "disagreement_ns": disagreement,
                "uncertainty_ns": min(e["uncertainty_ns"] for e in evidence),
                "challenge": self.challenge}


def observe(provider, challenge, timer_ns=monotonic_ns, connect=HTTPSConnection):
    """Use a direct TLS connection with certificate and hostname verification."""
    from contextlib import closing

    try:
        with closing(connect(provider.host, timeout=2)) as connection:
            began = timer_ns()
            connection.request("GET", f"{provider.path}?nonce={challenge}",
                               headers={"Cache-Control": "no-cache, no-store"})
            response = connection.getresponse()
            received = timer_ns()
            dates = [value for key, value in response.getheaders() if key.lower() == "date"]
            if (response.status != provider.status or response.getheader("Age") is not None
                    or len(dates) != 1 or not 0 <= received - began <= MAX_ROUND_TRIP_NS):
                raise ClockAnomaly("CLOCK_REFERENCE_UNAVAILABLE")
            reference = utc_ms(parsedate_to_datetime(dates[0])) + 500
    except ClockAnomaly:
        raise
    except Exception:
        raise ClockAnomaly("CLOCK_REFERENCE_UNAVAILABLE") from None
    return UTCObservation(reference, began, received, challenge, provider.url)


def acquire(timer_ns=monotonic_ns, providers=DEFAULT_PROVIDERS, *, connect=HTTPSConnection):
    """Query every provider with one fresh challenge; any failure rejects."""
    providers = check_providers(providers)
    challenge = token_hex(16)
    return UTCConsensus(tuple(observe(p, challenge, timer_ns, connect) for p in providers), challenge)
