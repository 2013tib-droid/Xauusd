"""Operational boundary tests with synthetic time and spawned SDK substitutes."""

from contextlib import closing
import os
from threading import Event, Timer
from time import monotonic

import pytest

from test_phase_05c_r2_delta_iqa import CollectorFeed, Polls, START, empty_scan
from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data import sdk_worker, tick_journal as storage
from xauusd.realtime.market_data.batch import utc_at
from xauusd.realtime.market_data.tick_capture import collect_synthetic as collect


class SyntheticSDK:
    def __init__(self):
        self.account = (42, "synthetic")
        self.instrument = None

    def connect(self):
        pass

    def pages(self, low, high, **kwargs):
        if low == 1:
            Event().wait()
        if low == 2:
            os._exit(3)
        if low == 3:
            raise AdapterError("SATURATED_SECOND")
        return low, high

    def close(self):
        pass


@pytest.fixture
def worker():
    supervisor = sdk_worker.SDKWorker(Event(), SyntheticSDK)
    yield supervisor
    supervisor.close()


@pytest.mark.parametrize("fault, reason", [(1, "SDK_TIMEOUT"), (2, "SDK_INTERRUPTED_IPC")])
def test_worker_replaces_failed_process(worker, fault, reason):
    worker.request("connect", timeout=5)
    before = monotonic()
    with pytest.raises(AdapterError, match=reason):
        worker.request("pages", fault, 10, 4, timeout=0.15)
    assert monotonic() - before < 2
    assert worker.process is None
    with pytest.raises(AdapterError, match="SDK_RESTART_BACKOFF"):
        worker.request("connect", timeout=5)
    worker.retry_at = 0
    worker.request("connect", timeout=5)
    assert worker.request("pages", 4, 10, 4, timeout=1) == (4, 10)
    assert worker.restarts == 1


def test_worker_rejects_stale_frame(worker, monkeypatch):
    worker.request("connect", timeout=5)
    original = worker._receive

    def stale(pipe, result):
        original_result = sdk_worker.Queue(maxsize=1)
        original(pipe, original_result)
        sequence, status, value = original_result.get()
        result.put((sequence - 1, status, value))

    monkeypatch.setattr(worker, "_receive", stale)
    with pytest.raises(AdapterError, match="SDK_STALE_REPLY"):
        worker.request("pages", 4, 10, 4, timeout=1)
    assert worker.process is None


def test_worker_stop_interrupts_never_returning_call(worker):
    worker.request("connect", timeout=5)
    timer = Timer(0.1, worker.stop.set)
    timer.start()
    try:
        before = monotonic()
        with pytest.raises(AdapterError, match="SDK_STOPPING"):
            worker.request("pages", 1, 10, 4, timeout=10)
        assert monotonic() - before < 2
        assert worker.process is None
    finally:
        timer.cancel()
        timer.join()


def test_worker_restart_exhaustion(worker):
    for _ in range(sdk_worker.RESTART_LIMIT):
        worker.retry_at = 0
        worker.request("connect", timeout=5)
        with pytest.raises(AdapterError, match="SDK_INTERRUPTED_IPC"):
            worker.request("pages", 2, 10, 4, timeout=1)
    with pytest.raises(AdapterError, match="SDK_RESTART_EXHAUSTED"):
        worker.request("connect", timeout=5)
    assert worker.process is None


@pytest.mark.parametrize("offset", [7500, 3_608_000])
def test_clock_latch_survives_reconnect_restart_and_stable_plateau(tmp_path, offset):
    path = tmp_path / "ticks.db"
    binding = ["fixture", 42, "stub", {"symbol": "XAUUSD"}]
    with closing(storage.TickJournal(path, binding, START)) as journal:
        empty_scan(journal, START, START + 5000, START + 7000)
    collect(CollectorFeed([8000] * 4 + [offset] * 10), path, Polls(3), timer_ns=lambda: 0)
    collect(CollectorFeed([offset] * 10), path, Polls(3), timer_ns=lambda: 0)
    with closing(storage.TickJournal(path, binding, START)) as journal:
        assert journal.clock_untrusted()
        assert journal.checkpoint()[:4:3] == (START + 5000, START + 7000)
        assert journal.next_recovery(START + 120_000) is None
        with pytest.raises(ValueError, match="CLOCK_UNTRUSTED"):
            empty_scan(journal, START + 5000, START + 10_000, START + 12_000)
        journal.append("CLOCK_ATTESTED", START + 12_000, {"source": "synthetic reference"})
        assert not journal.clock_untrusted()
        empty_scan(journal, START + 5000, START + 10_000, START + 12_000)
    output = tmp_path / "replay.db"
    storage.replay_ticks(path, output)


def test_deferred_work_is_durable_and_promoted_without_losing_history(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "MAX_ACTIVE_RECOVERY", 2)
    path = tmp_path / "overload.db"
    with closing(storage.TickJournal(path, "synthetic", START)) as journal:
        for i in range(30):
            empty_scan(journal, START + i * 1000, START + (i + 1) * 1000, START + (i + 3) * 1000)
        assert journal.recovery_metrics(START + 90_000)["deferred"] == 28
        assert journal.db.execute("SELECT * FROM unverified_coverage_ranges").fetchall() == [
            (START, START + 30_000, "UNVERIFIED"),
        ]
        now = START + 90_000
        first = journal.next_recovery(now)
        journal.recover(first, (), now, journal.checkpoint(), failure="SATURATED_SECOND")
    with closing(storage.TickJournal(path, "synthetic", START)) as journal:
        second = journal.next_recovery(now)
        assert second == (START + 1000, START + 2000, 0)
        journal.recover(second, (), now, journal.checkpoint(), failure="EMPTY")
        assert journal.next_recovery(now) is None
        for _ in range(2):
            now += storage.RECOVERY_DELAY_MS
            interval = journal.next_recovery(now, first=False)
            assert interval[:2] == first[:2] or interval[:2] == second[:2]
            journal.recover(interval, (), now, journal.checkpoint(), failure="SATURATED_SECOND")
            if interval[:2] == first[:2]:
                second_interval = journal.next_recovery(now, first=False)
                if second_interval and second_interval[:2] == second[:2]:
                    journal.recover(second_interval, (), now, journal.checkpoint(), failure="EMPTY")
        metrics = journal.recovery_metrics(now)
        assert metrics["active"] == 2
        assert metrics["exhausted"] >= 1
        assert metrics["unverified"] == 30
        assert journal.next_recovery(now)[0] >= START + 2000
