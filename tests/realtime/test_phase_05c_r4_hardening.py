"""Operational regression tests using synthetic clocks, SDK and disk gauges."""

from contextlib import closing
from pathlib import Path
from subprocess import run
import sys
from threading import Event

import pytest

from test_phase_05c_r3_iqa_delta import (
    BINDING, START, HostileSDK, Sim, SimFeed, SimStop, seeded, state,
)
from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data import tick_capture
from xauusd.realtime.market_data.batch import ClockAnomaly, Page, ReadClock
from xauusd.realtime.market_data.sdk_worker import RESTART_LIMIT, RESTART_WINDOW, SDKWorker
from xauusd.realtime.market_data.storage_limits import MIB, StorageLimits
from xauusd.realtime.market_data.tick_journal import TickJournal
from xauusd.realtime.market_data.utc_reference import MAX_AGE_NS, UTCObservation


def reference(sim, offset=0):
    return UTCObservation(sim.wall_ms + offset, sim.mono_ns, sim.mono_ns, "a" * 32)


@pytest.mark.parametrize("steps", [{2: -500}, {2: 1500, 3: 1500}, {2: 3600000}])
def test_poll_sleep_clock_fault_is_durable(tmp_path, steps):
    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted + 1000)
    sim.steps = steps
    feed = SimFeed(sim)
    limits = StorageLimits(0, 512 * MIB)
    assert tick_capture._collect(feed, path, SimStop(sim, 8), timer_ns=sim.timer,
                                 reference_provider=lambda _: reference(sim), storage_limits=limits) is False
    latched = state(path)
    assert latched["trust"] == "UNTRUSTED"
    tick_capture.collect_synthetic(feed, path, SimStop(sim, 2), timer_ns=sim.timer)
    assert state(path)["cursor"] == latched["cursor"]


def test_gradual_negative_offset_accumulates():
    sim = Sim(START)
    clock = ReadClock(sim.clock, sim.timer)
    clock.sample()
    for _ in range(5):
        sim.elapse(1)
        sim.step(-50)
        clock.sample()
    sim.elapse(1)
    sim.step(-50)
    with pytest.raises(ClockAnomaly, match="CLOCK_SKEW"):
        clock.sample()


@pytest.mark.parametrize("offset, age, nonce", [
    (-3600000, 0, "a" * 32), (0, MAX_AGE_NS + 1, "a" * 32),
    (0, -1, "a" * 32), (0, 0, "bad"),
])
def test_attestation_contract_rejects_bad_observations(offset, age, nonce):
    sim = Sim(START)
    sample = UTCObservation(sim.wall_ms + offset, sim.mono_ns, sim.mono_ns, nonce)
    with pytest.raises(ClockAnomaly):
        sample.check(sim.wall_ms + age // 1_000_000, sim.mono_ns + age, 0)


def test_pilot_journal_requires_fresh_attestation_on_every_open(tmp_path):
    path = tmp_path / "j.db"
    sim = Sim(START)
    with closing(TickJournal(path, BINDING, START, require_attestation=True)) as journal:
        journal.attest(reference(sim), START, sim.timer())
    with closing(TickJournal(path, BINDING, START)) as journal:
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            journal.ingest((Page(START, START + 1000, START + 2000, 0, ()),),
                           START + 2000, journal.checkpoint())
        with pytest.raises(ValueError, match="CLOCK_ATTESTATION_REQUIRED"):
            journal.append("CLOCK_ATTESTED", START, {"source": "host clock"})
        with pytest.raises(ClockAnomaly, match="CLOCK_ATTESTATION_REPLAY"):
            journal.attest(reference(sim), START, sim.timer())


def test_rolling_worker_budget_survives_isolated_crashes_and_restores_after_cooldown():
    sim = Sim(START)
    worker = SDKWorker(Event(), HostileSDK, timer=lambda: sim.timer() / 1e9)

    def crash():
        worker.request("connect", timeout=5)
        with pytest.raises(AdapterError, match="SDK_INTERRUPTED_IPC"):
            worker.request("pages", 1, 10, 4, timeout=2)

    try:
        for _ in range(RESTART_LIMIT + 1):
            crash()
            sim.elapse(RESTART_WINDOW + 1)
        for delay in (1, 2, 4, 8):
            crash()
            sim.elapse(delay)
        with pytest.raises(AdapterError, match="SDK_RESTART_EXHAUSTED"):
            worker.request("connect", timeout=5)
        sim.elapse(RESTART_WINDOW + 1)
        worker.request("connect", timeout=5)
        assert worker.failures == 0
        assert worker.request("pages", 100, 200, 4, timeout=5) == ("ok", 100, 200)
    finally:
        worker.close()


@pytest.mark.parametrize("reason", ["STORAGE_FREE_SPACE", "STORAGE_JOURNAL_BUDGET"])
def test_storage_limits_stop_before_connect(tmp_path, caplog, reason):
    path = tmp_path / "j.db"
    sim = Sim(START)
    feed = SimFeed(sim)
    with path.open("wb") as handle:
        handle.truncate(3 * MIB)
    limits = StorageLimits(10**18 if reason == "STORAGE_FREE_SPACE" else 0, 129 * MIB)
    assert tick_capture._collect(feed, path, SimStop(sim, 1), timer_ns=sim.timer,
                                 storage_limits=limits) is False
    assert reason in caplog.text and "wal_bytes" in caplog.text
    assert feed.connects == 0 and path.stat().st_size == 3 * MIB


@pytest.mark.parametrize("args", [
    ["--environment", "LIVE"],
    ["--environment", "DEMO LIVE", "--trusted-utc", "2026-12-04T00:00:00Z", "--clock-evidence", "host"],
])
def test_pilot_cli_rejects_live_and_caller_supplied_attestation(tmp_path, args):
    path = tmp_path / "j.db"
    result = run([sys.executable, "-m", tick_capture.__name__, "mt5-batch", "--db", str(path),
                  "--symbol", "XAUUSD", "--min-free-mib", "500", "--journal-budget-mib", "500",
                  *args], capture_output=True, timeout=10)
    assert result.returncode == 2 and not Path(path).exists()


def test_timed_admission_does_not_accumulate_overdue_first_retries(tmp_path, monkeypatch):
    from test_phase_05c_r3_iqa_delta import SupervisedSimFeed, attestation

    path = tmp_path / "j.db"
    _, accepted = seeded(path)
    sim = Sim(accepted)
    feed = SupervisedSimFeed(sim)
    append = TickJournal.append

    def delayed(journal, kind, *args, **kwargs):
        append(journal, kind, *args, **kwargs)
        if kind == "RECOVERY":
            sim.elapse(.030)

    def slow_read(low, high, recovery):
        if recovery:
            sim.elapse(.130)

    feed.on_read = slow_read
    monkeypatch.setattr(TickJournal, "append", delayed)
    tick_capture.collect_synthetic(feed, path, SimStop(sim, 600), timer_ns=sim.timer,
                                   clock_attestation=attestation(sim))
    with closing(TickJournal(path, BINDING, START)) as journal:
        metrics = journal.recovery_metrics(sim.wall_ms)
        overdue = journal.db.execute("""
            SELECT count(*) FROM coverage_intervals
            WHERE attempts=0 AND next_attempt_ms < ?
        """, (sim.wall_ms - 1000,)).fetchone()[0]
    assert overdue == 0 and metrics["deferred"] == 0
    assert metrics["exhausted"] >= 400 and metrics["active"] <= 200
