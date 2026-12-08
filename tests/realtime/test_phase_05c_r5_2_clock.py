"""Phase 05C-R5.2: symmetric clock envelope, periodic re-attestation, UTC consensus.

All clocks, providers and HTTPS responses here are synthetic; no network is used.
"""

from contextlib import closing
from datetime import timedelta
from email.utils import format_datetime
from itertools import count
import json
import sqlite3

import pytest

from test_phase_05c_r3_iqa_delta import BINDING, START, Sim, SimFeed, SimStop
from xauusd.realtime.market_data import tick_capture
from xauusd.realtime.market_data.batch import (
    ANCHOR_TOLERANCE_NS, EPOCH, STEP_TOLERANCE_NS, ClockAnomaly, Page, ReadClock, utc_at,
)
from xauusd.realtime.market_data.storage_limits import MIB, StorageLimits
from xauusd.realtime.market_data.tick_journal import TickJournal
from xauusd.realtime.market_data.utc_reference import (
    DEFAULT_PROVIDERS, REATTEST_MAX_S, REATTEST_MIN_S, Provider, UTCConsensus, UTCObservation,
    acquire, check_providers, check_reattest_seconds,
)

SECOND_NS = 1_000_000_000
GOOGLE = "https://www.google.com/generate_204"
CLOUDFLARE = "https://www.cloudflare.com/cdn-cgi/trace"


class Clocks:
    """Independent wall (microseconds) and monotonic (nanoseconds) clocks."""

    def __init__(self):
        self.wall_us, self.mono_ns = 1_800_000_000_000_000, 10**12

    def wall(self):
        return EPOCH + timedelta(microseconds=self.wall_us)

    def mono(self):
        return self.mono_ns


def sampler():
    clocks = Clocks()
    clock = ReadClock(clocks.wall, clocks.mono)
    clock.sample()
    return clocks, clock


def advance(clocks, wall_ahead_ns, seconds=7_200):
    """Advance wall by ``seconds``; the monotonic clock by the same minus the
    given lead. Positive: wall runs ahead of monotonic; negative: behind."""
    clocks.wall_us += seconds * 1_000_000
    clocks.mono_ns += seconds * SECOND_NS - wall_ahead_ns


def accepted(clock):
    try:
        clock.sample()
    except ClockAnomaly as error:
        assert str(error) == "CLOCK_SKEW"
        return False
    return True


# --- Envelope matrix ---------------------------------------------------------

@pytest.mark.parametrize("direction", [1, -1], ids=["wall_ahead", "wall_behind"])
@pytest.mark.parametrize("delta, ok", [(-1, True), (0, True), (1, False)],
                         ids=["limit_minus_1ns", "limit_exact", "limit_plus_1ns"])
def test_step_envelope_is_symmetric_at_the_boundary(direction, delta, ok):
    clocks, clock = sampler()
    advance(clocks, direction * (STEP_TOLERANCE_NS + delta))
    assert accepted(clock) is ok


@pytest.mark.parametrize("direction", [1, -1], ids=["wall_ahead", "wall_behind"])
@pytest.mark.parametrize("delta, ok", [(-1, True), (0, True), (1, False)],
                         ids=["limit_minus_1ns", "limit_exact", "limit_plus_1ns"])
def test_cumulative_envelope_against_anchor_is_symmetric_at_the_boundary(direction, delta, ok):
    clocks, clock = sampler()
    per_step = ANCHOR_TOLERANCE_NS // 5
    assert per_step <= STEP_TOLERANCE_NS
    for _ in range(4):
        advance(clocks, direction * per_step)
        assert accepted(clock)
    # Fifth step reaches the cumulative limit exactly, while staying far
    # inside the per-step limit.
    advance(clocks, direction * (per_step + delta))
    assert accepted(clock) is ok


@pytest.mark.parametrize("lead_ns", [0, 1, 50_000_000, STEP_TOLERANCE_NS,
                                     STEP_TOLERANCE_NS + 1, 2 * SECOND_NS - 1, 3_600 * SECOND_NS])
def test_ahead_and_behind_have_identical_verdicts(lead_ns):
    verdicts = []
    for direction in (1, -1):
        clocks, clock = sampler()
        advance(clocks, direction * lead_ns)
        verdicts.append(accepted(clock))
    assert verdicts[0] is verdicts[1] is (lead_ns <= STEP_TOLERANCE_NS)


def test_previously_tolerated_forward_steps_are_now_rejected():
    clocks, clock = sampler()
    advance(clocks, 1_999_000_000)  # accepted by R5.1 (+2 s envelope)
    assert not accepted(clock)


def test_wall_regression_is_rejected_regardless_of_envelope():
    clocks, clock = sampler()
    clocks.wall_us -= 1
    clocks.mono_ns += 1
    with pytest.raises(ClockAnomaly, match="CLOCK_REGRESSION"):
        clock.sample()
    clocks, clock = sampler()
    clocks.mono_ns -= 1
    with pytest.raises(ClockAnomaly, match="CLOCK_MONOTONIC_REGRESSION"):
        clock.sample()


def test_reanchor_resets_cumulative_envelope_only_for_the_latest_sample():
    clocks, clock = sampler()
    for _ in range(4):
        advance(clocks, 60_000_000)
        assert accepted(clock)
    stale = clock.anchor
    with pytest.raises(ClockAnomaly, match="CLOCK_REANCHOR_UNATTESTED"):
        clock.reanchor(stale)
    with pytest.raises(ClockAnomaly, match="CLOCK_REANCHOR_UNATTESTED"):
        clock.reanchor(None)
    assert clock.anchor == stale
    clock.reanchor(clock.previous)
    for _ in range(4):
        advance(clocks, 60_000_000)
        assert accepted(clock)
    advance(clocks, 60_000_000)
    assert not accepted(clock)


# --- UTC consensus and provider configuration ---------------------------------

def observation(reference_ms, mono_ns, challenge="a" * 32, source=GOOGLE, rtt=0):
    return UTCObservation(reference_ms, mono_ns, mono_ns + rtt, challenge, source)


def test_consensus_records_every_disclosed_provider():
    consensus = UTCConsensus((observation(START, 10**12), observation(START + 200, 10**12, source=CLOUDFLARE)),
                             "a" * 32)
    evidence = consensus.check(START, 10**12, 0)
    assert evidence["quorum"] == 2
    assert [p["source"] for p in evidence["providers"]] == [GOOGLE, CLOUDFLARE]
    assert GOOGLE in evidence["source"] and CLOUDFLARE in evidence["source"]
    assert evidence["disagreement_ns"] == 200_000_000
    assert evidence["challenge"] == "a" * 32


def test_disagreeing_providers_reject_even_if_one_matches_the_host_clock():
    consensus = UTCConsensus((observation(START, 10**12), observation(START + 3_000, 10**12, source=CLOUDFLARE)),
                             "a" * 32)
    with pytest.raises(ClockAnomaly, match="CLOCK_ATTESTATION_DISAGREEMENT"):
        consensus.check(START, 10**12, 0)


def test_agreeing_providers_reject_a_wrong_host_clock():
    consensus = UTCConsensus((observation(START, 10**12), observation(START, 10**12, source=CLOUDFLARE)),
                             "a" * 32)
    with pytest.raises(ClockAnomaly, match="CLOCK_ATTESTATION_MISMATCH"):
        consensus.check(START + 2_000, 10**12, 0)


@pytest.mark.parametrize("observations", [
    (observation(START, 10**12),),
    (observation(START, 10**12), observation(START, 10**12)),
    (observation(START, 10**12), observation(START, 10**12, "b" * 32, CLOUDFLARE)),
], ids=["single", "same_host", "split_challenge"])
def test_consensus_requires_two_distinct_hosts_sharing_one_challenge(observations):
    with pytest.raises(ClockAnomaly, match="CLOCK_ATTESTATION_QUORUM"):
        UTCConsensus(observations, "a" * 32).check(START, 10**12, 0)


def test_provider_and_interval_configuration_is_validated():
    assert [p.url for p in DEFAULT_PROVIDERS] == [GOOGLE, CLOUDFLARE]
    assert Provider.parse(GOOGLE) == Provider("www.google.com", "/generate_204", 204)
    assert Provider.parse(CLOUDFLARE).status == 200
    for bad in ("http://www.google.com/generate_204", "https://www.google.com/x?y=1",
                "https://user@www.google.com/", "https://www.google.com:8443/", "https:///x"):
        with pytest.raises(ValueError):
            Provider.parse(bad)
    with pytest.raises(ValueError):
        check_providers(DEFAULT_PROVIDERS[:1])
    with pytest.raises(ValueError):
        check_providers((DEFAULT_PROVIDERS[0], DEFAULT_PROVIDERS[0]))
    assert check_reattest_seconds(REATTEST_MIN_S) == REATTEST_MIN_S
    assert check_reattest_seconds(REATTEST_MAX_S) == REATTEST_MAX_S == 900
    for bad in (REATTEST_MIN_S - 1, REATTEST_MAX_S + 1):
        with pytest.raises(ValueError):
            check_reattest_seconds(bad)


class FakeResponse:
    def __init__(self, status, headers):
        self.status, self.headers = status, headers

    def getheaders(self):
        return self.headers

    def getheader(self, name):
        return next((v for k, v in self.headers if k.lower() == name.lower()), None)


def fake_https(responses, requests):
    class Connection:
        def __init__(self, host, timeout):
            self.host = host

        def request(self, method, url, headers):
            requests.append((self.host, url))

        def getresponse(self):
            outcome = responses[self.host]
            if isinstance(outcome, Exception):
                raise outcome
            return outcome

        def close(self):
            pass
    return Connection


def test_acquire_queries_all_providers_with_one_challenge_without_network():
    date = format_datetime(utc_at(START), usegmt=True)
    ticks = count(10**12, 10_000_000)
    requests = []
    connect = fake_https({"www.google.com": FakeResponse(204, [("Date", date)]),
                          "www.cloudflare.com": FakeResponse(200, [("Date", date)])}, requests)
    consensus = acquire(lambda: next(ticks), connect=connect)
    assert [host for host, _ in requests] == ["www.google.com", "www.cloudflare.com"]
    assert len({url.split("nonce=")[1] for _, url in requests}) == 1
    assert [o.source for o in consensus.observations] == [GOOGLE, CLOUDFLARE]
    assert all(o.challenge == consensus.challenge for o in consensus.observations)


@pytest.mark.parametrize("cloudflare", [
    FakeResponse(503, [("Date", "x")]), OSError("unreachable"), FakeResponse(200, []),
    FakeResponse(200, [("Date", "garbage")]),
], ids=["status", "transport", "no_date", "bad_date"])
def test_any_unavailable_provider_rejects_the_attestation(cloudflare):
    date = format_datetime(utc_at(START), usegmt=True)
    ticks = count(10**12, 10_000_000)
    connect = fake_https({"www.google.com": FakeResponse(204, [("Date", date)]),
                          "www.cloudflare.com": cloudflare}, [])
    with pytest.raises(ClockAnomaly, match="CLOCK_REFERENCE_UNAVAILABLE"):
        acquire(lambda: next(ticks), connect=connect)


# --- Journal: renewal keeps the writer epoch and never fences its owner -------

def publish(journal, at):
    cursor = journal.checkpoint()[0]
    journal.ingest((Page(cursor, cursor + 1000, at, 0, ()),), at, journal.checkpoint())


def epoch(path):
    with closing(sqlite3.connect(path)) as db:
        return db.execute("SELECT epoch FROM pilot_writer_epoch").fetchone()[0]


def test_renewing_writer_stays_owner_and_other_writers_stay_fenced(tmp_path):
    path = tmp_path / "j.db"
    with closing(TickJournal(path, BINDING, START, require_attestation=True)) as a, \
            closing(TickJournal(path, BINDING, START, require_attestation=True)) as b:
        a.attest(observation(START, 100, "a" * 32), START, 100)
        assert a.writer_epoch == epoch(path) == 1
        a.attest(observation(START + 2000, 200, "b" * 32), START + 2000, 200, renew=True)
        assert a.writer_epoch == epoch(path) == 1
        publish(a, START + 3000)
        # A writer that never attested cannot renew its way into ownership.
        with pytest.raises(RuntimeError, match="Stale batch collector"):
            b.attest(observation(START + 3000, 300, "c" * 32), START + 3000, 300, renew=True)
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            publish(b, START + 4000)
        assert epoch(path) == 1
        # A fresh (non-renewal) attestation takes over and fences the old owner.
        b.attest(observation(START + 4000, 400, "d" * 32), START + 4000, 400)
        assert b.writer_epoch == epoch(path) == 2
        with pytest.raises(RuntimeError, match="Stale batch collector"):
            a.attest(observation(START + 5000, 500, "e" * 32), START + 5000, 500, renew=True)
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            publish(a, START + 5000)
        b.attest(observation(START + 5000, 500, "f" * 32), START + 5000, 500, renew=True)
        publish(b, START + 6000)
        assert b.writer_epoch == epoch(path) == 2


def test_renewal_rejects_replayed_challenge_and_does_not_clear_a_latch(tmp_path):
    path = tmp_path / "j.db"
    with closing(TickJournal(path, BINDING, START, require_attestation=True)) as journal:
        journal.attest(observation(START, 100, "a" * 32), START, 100)
        before = journal.checkpoint()
        with pytest.raises(ClockAnomaly, match="CLOCK_ATTESTATION_REPLAY"):
            journal.attest(observation(START + 1000, 200, "a" * 32), START + 1000, 200, renew=True)
        assert journal.checkpoint() == before
        journal.append("FAULT", START + 1000, {"reason": "CLOCK_SKEW", "window": None, "clock_latch": True},
                       expected=journal.checkpoint())
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            journal.attest(observation(START + 2000, 300, "b" * 32), START + 2000, 300, renew=True)
        assert journal.clock_untrusted()


# --- Collector: periodic re-attestation ---------------------------------------

class Reference:
    """Synthetic UTC consensus from two providers with fresh challenges."""

    def __init__(self, sim, *, fail_on=None, offset_ms=0):
        self.sim, self.calls, self.fail_on, self.offset_ms = sim, 0, fail_on, offset_ms
        self.mono0, self.utc0 = sim.mono_ns, sim.wall_ms

    def true_utc(self, mono_ns):
        return self.utc0 + (mono_ns - self.mono0) // 1_000_000

    def __call__(self, timer):
        self.calls += 1
        if self.fail_on is not None and self.calls >= self.fail_on:
            raise OSError("provider unreachable")
        now = timer()
        offset = self.offset_ms if self.calls > 1 else 0
        challenge = f"{self.calls:032x}"
        return UTCConsensus(tuple(observation(self.true_utc(now) + offset, now, challenge, source)
                                  for source in (GOOGLE, CLOUDFLARE)), challenge)


def run(path, sim, reference, polls, *, reattest_s):
    return tick_capture._collect(SimFeed(sim), path, SimStop(sim, polls), timer_ns=sim.timer,
                                 reference_provider=reference, reattest_ns=int(reattest_s * SECOND_NS),
                                 storage_limits=StorageLimits(0, 512 * MIB))


def inputs(path):
    with closing(sqlite3.connect(path)) as db:
        rows = db.execute("SELECT kind, payload FROM inputs ORDER BY id").fetchall()
        trust = db.execute("SELECT status FROM clock_trust").fetchone()
    return [(kind, json.loads(payload)) for kind, payload in rows], trust and trust[0]


def drifting(polls, step_ms):
    sim = Sim(START + 10_000)
    sim.steps = {n: step_ms for n in range(1, polls + 1)}
    return sim


def test_slow_drift_latches_without_reattestation(tmp_path):
    path = tmp_path / "j.db"
    sim = drifting(12, 40)
    reference = Reference(sim)
    assert run(path, sim, reference, 12, reattest_s=900) is False
    rows, trust = inputs(path)
    assert trust == "UNTRUSTED"
    assert rows[-1][0] == "FAULT" and rows[-1][1]["reason"] == "CLOCK_SKEW"
    assert reference.calls == 1


def test_successful_reattestation_reanchors_and_keeps_ownership(tmp_path):
    path = tmp_path / "j.db"
    sim = drifting(12, 40)  # 480 ms total: inside attestation uncertainty
    reference = Reference(sim)
    run(path, sim, reference, 12, reattest_s=4)
    rows, trust = inputs(path)
    kinds = [kind for kind, _ in rows]
    assert trust == "TRUSTED" and "FAULT" not in kinds
    renewals = [payload for kind, payload in rows if kind == "CLOCK_ATTESTED" and payload.get("renewal")]
    assert len(renewals) >= 2 and reference.calls == 1 + len(renewals)
    assert all(p["quorum"] == 2 and {e["source"] for e in p["providers"]} == {GOOGLE, CLOUDFLARE}
               for p in renewals)
    # Publication continues after the last renewal under the same epoch.
    last_renewal = len(kinds) - 1 - kinds[::-1].index("CLOCK_ATTESTED")
    assert "BATCH" in kinds[last_renewal:]
    assert epoch(path) == 1


@pytest.mark.parametrize("failure, reason", [
    ({"fail_on": 2}, "CLOCK_REFERENCE_UNAVAILABLE"),
    ({"offset_ms": 5_000}, "CLOCK_ATTESTATION_MISMATCH"),
], ids=["provider_unavailable", "mismatch"])
def test_due_reattestation_failure_latches_before_any_new_publication(tmp_path, failure, reason):
    path = tmp_path / "j.db"
    sim = Sim(START + 10_000)
    reference = Reference(sim, **failure)
    assert run(path, sim, reference, 20, reattest_s=3) is False
    rows, trust = inputs(path)
    kinds = [kind for kind, _ in rows]
    assert trust == "UNTRUSTED"
    assert rows[-1][0] == "FAULT"
    assert rows[-1][1]["reason"] == reason and rows[-1][1]["clock_latch"] is True
    assert kinds.count("CLOCK_ATTESTED") == 1 and "BATCH" in kinds
    assert reference.calls == 2
    # A later collector without fresh attestation publishes nothing new.
    tick_capture.collect_synthetic(SimFeed(sim), path, SimStop(sim, 3), timer_ns=sim.timer)
    assert [kind for kind, _ in inputs(path)[0]] == kinds


def test_replayed_challenge_at_reattestation_latches(tmp_path):
    path = tmp_path / "j.db"
    sim = Sim(START + 10_000)

    def replaying(timer):
        now = timer()
        return UTCConsensus(tuple(observation(sim.wall_ms, now, "a" * 32, source)
                                  for source in (GOOGLE, CLOUDFLARE)), "a" * 32)

    assert run(path, sim, replaying, 20, reattest_s=3) is False
    rows, trust = inputs(path)
    assert trust == "UNTRUSTED" and rows[-1][1]["reason"] == "CLOCK_ATTESTATION_REPLAY"


def test_pilot_entrypoint_validates_providers_and_interval_before_connecting(tmp_path):
    sim = Sim(START + 10_000)
    feed = SimFeed(sim)
    limits = StorageLimits(0, 512 * MIB)
    with pytest.raises(ValueError):
        tick_capture.collect(feed, tmp_path / "a.db", SimStop(sim, 1), storage_limits=limits,
                             providers=DEFAULT_PROVIDERS[:1])
    with pytest.raises(ValueError):
        tick_capture.collect(feed, tmp_path / "b.db", SimStop(sim, 1), storage_limits=limits,
                             reattest_seconds=REATTEST_MAX_S + 1)
    assert feed.connects == 0
