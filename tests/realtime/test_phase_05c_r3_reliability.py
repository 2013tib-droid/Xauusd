"""Operational boundary tests with synthetic time and spawned SDK substitutes."""

from contextlib import closing
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import sqlite3
import sys
from threading import Event, Timer
from time import monotonic

import pytest

from test_phase_05c_r2_delta_iqa import CollectorFeed, Polls, START, empty_scan
from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data import sdk_worker, tick_capture, tick_journal as storage
from xauusd.realtime.market_data.batch import Page, utc_at
from xauusd.realtime.market_data.tick_capture import collect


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


@dataclass
class ProbeInstrument:
    symbol: str = "XAUUSD"
    tick_size: float = 0.01


class CollectorProbeSDK:
    """R3 IQA synthetic SDK, imported by the real spawned worker."""
    account = (42, "synthetic")
    instrument = ProbeInstrument()

    def __init__(self, symbol, environment):
        self.scenario = Path(symbol)

    def connect(self):
        pass

    def pages(self, low, high, *, max_calls, timer_ns):
        now, mode = json.loads(self.scenario.read_text())
        if mode == "slow_recovery" and max_calls == 4:
            Event().wait()
        if mode == "read_failure" and max_calls == 32:
            raise AdapterError("MT5_TERMINAL_DISCONNECTED")
        return (Page(low, high, now, 0, ()),)

    def close(self):
        pass


class CollectorProbe(Event):
    """Advance poll time deterministically while retaining real IPC deadlines."""
    def __init__(self, path, modes, *, step=0, interval=None):
        super().__init__()
        self.path = path
        self.modes = iter(modes)
        self.step = step
        self.elapsed = 0
        self.interval = interval
        self.now = START + 120_000
        self._next_mode()

    def _next_mode(self):
        mode = next(self.modes, None)
        if mode is None:
            self.set()
        else:
            self.path.write_text(json.dumps([self.now, mode]))

    def wait(self, timeout):
        advance = round(1000 * (self.interval or timeout))
        self.elapsed += advance
        self.now += advance + self.step
        self.step = 0
        self._next_mode()
        return self.is_set()

    def adapter(self):
        adapter = sdk_worker.SupervisedBatchAdapter(
            str(self.path), "DEMO LIVE", 1.0, self, factory=CollectorProbeSDK,
        )
        adapter.clock = lambda: utc_at(self.now)
        return adapter

    def timer_ns(self):
        return self.elapsed * 1_000_000

    def run(self, adapter, db, *, reference=None):
        reference = self.now if reference is None else reference
        return collect(adapter, db, self, timer_ns=self.timer_ns, clock_attestation=(
            reference, self.timer_ns(), {"source": "independent synthetic UTC", "reference_ms": reference},
        ))


@pytest.fixture
def probe_journal(tmp_path):
    path = tmp_path / "supervised.db"
    binding = ["DEMO LIVE", 42, "synthetic", asdict(ProbeInstrument())]
    with closing(storage.TickJournal(path, binding, START)) as journal:
        for low in range(START, START + 80_000, 1000):
            empty_scan(journal, low, low + 1000, low + 2000)
    return path


def probe_state(path):
    with closing(sqlite3.connect(path)) as db:
        state = db.execute("SELECT cursor_ms, accepted_ms FROM state").fetchone()
        trust = db.execute("SELECT status FROM clock_trust").fetchone()
        inputs = [(kind, json.loads(payload)) for kind, payload in
                  db.execute("SELECT kind, payload FROM inputs ORDER BY id")]
    return state, trust[0] if trust else None, inputs


def test_supervised_start_requires_attestation(tmp_path):
    probe = CollectorProbe(tmp_path / "scenario", ["normal"])
    adapter = probe.adapter()
    with pytest.raises(ValueError, match="Independent UTC attestation required"):
        collect(adapter, tmp_path / "new.db", probe)
    assert adapter.worker.token == 0


@pytest.mark.parametrize("offset", [-5000, 5000])
def test_supervised_rejects_disagreeing_reference(tmp_path, probe_journal, caplog, offset):
    probe = CollectorProbe(tmp_path / "scenario", ["normal"] * 4)
    before, _, inputs = probe_state(probe_journal)
    assert probe.run(probe.adapter(), probe_journal, reference=probe.now + offset) is False
    state, trust, after = probe_state(probe_journal)
    assert state == before
    assert trust == "UNTRUSTED"
    assert [kind for kind, _ in after[len(inputs):]] == ["FAULT"]
    assert caplog.text.count("collector_clock_locked reason=CLOCK_ATTESTATION_MISMATCH") == 1


def test_supervised_clock_step_and_restart(tmp_path, probe_journal, caplog):
    probe = CollectorProbe(tmp_path / "scenario", ["normal"] * 4, step=3_600_000)
    assert probe.run(probe.adapter(), probe_journal) is False
    before, trust, inputs = probe_state(probe_journal)
    assert trust == "UNTRUSTED"
    assert caplog.text.count("collector_clock_locked reason=CLOCK_SKEW") == 1
    assert [kind for kind, _ in inputs[-(sdk_worker.RECOVERY_CALLS + 4):]] == [
        "CLOCK_ATTESTED", "RECONNECT", "BATCH", *["RECOVERY"] * sdk_worker.RECOVERY_CALLS, "FAULT",
    ]
    intervals = [payload["interval"] for kind, payload in inputs if kind == "RECOVERY"]
    assert intervals == [[low, low + 1000, 0] for low in range(START, START + 4000, 1000)]

    restart = CollectorProbe(probe.path, ["normal"])
    adapter = restart.adapter()
    adapter.clock = lambda: utc_at(restart.now + 3_600_000)
    assert restart.run(adapter, probe_journal) is False
    assert probe_state(probe_journal)[:2] == (before, "UNTRUSTED")

    fixed = CollectorProbe(probe.path, ["normal"] * 4, interval=10)
    assert fixed.run(fixed.adapter(), probe_journal) is None
    (cursor, accepted), trust, inputs = probe_state(probe_journal)
    assert trust == "TRUSTED"
    assert cursor > before[0]
    assert accepted <= fixed.now
    assert sum(kind == "CLOCK_ATTESTED" for kind, _ in inputs) == 2


def test_supervised_isolated_timeouts_rearm_budget(tmp_path, probe_journal, monkeypatch, caplog):
    iterations = sdk_worker.RESTART_LIMIT + 1
    probe = CollectorProbe(tmp_path / "scenario", ["slow_recovery", "normal", "normal"] * iterations, interval=31)
    monkeypatch.setattr(sdk_worker, "monotonic", lambda: monotonic() + probe.elapsed / 1000)
    adapter = probe.adapter()
    assert probe.run(adapter, probe_journal) is None
    assert adapter.worker.restarts == iterations
    assert adapter.worker.consecutive_failures == 0
    _, trust, inputs = probe_state(probe_journal)
    assert trust == "TRUSTED"
    assert sum(kind == "RECOVERY" and payload["failure"] == "SDK_TIMEOUT"
               for kind, payload in inputs) == iterations
    assert caplog.text.count("collector_degraded reason=SDK_TIMEOUT") == iterations


def test_supervised_logs_recovery_overload_once(tmp_path, probe_journal, monkeypatch, caplog):
    monkeypatch.setattr(storage, "MAX_ACTIVE_RECOVERY", 2)
    probe = CollectorProbe(tmp_path / "scenario", ["normal"] * 3)
    assert probe.run(probe.adapter(), probe_journal) is None
    assert caplog.text.count("collector_degraded reason=RECOVERY_OVERLOAD") == 1
    assert probe_state(probe_journal)[1] == "TRUSTED"


@pytest.mark.parametrize("mode, reason", [
    ("slow_recovery", "SDK_TIMEOUT"),
    ("read_failure", "MT5_TERMINAL_DISCONNECTED"),
])
def test_supervised_persistent_failures_exit_unhealthy(tmp_path, probe_journal, monkeypatch, caplog, mode, reason):
    probe = CollectorProbe(tmp_path / "scenario", [mode] * 30)
    monkeypatch.setattr(sdk_worker, "monotonic", lambda: monotonic() + probe.elapsed / 1000)
    adapter = probe.adapter()
    # Exercise the CLI status mapping while injecting only the clock and SDK.
    def collect_with_probe_clock(adapter, path, stop, **kwargs):
        return collect(adapter, path, stop, timer_ns=probe.timer_ns, **kwargs)

    class ProbeAdapter(sdk_worker.SupervisedBatchAdapter):
        def __init__(self, *_):
            self.__dict__.update(vars(adapter))

    monkeypatch.setattr(tick_capture, "collect", collect_with_probe_clock)
    monkeypatch.setattr(tick_capture, "monotonic_ns", probe.timer_ns)
    monkeypatch.setattr(tick_capture, "Event", lambda: probe)
    monkeypatch.setattr(tick_capture, "SupervisedBatchAdapter", ProbeAdapter)
    monkeypatch.setattr(sys, "argv", [
        "tick_capture", "mt5-batch", "--db", str(probe_journal), "--symbol", "XAUUSD",
        "--environment", "DEMO LIVE", "--trusted-utc", utc_at(probe.now).isoformat(),
        "--clock-evidence", "independent synthetic UTC",
    ])
    monkeypatch.setattr(tick_capture.signal, "signal", lambda *_: None)
    assert tick_capture.main() == 1
    assert adapter.worker.restarts == sdk_worker.RESTART_LIMIT - 1
    assert adapter.worker.consecutive_failures == sdk_worker.RESTART_LIMIT
    assert adapter.worker.process is None
    _, trust, inputs = probe_state(probe_journal)
    assert trust == "TRUSTED"
    assert sum(kind == "FAULT" and payload["reason"] == reason
               for kind, payload in inputs) == sdk_worker.RESTART_LIMIT
    if mode == "slow_recovery":
        assert sum(kind == "RECOVERY" and payload["failure"] == reason
                   for kind, payload in inputs) == sdk_worker.RESTART_LIMIT
    assert caplog.text.count("collector_degraded reason=") == 1
    assert "collector_unhealthy reason=SDK_RESTART_EXHAUSTED" in caplog.text
