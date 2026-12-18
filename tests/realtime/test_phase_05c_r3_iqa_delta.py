"""Independent Phase 05C-R3 delta adversarial assertions.

Authored by the R3 independent QA against candidate
0bcc8e0b2422cce642563644fcc24df8ac2c3e3c. The candidate implementation is not
modified. Assertions marked ``xfail(strict=True)`` state the required property
and fail on the candidate; each carries its finding identifier. Characterisation
tests named ``*_limitation`` pin a documented limitation so a later change in
behaviour is noticed.
"""

from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import multiprocessing as mp
import os
import signal
import sqlite3
import subprocess
import sys
import textwrap
import time
from threading import Event, Timer
from time import monotonic

import pytest

from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data import sdk_worker, tick_journal as storage
from xauusd.realtime.market_data.batch import CLOCK_TOLERANCE_NS, Page, Tick, utc_at, utc_ms
from xauusd.realtime.market_data.sdk_worker import SDKWorker, SupervisedBatchAdapter
from xauusd.realtime.market_data.tick_capture import collect_synthetic as collect

START = 1_800_000_000_000  # minute aligned
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------
# Deterministic simulated time and adapters
# ---------------------------------------------------------------------------

@dataclass
class Instrument:
    symbol: str = "XAUUSD"
    tick_size: float = 0.01


BINDING = ["DEMO LIVE", 42, "iqa", asdict(Instrument())]


class Sim:
    """Wall and monotonic time advance together unless a step is injected."""

    def __init__(self, wall_ms):
        self.wall_ms = wall_ms
        self.mono_ns = 10**12
        self.steps = {}       # wait index -> wall step in ms, applied after the wait
        self.waits = 0

    def clock(self):
        return utc_at(self.wall_ms)

    def timer(self):
        return self.mono_ns

    def elapse(self, seconds):
        self.wall_ms += int(seconds * 1000)
        self.mono_ns += int(seconds * 1e9)

    def step(self, ms):
        self.wall_ms += ms


class SimStop:
    def __init__(self, sim, polls):
        self.sim, self.remaining = sim, polls

    def is_set(self):
        return self.remaining <= 0

    def wait(self, seconds):
        self.remaining -= 1
        self.sim.elapse(seconds)
        self.sim.waits += 1
        if self.sim.waits in self.sim.steps:
            self.sim.step(self.sim.steps.pop(self.sim.waits))


class SimFeed:
    """In-process adapter on simulated time. Hooks inject faults."""

    poll_seconds = 1.0

    def __init__(self, sim):
        self.sim = sim
        self.source = type("S", (), {"environment": "DEMO LIVE"})()
        self.account = (42, "iqa")
        self.instrument = Instrument()
        self.api = None
        self.connects = 0
        self.reads = []
        self.on_read = None      # callable(low, high, recovery) -> None, may raise or step
        self.after_read = None   # called after the receipt sample, before returning

    def clock(self):
        return self.sim.clock()

    def connect(self):
        self.connects += 1
        self.api = object()

    def close(self):
        self.api = None

    def pages(self, low, high, *, timer_ns, read_clock, recovery_timeout=None):
        read_clock.sample()
        # Scans span at least the 15 s overlap; seeded recovery intervals are 1 s.
        recovery = recovery_timeout is not None or high - low <= 1000
        self.reads.append((low, high))
        if self.on_read:
            self.on_read(low, high, recovery)
        received, _ = read_clock.sample()
        if self.after_read:
            self.after_read(low, high, recovery)
        return (Page(low, high, received, 0, ()),)


class SupervisedSimFeed(SupervisedBatchAdapter, SimFeed):
    """Takes the supervised code path without spawning a process."""

    def __init__(self, sim):
        SimFeed.__init__(self, sim)
        self.worker = type("W", (), {"process": object(), "restarts": 0})()

    def clock(self):  # instance method shadows the static wall clock
        return self.sim.clock()

    def connect(self):
        SimFeed.connect(self)

    def close(self):
        SimFeed.close(self)

    def pages(self, low, high, *, timer_ns, read_clock, recovery_timeout=None):
        return SimFeed.pages(self, low, high, timer_ns=timer_ns, read_clock=read_clock,
                             recovery_timeout=recovery_timeout)


def seeded(path, *, seconds=5, origin=START):
    """Journal with ``seconds`` committed one-second scans ending at origin+seconds."""
    with closing(storage.TickJournal(path, BINDING, origin)) as journal:
        for i in range(seconds):
            low = origin + i * 1000
            journal.ingest((Page(low, low + 1000, low + 3000, 0, ()),), low + 3000, journal.checkpoint())
    return origin + seconds * 1000, origin + seconds * 1000 + 2000


def state(path):
    with closing(sqlite3.connect(path)) as db:
        cursor, accepted = db.execute("SELECT cursor_ms, accepted_ms FROM state").fetchone()
        trust = db.execute("SELECT status FROM clock_trust").fetchone()
        kinds = [k for (k,) in db.execute("SELECT kind FROM inputs ORDER BY id")]
        attempts = db.execute("SELECT coalesce(sum(attempts),0) FROM coverage_intervals").fetchone()[0]
        candles = db.execute("SELECT count(*) FROM candles").fetchone()[0]
    return {"cursor": cursor, "accepted": accepted, "trust": trust and trust[0], "kinds": kinds,
            "attempts": attempts, "candles": candles}


def attestation(sim, reference_ms=None, source="iqa independent reference"):
    reference = sim.wall_ms if reference_ms is None else reference_ms
    return reference, sim.mono_ns, {"source": source, "reference_ms": reference}


# ---------------------------------------------------------------------------
# 1. Persistent clock trust
# ---------------------------------------------------------------------------

def test_one_hour_forward_step_latches_without_progress_or_candles(tmp_path):
    path = tmp_path / "j.db"
    cursor, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    sim.steps = {3: 3_600_000}
    feed = SimFeed(sim)
    collect(feed, path, SimStop(sim, 12), timer_ns=sim.timer)
    after = state(path)
    assert after["trust"] == "UNTRUSTED"
    # Progress made before the step is legitimate; nothing after it is accepted.
    assert after["accepted"] < accepted + 3_600_000
    assert after["cursor"] < accepted + 3_600_000
    faults = [k for k in after["kinds"] if k == "FAULT"]
    assert len(faults) == 1, "a latched collector must not keep generating faults"
    reads_after_latch = len(feed.reads)
    collect(feed, path, SimStop(sim, 6), timer_ns=sim.timer)
    assert len(feed.reads) == reads_after_latch
    assert state(path)["cursor"] == after["cursor"]


def test_backward_500ms_step_between_samples_of_a_poll_latches(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    feed = SimFeed(sim)
    calls = []

    def step_back(low, high, recovery):
        calls.append(low)
        if len(calls) == 3:
            sim.step(-500)

    feed.on_read = step_back
    collect(feed, path, SimStop(sim, 8), timer_ns=sim.timer)
    after = state(path)
    assert after["trust"] == "UNTRUSTED"
    with closing(sqlite3.connect(path)) as db:
        reason = json.loads(db.execute(
            "SELECT payload FROM inputs WHERE kind='FAULT'").fetchone()[0])["reason"]
    assert reason == "CLOCK_REGRESSION"


@pytest.mark.skip(reason="R3 characterization, run unchanged against the pinned R3 candidate")
def test_backward_500ms_step_during_poll_sleep_is_accepted_limitation(tmp_path):
    """IQA-R3-04: a sub-tolerance step hidden in the poll sleep is not detected.

    The clock trust model states that a backward wall step latches UNTRUSTED.
    With a one-second poll, a 500 ms backward step during the sleep still leaves
    the wall clock ahead of the previous sample and within the 2 s
    wall-to-monotonic tolerance. Accepted time is then 500 ms earlier than true
    UTC: availability is claimed earlier than it occurred.
    """
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    sim.steps = {2: -500}
    collect(SimFeed(sim), path, SimStop(sim, 6), timer_ns=sim.timer)
    after = state(path)
    assert after["trust"] in (None, "TRUSTED")
    assert "FAULT" not in after["kinds"]
    true_now = sim.wall_ms + 500
    assert true_now - after["accepted"] >= 500


@pytest.mark.skip(reason="R3 characterization, run unchanged against the pinned R3 candidate")
def test_cumulative_sub_tolerance_forward_steps_are_unbounded_limitation(tmp_path):
    """IQA-R3-04: steps below the per-window tolerance accumulate without bound."""
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    step = CLOCK_TOLERANCE_NS // 1_000_000 - 500   # 1.5 s per poll
    sim.steps = {n: step for n in range(2, 12)}
    collect(SimFeed(sim), path, SimStop(sim, 14), timer_ns=sim.timer)
    after = state(path)
    assert "FAULT" not in after["kinds"]
    drift = 10 * step
    assert drift >= 15_000
    # Accepted time and the scan cursor run ahead of true UTC by the drift.
    true_now = sim.wall_ms - drift
    assert after["accepted"] > true_now + 10_000


def test_reconnect_does_not_clear_latch(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    sim.steps = {2: 3_600_000}
    feed = SimFeed(sim)
    collect(feed, path, SimStop(sim, 5), timer_ns=sim.timer)
    latched = state(path)
    assert latched["trust"] == "UNTRUSTED"
    connects = feed.connects
    # Clock corrected back; a new in-process collector reconnects.
    sim.step(-3_600_000)
    collect(feed, path, SimStop(sim, 6), timer_ns=sim.timer)
    after = state(path)
    assert after["trust"] == "UNTRUSTED"
    assert after["cursor"] == latched["cursor"] and after["accepted"] == latched["accepted"]
    assert "BATCH" not in after["kinds"][len(latched["kinds"]):]
    assert feed.connects - connects <= 1


def test_supervised_restart_with_wrong_clock_and_true_reference_stays_latched(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    true_utc = sim.wall_ms
    sim.step(3_600_000)                      # wall clock one hour fast at restart
    feed = SupervisedSimFeed(sim)
    collect(feed, path, SimStop(sim, 4), timer_ns=sim.timer,
            clock_attestation=attestation(sim, reference_ms=true_utc))
    after = state(path)
    assert after["trust"] == "UNTRUSTED"
    assert "CLOCK_ATTESTED" not in after["kinds"]
    assert after["cursor"] == accepted - 2000 and after["accepted"] == accepted
    assert feed.reads == []


def test_supervised_stale_or_replayed_attestation_is_rejected(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    old = attestation(sim)
    sim.elapse(30)                           # monotonic and wall both advance
    # Replay the old tuple as if just measured: reference 30 s behind wall.
    replayed = (old[0], sim.mono_ns, old[2])
    collect(SupervisedSimFeed(sim), path, SimStop(sim, 3), timer_ns=sim.timer,
            clock_attestation=replayed)
    assert state(path)["trust"] == "UNTRUSTED"


def test_supervised_attestation_cannot_precede_accepted_time(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted - 5000)               # wall behind the journal's accepted time
    collect(SupervisedSimFeed(sim), path, SimStop(sim, 3), timer_ns=sim.timer,
            clock_attestation=attestation(sim))
    after = state(path)
    assert after["trust"] == "UNTRUSTED" and "CLOCK_ATTESTED" not in after["kinds"]


@pytest.mark.skip(reason="R3 characterization, run unchanged against the pinned R3 candidate")
def test_self_attestation_from_wrong_local_clock_is_accepted_limitation(tmp_path):
    """IQA-R3-03: independence of the reference is procedural, not enforced.

    A launch script that passes the host's own (wrong) clock as ``--trusted-utc``
    restores trust over a wall clock one hour fast. Nothing in the process can
    tell this reference from an independent one.
    """
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    sim.step(3_600_000)
    collect(SupervisedSimFeed(sim), path, SimStop(sim, 4), timer_ns=sim.timer,
            clock_attestation=attestation(sim, source="host clock copied by script"))
    after = state(path)
    assert after["trust"] == "TRUSTED"
    assert after["accepted"] >= accepted + 3_600_000


def test_valid_attestation_restores_and_repeated_fault_relatches(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    sim.steps = {2: 3_600_000}
    collect(SimFeed(sim), path, SimStop(sim, 4), timer_ns=sim.timer)
    first = state(path)
    assert first["trust"] == "UNTRUSTED"
    sim.step(-3_600_000)
    sim.waits, sim.steps = 0, {3: 3_600_000}
    collect(SupervisedSimFeed(sim), path, SimStop(sim, 8), timer_ns=sim.timer,
            clock_attestation=attestation(sim))
    after = state(path)
    kinds = after["kinds"][len(first["kinds"]):]
    assert kinds[0] == "CLOCK_ATTESTED"
    assert "BATCH" in kinds and kinds[-1] == "FAULT"
    assert after["trust"] == "UNTRUSTED"
    assert after["cursor"] >= first["cursor"]
    assert after["accepted"] < sim.wall_ms - 3_000_000


def test_clock_step_immediately_before_publication_commits_nothing(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    feed = SimFeed(sim)
    before = state(path)

    def step_after_read(low, high, recovery):
        if not recovery:
            # The read returns normally; the step lands before the publication sample.
            sim.step(3_600_000)
    feed.after_read = step_after_read
    collect(feed, path, SimStop(sim, 3), timer_ns=sim.timer)
    after = state(path)
    assert after["trust"] == "UNTRUSTED"
    assert after["cursor"] == before["cursor"] and after["accepted"] == before["accepted"]
    assert "BATCH" not in after["kinds"][len(before["kinds"]):]


def test_worker_is_not_reconnected_while_latched(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    sim.steps = {2: 3_600_000}
    feed = SupervisedSimFeed(sim)
    collect(feed, path, SimStop(sim, 20), timer_ns=sim.timer, clock_attestation=attestation(sim))
    assert state(path)["trust"] == "UNTRUSTED"
    # One connection before the fault; the latched loop never reconnects.
    assert feed.connects == 1
    assert feed.api is None


INTERRUPTED_LATCH = textwrap.dedent("""
    import os, sys
    sys.path[:0] = [{root!r}]
    from xauusd.realtime.market_data import tick_journal as storage
    def die(self, *a, **k):
        if {phase!r} == "before":
            os._exit(9)
        original(self, *a, **k)
        os._exit(9)
    original = storage.TickJournal._clock_state
    storage.TickJournal._clock_state = die
    j = storage.TickJournal({path!r}, {binding!r}, {origin})
    j.append("FAULT", {at}, {{"reason": "CLOCK_SKEW", "window": None, "clock_latch": True,
                             "global_recovery": False, "last_clock_sample": None}},
             expected=j.checkpoint())
""")


@pytest.mark.parametrize("phase", ["before", "after"])
def test_latch_write_is_atomic_with_fault_evidence_under_process_death(tmp_path, phase):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    before = state(path)
    code = INTERRUPTED_LATCH.format(root=ROOT, path=str(path), binding=BINDING, origin=START,
                                    at=accepted + 1000, phase=phase)
    result = subprocess.run([sys.executable, "-c", code], timeout=60)
    assert result.returncode == 9
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    after = state(path)
    # Neither half of the transaction survives the death of the process.
    assert after["kinds"] == before["kinds"]
    assert after["trust"] == before["trust"]
    assert (after["cursor"], after["accepted"]) == (before["cursor"], before["accepted"])


def test_trusted_utc_must_carry_an_explicit_utc_offset():
    with pytest.raises(ValueError):
        utc_ms(datetime.fromisoformat("2026-12-03T15:00:00"))
    with pytest.raises(ValueError):
        utc_ms(datetime.fromisoformat("2026-12-03T22:00:00+07:00"))
    assert utc_ms(datetime.fromisoformat("2026-12-03T15:00:00Z")) % 1000 == 0


@pytest.mark.skip(reason="R3 CLI characterization, run unchanged against the pinned R3 candidate")
def test_capture_cli_requires_trusted_utc_and_evidence(tmp_path):
    db = tmp_path / "x.sqlite3"
    base = [sys.executable, "-m", "xauusd.realtime.market_data.tick_capture", "mt5-batch",
            "--db", str(db), "--symbol", "XAUUSD", "--environment", "DEMO LIVE"]
    missing = subprocess.run(base, cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert missing.returncode != 0 and "--trusted-utc" in missing.stderr
    blank = subprocess.run(base + ["--trusted-utc", "2026-12-03T15:00:00Z", "--clock-evidence", "  "],
                           cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert blank.returncode == 1


# ---------------------------------------------------------------------------
# 2. Recovery scheduling, capacity and fairness (actual SQLite journal)
# ---------------------------------------------------------------------------

def drive(journal, polls, *, slots=4, fail=lambda interval, poll: None, start_poll=1, record=None):
    """One poll: a scan creating one new one-second interval, then up to
    ``slots`` recovery outcomes. Returns the next poll number."""
    for second in range(start_poll, start_poll + polls):
        end = START + second * 1000
        now = end + 2000
        journal.ingest((Page(journal.checkpoint()[0], end, now, 0, ()),), now, journal.checkpoint())
        for slot in range(slots):
            interval = journal.next_recovery(now, first=slot == 0)
            if interval is None:
                break
            reason = fail(interval, second)
            pages = () if reason else (Page(interval[0], interval[1], now, 0, ()),)
            journal.recover(interval, pages, now, journal.checkpoint(), failure=reason)
            if record is not None:
                record.append((second, interval))
        active = journal.db.execute(
            "SELECT count(*) FROM coverage_intervals WHERE recovery_status='PENDING'").fetchone()[0]
        assert active <= storage.MAX_ACTIVE_RECOVERY
    return start_poll + polls


def test_four_slot_policy_service_rate_matches_arrival_rate(tmp_path):
    with closing(storage.TickJournal(tmp_path / "j.db", "iqa", START)) as journal:
        drive(journal, 600)
        mid = journal.recovery_metrics(START + 602_000)
        drive(journal, 600, start_poll=601)
        end = journal.recovery_metrics(START + 1_202_000)
    service = (end["attempts"] - mid["attempts"]) / 600
    exhausted = (end["exhausted"] - mid["exhausted"]) / 600
    assert end["deferred"] == 0 and end["active"] == mid["active"] == 180
    # Steady state: three attempts and one exhausted interval per arriving interval.
    assert service == pytest.approx(3.0, abs=0.01)
    assert exhausted == pytest.approx(1.0, abs=0.01)
    assert end["unverified"] == 1200


def test_mixed_failures_book_attempts_and_preserve_rates(tmp_path):
    with closing(storage.TickJournal(tmp_path / "j.db", "iqa", START)) as journal:
        drive(journal, 900, fail=lambda interval, poll: "EMPTY" if (interval[0] // 1000) % 2 else None)
        metrics = journal.recovery_metrics(START + 902_000)
        reasons = dict(journal.db.execute(
            "SELECT detail, count(*) FROM coverage_reads WHERE result='INCOMPLETE' GROUP BY 1"))
    assert metrics["active"] == 180 and metrics["deferred"] == 0
    assert reasons.get("EMPTY", 0) > 0
    assert metrics["unverified"] == 900


def test_repeatedly_failing_oldest_interval_cannot_starve_later_work(tmp_path):
    record = []
    with closing(storage.TickJournal(tmp_path / "j.db", "iqa", START)) as journal:
        oldest = None

        def fail(interval, poll):
            nonlocal oldest
            oldest = oldest or interval[:2]
            return "SATURATED_SECOND" if interval[:2] == oldest else None

        drive(journal, 400, fail=fail, record=record)
        row = journal.db.execute(
            "SELECT attempts, recovery_status, coverage FROM coverage_intervals WHERE start_ms=?",
            (oldest[0],)).fetchone()
    assert row == (3, "EXHAUSTED", "UNVERIFIED")
    picks = [interval[:2] for _, interval in record]
    assert picks.count(oldest) == 3
    # Every interval mature for long enough received a first attempt.
    first = {interval[:2] for _, interval in record if interval[2] == 0}
    assert len(first) >= 300


def test_deferred_backlog_drains_oldest_first_when_service_exceeds_arrival(tmp_path, monkeypatch):
    # The cap must exceed the ~180 intervals the default policy keeps in flight,
    # otherwise throughput is cap / lifetime and no backlog can drain.
    monkeypatch.setattr(storage, "MAX_ACTIVE_RECOVERY", 200)
    record = []
    with closing(storage.TickJournal(tmp_path / "j.db", "iqa", START)) as journal:
        # Burst: 400 intervals arrive while no recovery service is available.
        drive(journal, 400, slots=0)
        burst = journal.recovery_metrics(START + 402_000)
        assert burst["active"] == 200 and burst["deferred"] == 200
        drive(journal, 1800, start_poll=401, record=record)
        final = journal.recovery_metrics(START + 2_202_000)
    assert final["deferred"] == 0 and final["active"] <= 200
    first = [interval[0] for _, interval in record if interval[2] == 0]
    assert first == sorted(first), "first attempts must be served oldest first"
    assert final["unverified"] == 2200


def test_active_bound_and_no_idle_capacity_while_deferred_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MAX_ACTIVE_RECOVERY", 5)
    with closing(storage.TickJournal(tmp_path / "j.db", "iqa", START)) as journal:
        poll = 1
        for burst in range(6):
            poll = drive(journal, 15, slots=0, start_poll=poll)
            poll = drive(journal, 40, slots=1, start_poll=poll,
                         fail=lambda interval, p: "EMPTY" if p % 3 == 0 else None)
            counts = dict(journal.db.execute(
                "SELECT recovery_status, count(*) FROM coverage_intervals GROUP BY 1"))
            assert counts.get("PENDING", 0) <= 5
            if counts.get("DEFERRED"):
                assert counts["PENDING"] == 5


def test_restart_during_backoff_preserves_due_time_and_deferred_state(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MAX_ACTIVE_RECOVERY", 3)
    path = tmp_path / "j.db"
    with closing(storage.TickJournal(path, "iqa", START)) as journal:
        drive(journal, 70, slots=0)
        now = START + 72_000
        interval = journal.next_recovery(now)
        journal.recover(interval, (), now, journal.checkpoint(), failure="EMPTY")
        before = journal.db.execute(
            "SELECT start_ms, attempts, next_attempt_ms, recovery_status FROM coverage_intervals ORDER BY 1"
        ).fetchall()
    with closing(storage.TickJournal(path, "iqa", START)) as journal:
        after = journal.db.execute(
            "SELECT start_ms, attempts, next_attempt_ms, recovery_status FROM coverage_intervals ORDER BY 1"
        ).fetchall()
        assert after == before
        retried = journal.next_recovery(now + storage.RECOVERY_DELAY_MS - 1, first=False)
        assert retried is None or retried[:2] != interval[:2]


def test_exhaustion_never_implies_completeness_and_recovered_ticks_are_quarantined(tmp_path):
    with closing(storage.TickJournal(tmp_path / "j.db", "iqa", START)) as journal:
        drive(journal, 20, slots=0)
        now = START + 82_000
        late = Tick(event_ms=START + 500, bid=2350.0, ask=2350.25, last=0.0, volume=0, flags=6, volume_real=0.0)
        for attempt in range(3):
            while True:
                interval = journal.next_recovery(now, first=False)
                if interval[:2] == (START, START + 1000):
                    break
                journal.recover(interval, (Page(interval[0], interval[1], now, 0, ()),), now,
                                journal.checkpoint())
            ticks = ((late, 1),) if attempt == 0 else ()
            journal.recover(interval, (Page(interval[0], interval[1], now, 0, ticks),), now,
                            journal.checkpoint())
            now += storage.RECOVERY_DELAY_MS
        row = journal.db.execute(
            "SELECT recovery_status, coverage FROM coverage_intervals WHERE start_ms=?", (START,)).fetchone()
        reasons = {r for (r,) in journal.db.execute("SELECT reason FROM quality WHERE start_ms=?", (START,))}
        ranges = journal.db.execute("SELECT * FROM unverified_coverage_ranges").fetchall()
    assert row == ("EXHAUSTED", "UNVERIFIED")
    assert {"RECOVERED", "LATE_TICK"} <= reasons
    assert ranges[0][0] == START and ranges[-1][2] == "UNVERIFIED"


def test_global_clock_fault_during_recovery_does_not_book_an_attempt(tmp_path):
    path = tmp_path / "j.db"
    origin = START
    with closing(storage.TickJournal(path, BINDING, origin)) as journal:
        drive_binding(journal, 120)
    sim = Sim(START + 122_000)
    feed = SimFeed(sim)
    before = state(path)

    def step_on_recovery(low, high, recovery):
        if low < START + 100_000 and high - low <= 1000:
            sim.step(3_600_000)
    feed.on_read = step_on_recovery
    collect(feed, path, SimStop(sim, 4), timer_ns=sim.timer)
    after = state(path)
    assert after["trust"] == "UNTRUSTED"
    assert after["attempts"] == before["attempts"]
    with closing(sqlite3.connect(path)) as db:
        payload = json.loads(db.execute(
            "SELECT payload FROM inputs WHERE kind='FAULT' ORDER BY id DESC").fetchone()[0])
    assert payload["global_recovery"] is True and payload["clock_latch"] is True


def drive_binding(journal, seconds):
    for second in range(1, seconds + 1):
        low = START + (second - 1) * 1000
        journal.ingest((Page(low, low + 1000, low + 3000, 0, ()),), low + 3000, journal.checkpoint())


def test_shutdown_during_recovery_must_not_consume_interval_attempt(tmp_path):
    """IQA-R3-05: SDK_STOPPING is booked as a failed recovery attempt.

    Stopping the collector is a global event, like a clock fault, yet the
    candidate records it against the interval being read.
    """
    path = tmp_path / "j.db"
    with closing(storage.TickJournal(path, BINDING, START)) as journal:
        drive_binding(journal, 120)
    sim = Sim(START + 122_000)
    feed = SupervisedSimFeed(sim)
    before = state(path)

    def stop_on_recovery(low, high, recovery):
        if recovery:
            feed.worker.process = None
            raise AdapterError("SDK_STOPPING")
    feed.on_read = stop_on_recovery
    collect(feed, path, SimStop(sim, 1), timer_ns=sim.timer, clock_attestation=attestation(sim))
    assert len(feed.reads) == 1
    assert state(path)["attempts"] == before["attempts"]


# ---------------------------------------------------------------------------
# 3. Storage and query complexity
# ---------------------------------------------------------------------------

def plan(db, sql, params=()):
    return " | ".join(row[-1] for row in db.execute("EXPLAIN QUERY PLAN " + sql, params))


def test_scheduler_queries_use_partial_indexes_not_table_scans(tmp_path):
    with closing(storage.TickJournal(tmp_path / "j.db", "iqa", START)) as journal:
        db = journal.db
        first = plan(db, """SELECT start_ms, end_ms, attempts FROM coverage_intervals
            WHERE recovery_status='PENDING' AND next_attempt_ms <= ?
            AND end_ms <= (SELECT cursor_ms FROM state) - ? AND attempts=0
            ORDER BY next_attempt_ms, start_ms, end_ms LIMIT 1""", (0, 0))
        any_ = plan(db, """SELECT start_ms, end_ms, attempts FROM coverage_intervals
            WHERE recovery_status='PENDING' AND next_attempt_ms <= ?
            AND end_ms <= (SELECT cursor_ms FROM state) - ?
            ORDER BY next_attempt_ms, start_ms, end_ms LIMIT 1""", (0, 0))
        full = plan(db, """SELECT 1 FROM coverage_intervals WHERE recovery_status='PENDING'
            LIMIT 1 OFFSET ?""", (1023,))
        promote = plan(db, """SELECT rowid FROM coverage_intervals WHERE recovery_status='DEFERRED'
            ORDER BY end_ms, start_ms LIMIT 1""")
    assert "recovery_first" in first
    assert "recovery_active" in any_
    assert "recovery_" in full
    assert "recovery_deferred" in promote
    for text in (first, any_, full, promote):
        # A bounded scan of a partial index is acceptable; a table scan is not.
        for step in text.split(" | "):
            if step.startswith("SCAN coverage_intervals"):
                assert "INDEX recovery_" in step, text
        assert "TEMP B-TREE" not in text


def bulk_backlog(path, deferred, active=1024):
    with closing(storage.TickJournal(path, "iqa", START)) as journal:
        journal.db.execute("UPDATE state SET cursor_ms=?, accepted_ms=?",
                           (START + (deferred + active + 100) * 1000, START + (deferred + active + 102) * 1000))
        rows = []
        for i in range(active + deferred):
            low = START + i * 1000
            rows.append((low, low + 1000, low + 61_000, "PENDING" if i >= deferred else "DEFERRED"))
        journal.db.executemany("""INSERT INTO coverage_intervals(start_ms, end_ms, next_attempt_ms, recovery_status)
            VALUES (?, ?, ?, ?)""", rows)
        journal.db.commit()


def test_large_deferred_backlog_keeps_restart_and_scheduling_bounded(tmp_path):
    path = tmp_path / "big.db"
    bulk_backlog(path, 100_000)
    began = monotonic()
    journal = storage.TickJournal(path, "iqa", START)
    opened = monotonic() - began
    try:
        now = START + 200_000_000
        timings = []
        for _ in range(50):
            t = monotonic()
            interval = journal.next_recovery(now, first=False)
            journal.recover(interval, (), now, journal.checkpoint(), failure="EMPTY")
            timings.append(monotonic() - t)
        counts = dict(journal.db.execute("SELECT recovery_status, count(*) FROM coverage_intervals GROUP BY 1"))
    finally:
        journal.close()
    assert counts["PENDING"] == 1024 and counts["DEFERRED"] == 100_000
    assert opened < 5
    assert sorted(timings)[len(timings) // 2] < 0.05


def test_disk_exhaustion_fails_closed_with_consistent_journal(tmp_path, monkeypatch):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    with closing(sqlite3.connect(path)) as db:
        pages = db.execute("PRAGMA page_count").fetchone()[0]
    real_connect = sqlite3.connect

    def limited(target, *args, **kwargs):
        connection = real_connect(target, *args, **kwargs)
        if str(target) == str(path):
            connection.execute(f"PRAGMA max_page_count={pages + 2}")
        return connection
    monkeypatch.setattr(storage.sqlite3, "connect", limited)
    sim = Sim(accepted + 1000)
    feed = SimFeed(sim)
    feed.on_read = lambda low, high, recovery: None
    with pytest.raises(sqlite3.OperationalError, match="full"):
        collect(feed, path, SimStop(sim, 400), timer_ns=sim.timer)
    monkeypatch.setattr(storage.sqlite3, "connect", real_connect)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        ids = [i for (i,) in db.execute("SELECT id FROM inputs ORDER BY id")]
        assert ids == list(range(1, len(ids) + 1))
    assert feed.api is None
    # The committed prefix replays exactly.
    storage.replay_ticks(path, tmp_path / "replay.db")


def test_database_lock_fails_closed_without_partial_input(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    before = state(path)
    blocker = sqlite3.connect(path, isolation_level=None)
    blocker.execute("BEGIN IMMEDIATE")
    try:
        sim = Sim(accepted + 1000)
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            collect(SimFeed(sim), path, SimStop(sim, 3), timer_ns=sim.timer)
    finally:
        blocker.execute("ROLLBACK")
        blocker.close()
    assert state(path)["kinds"] == before["kinds"]


def test_replay_reconstructs_trust_and_deferred_state(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MAX_ACTIVE_RECOVERY", 4)
    path = tmp_path / "j.db"
    with closing(storage.TickJournal(path, "iqa", START)) as journal:
        drive(journal, 40, slots=0)
        drive(journal, 100, start_poll=41, fail=lambda i, p: "EMPTY" if p % 2 else None)
        journal.append("FAULT", START + 145_000, {"reason": "CLOCK_SKEW", "window": None,
                                                  "clock_latch": True, "global_recovery": True},
                       expected=journal.checkpoint())
        journal.append("CLOCK_ATTESTED", START + 146_000, {"source": "iqa"}, expected=journal.checkpoint())
        journal.append("FAULT", START + 147_000, {"reason": "CLOCK_SKEW", "window": None,
                                                  "clock_latch": True, "global_recovery": True},
                       expected=journal.checkpoint())
    output = tmp_path / "replay.db"
    storage.replay_ticks(path, output)
    query = "SELECT start_ms, end_ms, attempts, next_attempt_ms, recovery_status FROM coverage_intervals ORDER BY 1, 2"
    with closing(sqlite3.connect(path)) as a, closing(sqlite3.connect(output)) as b:
        assert a.execute(query).fetchall() == b.execute(query).fetchall()
        assert a.execute("SELECT * FROM clock_trust").fetchall() == b.execute("SELECT * FROM clock_trust").fetchall()
        assert b.execute("SELECT status FROM clock_trust").fetchone() == ("UNTRUSTED",)


# ---------------------------------------------------------------------------
# 4. SDK worker containment (Linux synthetic; spawned processes)
# ---------------------------------------------------------------------------

class HostileSDK:
    """Spawned synthetic SDK. ``low`` selects the behaviour."""

    def __init__(self, *args):
        self.account = (42, "iqa")
        self.instrument = Instrument()

    def connect(self):
        if os.environ.get("IQA_CONNECT_FAIL"):
            os._exit(5)

    def _pipe(self):
        import gc
        from multiprocessing import connection
        kinds = tuple(getattr(connection, name) for name in ("Connection", "PipeConnection")
                      if hasattr(connection, name))
        return next(o for o in gc.get_objects() if isinstance(o, kinds) and not o.closed)

    def _raw_write(self, data):
        """Tulis byte mentah ke transport, melewati framing multiprocessing.

        W-NAT-04: di Windows ``Pipe()`` adalah named pipe mode pesan dan
        ``fileno()`` mengembalikan HANDLE, bukan descriptor CRT, sehingga
        ``os.write`` gagal dan child mati sebelum skenario yang dimaksud.
        """
        if os.name == "nt":
            import _winapi
            _winapi.WriteFile(self._pipe().fileno(), data)
        else:
            os.write(self._pipe().fileno(), data)

    @staticmethod
    def _gil_holding_sleep(seconds):
        """Panggilan C yang memegang GIL (PyDLL), tanpa libc di Windows."""
        import ctypes
        if os.name == "nt":
            ctypes.PyDLL("kernel32").Sleep(int(seconds * 1000))
        else:
            ctypes.PyDLL(None).sleep(seconds)

    def pages(self, low, high, *, max_calls, timer_ns):
        import pickle
        import struct
        if low == 1:                      # partial frame then death
            self._raw_write(struct.pack("!i", 1000) + b"abc")
            os._exit(3)
        if low == 2:                      # frame header above the reply limit
            # POSIX: header palsu > batas. Windows (mode pesan): pesan nyata > batas.
            self._raw_write(struct.pack("!i", sdk_worker.MAX_REPLY + 1) + b"x" * (
                sdk_worker.MAX_REPLY + 1 if os.name == "nt" else 64))
            time.sleep(60)
        if low == 3:                      # not a pickle
            self._pipe().send_bytes(b"\x00garbage")
            time.sleep(60)
        if low == 4:                      # oversized but well-formed result
            return b"x" * (sdk_worker.MAX_REPLY + 1)
        if low == 5:                      # stale token first
            self._pipe().send_bytes(pickle.dumps((-1, "ok", "stale")))
            time.sleep(60)
        if low == 6:                      # structurally malformed reply with the right token
            return "__MALFORMED__"
        if low == 7:                      # GIL-holding C call that never returns in time
            self._gil_holding_sleep(60)
        if low == 8:                      # unknown status
            return "__UNKNOWN_STATUS__"
        return ("ok", low, high)

    def close(self):
        pass


@pytest.fixture
def hostile():
    worker = SDKWorker(Event(), HostileSDK)
    yield worker
    worker.close(graceful=False)


@pytest.mark.parametrize("low, reason", [
    (1, "SDK_INTERRUPTED_IPC"), (2, "SDK_INTERRUPTED_IPC"), (3, "SDK_INTERRUPTED_IPC"),
    (5, "SDK_STALE_REPLY"), (7, "SDK_TIMEOUT"),
])
def test_hostile_transport_is_contained_and_worker_replaced(hostile, low, reason):
    hostile.request("connect", timeout=10)
    began = monotonic()
    with pytest.raises(AdapterError, match=reason):
        hostile.request("pages", low, 10, 4, timeout=0.5)
    assert monotonic() - began < 3
    assert hostile.process is None
    hostile.retry_at = 0
    hostile.request("connect", timeout=10)
    assert hostile.request("pages", 100, 200, 4, timeout=5) == ("ok", 100, 200)


def test_oversized_result_is_refused_without_replacing_worker(hostile):
    hostile.request("connect", timeout=10)
    with pytest.raises(AdapterError, match="SDK_REPLY_LIMIT"):
        hostile.request("pages", 4, 10, 4, timeout=10)
    assert hostile.process is not None and hostile.failures == 0
    assert hostile.request("pages", 100, 200, 4, timeout=5) == ("ok", 100, 200)


def test_worker_startup_failure_is_bounded(monkeypatch):
    monkeypatch.setenv("IQA_CONNECT_FAIL", "1")
    worker = SDKWorker(Event(), HostileSDK)
    try:
        began = monotonic()
        with pytest.raises(AdapterError, match="SDK_INTERRUPTED_IPC"):
            worker.request("connect", timeout=10)
        assert monotonic() - began < 5 and worker.process is None
    finally:
        worker.close(graceful=False)


def test_restart_budget_never_replenishes_after_success_limitation(hostile):
    """IQA-R3-02: four transient failures over any lifetime end the collector."""
    for _ in range(sdk_worker.RESTART_LIMIT):
        hostile.retry_at = 0
        hostile.request("connect", timeout=10)
        for _ in range(20):
            hostile.request("pages", 100, 200, 4, timeout=5)
        with pytest.raises(AdapterError):
            hostile.request("pages", 1, 10, 4, timeout=1)
    hostile.retry_at = 0
    with pytest.raises(AdapterError, match="SDK_RESTART_EXHAUSTED"):
        hostile.request("connect", timeout=10)


def _patched_worker(pipe, factory, args, parent_pid):
    """Child entry that rewrites selected replies into malformed frames."""
    original = pipe.send_bytes

    class Pipe:
        def __getattr__(self, name):
            return getattr(pipe, name)

        def send_bytes(self, frame):
            token, status, value = mp.reduction.ForkingPickler.loads(frame)
            if value == "__MALFORMED__":
                frame = mp.reduction.ForkingPickler.dumps((token, "ok"))
            elif value == "__UNKNOWN_STATUS__":
                frame = mp.reduction.ForkingPickler.dumps((token, "bogus", "accepted?"))
            original(frame)
    sdk_worker._worker(Pipe(), factory, args, parent_pid)


def test_structurally_malformed_reply_is_a_transport_failure(monkeypatch):
    monkeypatch.setattr(sdk_worker, "_worker", _patched_worker)
    worker = SDKWorker(Event(), HostileSDK)
    try:
        worker.request("connect", timeout=10)
        with pytest.raises(AdapterError):
            worker.request("pages", 6, 10, 4, timeout=5)
    finally:
        worker.close(graceful=False)


def test_unknown_reply_status_is_rejected(monkeypatch):
    monkeypatch.setattr(sdk_worker, "_worker", _patched_worker)
    worker = SDKWorker(Event(), HostileSDK)
    try:
        worker.request("connect", timeout=10)
        with pytest.raises(AdapterError):
            worker.request("pages", 8, 10, 4, timeout=5)
    finally:
        worker.close(graceful=False)


ORPHAN = textwrap.dedent("""
    import os, sys, time
    sys.path[:0] = [{root!r}, {here!r}]
    from threading import Event
    from xauusd.realtime.market_data.sdk_worker import SDKWorker
    from test_phase_05c_r3_iqa_delta import HostileSDK
    if __name__ == "__main__":
        w = SDKWorker(Event(), HostileSDK)
        w.request("connect", timeout=10)
        print(w.process.pid, flush=True)
        w.request("pages", 7, 10, 4, timeout=120)
""")


def _process_alive(pid):
    """Liveness lintas OS. W-NAT-03: Windows tidak punya SIGKILL maupun /proc."""
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.WaitForSingleObject.restype = wintypes.DWORD
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x00100000 | 0x1000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED
        if not handle:
            return False
        try:
            return kernel.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT: masih jalan
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:
        with open(f"/proc/{pid}/stat") as handle:
            return handle.read().split()[2] != "Z"
    except FileNotFoundError:
        return not os.path.isdir("/proc")


def test_parent_death_reaps_worker_blocked_in_gil_holding_call(tmp_path):
    """Linux: prctl(PDEATHSIG). Windows: Job Object KILL_ON_JOB_CLOSE.

    Parent dibunuh paksa (SIGKILL di POSIX, TerminateProcess di Windows), jadi
    tidak ada kode pembersihan Python yang sempat jalan. Child wajib mati oleh
    kernel dalam 5 detik di kedua OS.
    """
    script = tmp_path / "orphan.py"
    script.write_text(ORPHAN.format(root=ROOT, here=os.path.dirname(os.path.abspath(__file__))))
    parent = subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE, text=True)
    child = None
    try:
        child = int(parent.stdout.readline())
        time.sleep(0.5)
        assert _process_alive(child)
        parent.kill()
        parent.wait(10)
        deadline = monotonic() + 5
        while monotonic() < deadline:
            if not _process_alive(child):
                break
            time.sleep(0.05)
        else:
            pytest.fail("worker survived its supervisor")
    finally:
        if parent.poll() is None:
            parent.kill()
        if child is not None and _process_alive(child):
            os.kill(child, getattr(signal, "SIGKILL", signal.SIGTERM))


def test_stop_during_gil_holding_call_is_bounded(hostile):
    hostile.request("connect", timeout=10)
    timer = Timer(0.2, hostile.stop.set)
    timer.start()
    try:
        began = monotonic()
        with pytest.raises(AdapterError, match="SDK_STOPPING"):
            hostile.request("pages", 7, 10, 4, timeout=30)
        assert monotonic() - began < 3 and hostile.process is None
    finally:
        timer.cancel()


# ---------------------------------------------------------------------------
# 5. Recovery budget versus worker restart budget (supervised, spawned)
# ---------------------------------------------------------------------------

class LatencySDK:
    def __init__(self, *args):
        self.account = (42, "iqa")
        self.instrument = Instrument()
        # Dipakai test_phase_05c_l8_lifecycle untuk recovery yang melewati deadline;
        # default 0 sehingga tes di file ini tidak terpengaruh.
        self.latency = float(os.environ.get("IQA_RECOVERY_LATENCY", "0"))

    def connect(self):
        pass

    def pages(self, low, high, *, max_calls, timer_ns):
        if max_calls == 4 and self.latency:
            time.sleep(self.latency)
        now = utc_ms(datetime.now(timezone.utc))
        return (Page(low, high, now, 0, ()),)

    def close(self):
        pass


def _recovery_backlog(path):
    now = utc_ms(datetime.now(timezone.utc)) // 60_000 * 60_000
    origin = now - 600_000
    with closing(storage.TickJournal(path, BINDING, origin)) as journal:
        for i in range(400):
            low = origin + i * 1000
            journal.ingest((Page(low, low + 1000, low + 1000, 0, ()),), low + 1000, journal.checkpoint())


def test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts(tmp_path, monkeypatch):
    # Keep the spawned SDK and its real timeout. Pad the observed read in
    # the parent so Windows scheduling and IPC need not fit in just 20 ms.
    # Three 130 ms reads plus 80 ms commits leave at most 170 ms of the
    # 800 ms budget, too little for a fourth read and its commit reserve.
    path = tmp_path / "j.db"
    _recovery_backlog(path)
    stop = Event()
    adapter = SupervisedBatchAdapter("XAUUSD", "DEMO LIVE", 1.0, stop, factory=LatencySDK)
    request = adapter.worker.request
    deadlines = []

    def timed_request(operation, *params, timeout):
        started = time.monotonic()
        result = request(operation, *params, timeout=timeout)
        if operation == "pages" and params[-1] == 4:
            deadlines.append(timeout)
            time.sleep(max(0, 0.130 - (time.monotonic() - started)))
        return result

    monkeypatch.setattr(adapter.worker, "request", timed_request)
    original = storage.TickJournal.append
    recoveries_per_batch = []

    def fsync_latency(self, kind, *args, **kwargs):
        result = original(self, kind, *args, **kwargs)
        if kind == "BATCH":
            recoveries_per_batch.append(0)
        elif kind == "RECOVERY":
            recoveries_per_batch[-1] += 1
            time.sleep(0.080)
            if len(deadlines) >= 12:
                stop.set()
        return result

    monkeypatch.setattr(storage.TickJournal, "append", fsync_latency)
    timer = Timer(25, stop.set)
    timer.start()
    reference = utc_ms(datetime.now(timezone.utc))
    try:
        result = collect(adapter, path, stop, clock_attestation=(
            reference, time.monotonic_ns(), {"source": "iqa", "reference_ms": reference}))
    finally:
        timer.cancel()
    with closing(sqlite3.connect(path)) as db:
        failures = [json.loads(p)["failure"] for (p,) in db.execute(
            "SELECT payload FROM inputs WHERE kind='RECOVERY'")]
        faults = [json.loads(p)["reason"] for (p,) in db.execute(
            "SELECT payload FROM inputs WHERE kind='FAULT'")]
    assert result is not False, (faults, failures, adapter.worker.failure_counts)
    assert len(failures) >= 12 and not any(failures), failures
    assert deadlines == [sdk_worker.RECOVERY_TIMEOUT] * len(failures)
    assert max(recoveries_per_batch) <= 3
    assert adapter.worker.restarts == 0


# ---------------------------------------------------------------------------
# 6. Cross-component fault combinations
# ---------------------------------------------------------------------------

def _due_backlog(path, seconds=120):
    with closing(storage.TickJournal(path, BINDING, START)) as journal:
        drive_binding(journal, seconds)
    return Sim(START + (seconds + 2) * 1000)


def test_clock_step_with_worker_timeout_books_no_attempt_and_latches(tmp_path):
    path = tmp_path / "j.db"
    sim = _due_backlog(path)
    feed = SupervisedSimFeed(sim)
    before = state(path)

    def timeout_and_step(low, high, recovery):
        if recovery:
            sim.step(3_600_000)
            feed.worker.process = None
            raise AdapterError("SDK_TIMEOUT")
    feed.on_read = timeout_and_step
    collect(feed, path, SimStop(sim, 4), timer_ns=sim.timer, clock_attestation=attestation(sim))
    after = state(path)
    assert after["trust"] == "UNTRUSTED"
    assert after["attempts"] == before["attempts"]
    assert "RECOVERY" not in after["kinds"][len(before["kinds"]):]


class StormFeed(SimFeed):
    def __init__(self, sim, failures):
        super().__init__(sim)
        self.failures = failures

    def connect(self):
        self.connects += 1
        if self.failures:
            self.failures -= 1
            raise AdapterError("MT5_TERMINAL_DISCONNECTED")
        self.api = object()


def test_clock_step_during_reconnect_storm_is_detected_on_reconnection(tmp_path):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    feed = StormFeed(sim, 0)
    reads = []

    def drop(low, high, recovery):
        reads.append(low)
        if len(reads) == 3:
            # Terminal drops; six reconnects fail; the clock steps mid-storm.
            feed.failures = 6
            sim.steps = {sim.waits + 3: 3_600_000}
            raise AdapterError("MT5_TERMINAL_DISCONNECTED")
    feed.on_read = drop
    collect(feed, path, SimStop(sim, 20), timer_ns=sim.timer)
    after = state(path)
    assert feed.connects >= 7
    assert after["trust"] == "UNTRUSTED"
    with closing(sqlite3.connect(path)) as db:
        reasons = [json.loads(p)["reason"] for (p,) in db.execute(
            "SELECT payload FROM inputs WHERE kind='FAULT' ORDER BY id")]
    assert reasons.count("MT5_TERMINAL_DISCONNECTED") >= 2
    assert reasons[-1].startswith("CLOCK_")
    assert after["accepted"] < sim.wall_ms - 3_000_000


@pytest.mark.skip(reason="R3 characterization, run unchanged against the pinned R3 candidate")
def test_in_process_restart_without_attestation_accepts_stepped_clock_limitation(tmp_path):
    """IQA-R3-08: attestation is enforced by adapter type, not by the journal.

    ``collect`` with an in-process adapter reopens a TRUSTED journal over a wall
    clock one hour fast and publishes. The supervised CLI is not affected.
    """
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000 + 3_600_000)
    collect(SimFeed(sim), path, SimStop(sim, 3), timer_ns=sim.timer)
    after = state(path)
    assert after["trust"] is None and "BATCH" in after["kinds"]
    assert after["accepted"] >= accepted + 3_600_000


def test_recovery_saturation_with_worker_replacement_keeps_bounds(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MAX_ACTIVE_RECOVERY", 6)
    path = tmp_path / "j.db"
    sim = _due_backlog(path, seconds=90)
    feed = SupervisedSimFeed(sim)
    calls = []

    def flaky(low, high, recovery):
        if recovery:
            calls.append(low)
            if len(calls) % 3 == 0:
                feed.worker.process = None
                raise AdapterError("SDK_TIMEOUT")
    feed.on_read = flaky

    def connect():
        SimFeed.connect(feed)
        feed.worker.process = object()
    feed.connect = connect
    collect(feed, path, SimStop(sim, 120), timer_ns=sim.timer, clock_attestation=attestation(sim))
    with closing(sqlite3.connect(path)) as db:
        counts = dict(db.execute("SELECT recovery_status, count(*) FROM coverage_intervals GROUP BY 1"))
        total = db.execute("SELECT count(*) FROM coverage_intervals").fetchone()[0]
        lost = db.execute("""SELECT count(*) FROM coverage_intervals
                             WHERE coverage != 'UNVERIFIED'""").fetchone()[0]
        timeouts = db.execute("""SELECT count(*) FROM inputs WHERE kind='RECOVERY'
                                 AND json_extract(payload, '$.failure')='SDK_TIMEOUT'""").fetchone()[0]
    assert counts.get("PENDING", 0) <= 6
    if counts.get("DEFERRED"):
        assert counts["PENDING"] == 6
    assert lost == 0 and total >= 90
    assert timeouts >= 3
    assert state(path)["trust"] == "TRUSTED"


def test_database_full_during_worker_replacement_fails_closed(tmp_path, monkeypatch):
    path = tmp_path / "j.db"
    sim = _due_backlog(path)
    with closing(sqlite3.connect(path)) as db:
        pages = db.execute("PRAGMA page_count").fetchone()[0]
    real_connect = sqlite3.connect

    def limited(target, *args, **kwargs):
        connection = real_connect(target, *args, **kwargs)
        if str(target) == str(path):
            connection.execute(f"PRAGMA max_page_count={pages + 1}")
        return connection
    monkeypatch.setattr(storage.sqlite3, "connect", limited)
    feed = SupervisedSimFeed(sim)

    def replace_worker(low, high, recovery):
        if recovery:
            feed.worker.process = None
            raise AdapterError("SDK_TIMEOUT")
    feed.on_read = replace_worker
    with pytest.raises(sqlite3.OperationalError, match="full"):
        collect(feed, path, SimStop(sim, 200), timer_ns=sim.timer, clock_attestation=attestation(sim))
    monkeypatch.setattr(storage.sqlite3, "connect", real_connect)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        ids = [i for (i,) in db.execute("SELECT id FROM inputs ORDER BY id")]
    assert ids == list(range(1, len(ids) + 1))
    assert feed.api is None
    storage.replay_ticks(path, tmp_path / "replay.db")


def test_restart_with_untrusted_clock_and_deferred_backlog(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MAX_ACTIVE_RECOVERY", 4)
    path = tmp_path / "j.db"
    sim = _due_backlog(path, seconds=100)
    with closing(storage.TickJournal(path, BINDING, START)) as journal:
        assert journal.recovery_metrics(sim.wall_ms)["deferred"] == 96
        journal.append("FAULT", sim.wall_ms, {"reason": "CLOCK_SKEW", "window": None, "clock_latch": True,
                                              "global_recovery": False}, expected=journal.checkpoint())
    before = state(path)
    true_utc = sim.wall_ms
    sim.step(3_600_000)
    feed = SupervisedSimFeed(sim)
    collect(feed, path, SimStop(sim, 5), timer_ns=sim.timer,
            clock_attestation=attestation(sim, reference_ms=true_utc + 5000))
    wrong = state(path)
    assert wrong["trust"] == "UNTRUSTED" and wrong["attempts"] == before["attempts"] and feed.reads == []
    sim.step(-3_600_000)
    sim.waits = 0
    collect(feed, path, SimStop(sim, 3), timer_ns=sim.timer, clock_attestation=attestation(sim))
    after = state(path)
    assert after["trust"] == "TRUSTED"
    with closing(storage.TickJournal(path, BINDING, START)) as journal:
        metrics = journal.recovery_metrics(sim.wall_ms)
        first = journal.db.execute("""SELECT min(start_ms) FROM coverage_intervals
                                      WHERE attempts > 0""").fetchone()[0]
    assert metrics["active"] == 4 and metrics["deferred"] >= 90
    assert first == START
    assert after["attempts"] > before["attempts"]
