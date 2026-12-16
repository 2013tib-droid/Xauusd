"""L8 / DC-IQA-01: worker lifecycle, deadline clock and fault injection (EDR-L8-01..04).

Tes ini memisahkan anggaran yang sebelumnya bercampur di ``SDKWorker.request``:

* startup  : spawn + import + konstruksi factory, berakhir di handshake READY;
* operasi  : deadline per permintaan, dihitung sesudah READY dengan jam resolusi tinggi;
* cleanup  : terminate/kill/join yang terbatas;
* fase     : klasifikasi admission / execution / reply saat deadline habis.

Semua keterlambatan disuntikkan secara sintetis (sleep di child atau di thread induk).
Hasil hijau di Linux **bukan** bukti Windows native: penjadwal, ``spawn`` dan jam Windows
hanya bisa dibuktikan di laptop owner (runbook L8).
"""

from contextlib import closing
from datetime import datetime, timezone
import json
import logging
import multiprocessing as mp
import os
import signal
import sqlite3
import time
from threading import Event, Timer

import pytest

from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data import sdk_worker
from xauusd.realtime.market_data.sdk_worker import SDKWorker, timeout_phase


class LifecycleSDK:
    """Spawned synthetic SDK; behaviour selected by environment, read in the child."""

    def __init__(self, *args):
        self.account = (42, "l8")
        self.instrument = None
        if os.environ.get("L8_FACTORY_RAISE"):
            raise RuntimeError("synthetic factory failure")
        time.sleep(float(os.environ.get("L8_STARTUP_DELAY", "0")))
        if os.environ.get("L8_IGNORE_SIGTERM") and hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, signal.SIG_IGN)

    def connect(self):
        pass

    def pages(self, low, high, *, max_calls, timer_ns):
        time.sleep(float(os.environ.get("L8_EXECUTION_DELAY", "0")))
        return low, high

    def close(self):
        pass


def _late_admission_worker(pipe, factory, args, parent_pid):
    """Child entry whose request reads wake up late: simulates worker scheduling delay."""
    delay = float(os.environ.get("L8_ADMISSION_DELAY", "0"))

    class Pipe:
        def __getattr__(self, name):
            return getattr(pipe, name)

        def recv_bytes(self, *a):
            frame = pipe.recv_bytes(*a)
            time.sleep(delay)
            return frame
    sdk_worker._worker(Pipe(), factory, args, parent_pid)


def _forged_ready_worker(pipe, factory, args, parent_pid):
    """Child entry that announces READY for a different process id."""
    class Pipe:
        def __getattr__(self, name):
            return getattr(pipe, name)

        def send_bytes(self, frame):
            token, status, value = mp.reduction.ForkingPickler.loads(frame)
            if status == "ready":
                frame = mp.reduction.ForkingPickler.dumps((token, status, value + 1))
            pipe.send_bytes(frame)
    sdk_worker._worker(Pipe(), factory, args, parent_pid)


def _alive(pid):
    if os.name == "nt":
        import ctypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel.OpenProcess(0x1000 | 0x00100000, False, pid)  # QUERY_LIMITED | SYNCHRONIZE
        if not handle:
            return False
        try:
            return kernel.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:  # reaped zombies are gone; an unreaped one would still answer
        with open(f"/proc/{pid}/stat") as stat:
            return stat.read().split(") ", 1)[1][0] != "Z"
    except OSError:
        return True


@pytest.fixture
def worker():
    supervisor = SDKWorker(Event(), LifecycleSDK)
    yield supervisor
    supervisor.close(graceful=False)


# ---------------------------------------------------------------------------
# EDR-L8-03: phase classification is a pure function (deterministic)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("progress, phase", [
    ((0, 0, 0, 0), "admission"),            # child never stamped this request
    ((6, 900, 0, 0), "admission"),          # stamp from an older token
    ((7, 900, 0, 0), "admission"),          # stamp older than dispatch (torn/stale)
    ((7, 1100, 0, 0), "execution"),         # started, SDK still running
    ((7, 1100, 1200, 0), "reply"),          # finished, not yet serialized
    ((7, 1100, 1200, 1250), "reply"),       # serialized, reply IPC / parent scheduling
])
def test_timeout_phase_classification(progress, phase):
    assert timeout_phase(7, progress, 1000, 10_000) == phase


def test_deadline_clock_is_high_resolution_and_system_wide():
    assert sdk_worker._clock_ns is time.perf_counter_ns
    info = time.get_clock_info("perf_counter")
    assert info.monotonic and info.resolution <= 1e-6


def test_coarse_collector_clock_cannot_fire_the_deadline_early(monkeypatch):
    """v1.46 §3.6: a GetTickCount64-like clock lagging then jumping 2 ticks.

    The old engine computed the 150 ms deadline from ``time.monotonic``; a clock that
    jumps 31.25 ms per read made a 40 ms read time out. The deadline must not depend on it.
    """
    state = {"t": 0.0}

    def jumping():
        state["t"] += 0.03125
        return state["t"]
    monkeypatch.setattr(sdk_worker, "monotonic", jumping)
    monkeypatch.setattr(sdk_worker, "monotonic_ns", lambda: int(jumping() * 1e9))
    monkeypatch.setenv("L8_EXECUTION_DELAY", "0.04")
    supervisor = SDKWorker(Event(), LifecycleSDK)
    try:
        supervisor.request("connect", timeout=10)
        for _ in range(5):
            assert supervisor.request("pages", 1, 2, 4, timeout=0.15) == (1, 2)
        assert supervisor.timeouts == 0
    finally:
        supervisor.close(graceful=False)


# ---------------------------------------------------------------------------
# EDR-L8-02: startup budget is separate from the operation deadline
# ---------------------------------------------------------------------------

def test_slow_startup_is_not_charged_to_connect(monkeypatch):
    monkeypatch.setenv("L8_STARTUP_DELAY", "1.0")
    supervisor = SDKWorker(Event(), LifecycleSDK)
    try:
        supervisor.request("connect", timeout=0.5)
        assert supervisor.startup_ns >= 1_000_000_000
        assert supervisor.request("pages", 1, 2, 4, timeout=0.15) == (1, 2)
    finally:
        supervisor.close(graceful=False)


def test_startup_budget_is_enforced_and_child_reaped(monkeypatch):
    monkeypatch.setattr(sdk_worker, "STARTUP_TIMEOUT", 0.5)
    monkeypatch.setenv("L8_STARTUP_DELAY", "30")
    supervisor = SDKWorker(Event(), LifecycleSDK)
    began = time.monotonic()
    with pytest.raises(AdapterError, match="SDK_STARTUP_TIMEOUT"):
        supervisor.request("connect", timeout=10)
    assert time.monotonic() - began < 0.5 + 3
    assert supervisor.process is None and supervisor.failure_counts["SDK_STARTUP_TIMEOUT"] == 1
    assert supervisor.failures == 1 and supervisor.retry_at > 0


def test_factory_failure_is_a_bounded_startup_failure(monkeypatch):
    monkeypatch.setenv("L8_FACTORY_RAISE", "1")
    supervisor = SDKWorker(Event(), LifecycleSDK)
    began = time.monotonic()
    with pytest.raises(AdapterError, match="SDK_STARTUP_FAILED"):
        supervisor.request("connect", timeout=10)
    assert time.monotonic() - began < sdk_worker.STARTUP_TIMEOUT
    assert supervisor.process is None


def test_forged_ready_is_refused(monkeypatch):
    monkeypatch.setattr(sdk_worker, "_worker", _forged_ready_worker)
    supervisor = SDKWorker(Event(), LifecycleSDK)
    with pytest.raises(AdapterError, match="SDK_STARTUP_FAILED"):
        supervisor.request("connect", timeout=10)
    assert supervisor.process is None


def test_stop_during_startup_is_bounded_and_not_a_failure(monkeypatch):
    monkeypatch.setenv("L8_STARTUP_DELAY", "30")
    supervisor = SDKWorker(Event(), LifecycleSDK)
    timer = Timer(0.3, supervisor.stop.set)
    timer.start()
    try:
        began = time.monotonic()
        with pytest.raises(AdapterError, match="SDK_STOPPING"):
            supervisor.request("connect", timeout=10)
        assert time.monotonic() - began < 0.3 + 3
        assert supervisor.process is None and supervisor.failures == 0
    finally:
        timer.cancel()


# ---------------------------------------------------------------------------
# EDR-L8-01/03: deadline enforcement under injected delays (Task B)
# ---------------------------------------------------------------------------

def _expire(supervisor, caplog, *, timeout=0.15):
    supervisor.request("connect", timeout=10)
    pid = supervisor.process.pid
    began = time.perf_counter()
    with caplog.at_level(logging.DEBUG, logger=sdk_worker.__name__):
        with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
            supervisor.request("pages", 1, 2, 4, timeout=timeout)
    elapsed = time.perf_counter() - began
    line = next(r.getMessage() for r in caplog.records if r.msg.startswith("sdk_deadline"))
    return pid, elapsed, line


def test_admission_delay_times_out_as_admission_and_reaps_worker(monkeypatch, caplog):
    monkeypatch.setattr(sdk_worker, "_worker", _late_admission_worker)
    monkeypatch.setenv("L8_ADMISSION_DELAY", "0.4")
    supervisor = SDKWorker(Event(), LifecycleSDK)
    try:
        pid, elapsed, line = _expire(supervisor, caplog)
        assert "phase=admission" in line and supervisor.timeout_phases == {"admission": 1}
        # The deadline is never extended by the late child: bound = timeout + cleanup.
        cleanup = sdk_worker.TERMINATE_WAIT + sdk_worker.KILL_WAIT + sdk_worker.READER_WAIT
        assert elapsed < 0.15 + cleanup + 0.5
        assert supervisor.process is None and not _alive(pid)
    finally:
        supervisor.close(graceful=False)


def test_execution_overrun_times_out_as_execution(monkeypatch, caplog, worker):
    monkeypatch.setenv("L8_EXECUTION_DELAY", "1.0")
    pid, elapsed, line = _expire(worker, caplog)
    assert "phase=execution" in line and worker.timeout_phases == {"execution": 1}
    assert worker.process is None and not _alive(pid)


def test_reply_delay_times_out_as_reply(monkeypatch, caplog, worker):
    receive = worker._receive

    def delayed(pipe, result):
        time.sleep(0.3)
        receive(pipe, result)
    monkeypatch.setattr(worker, "_receive", delayed)
    pid, elapsed, line = _expire(worker, caplog)
    assert "phase=reply" in line and worker.timeout_phases == {"reply": 1}
    assert worker.process is None and not _alive(pid)


@pytest.mark.parametrize("admission, execution, ok", [
    (0.0, 0.0, True),      # idle
    (0.02, 0.05, True),    # Windows-like wake-up (one or two scheduler quanta)
    (0.05, 0.05, True),    # heavy wake-up, still inside the end-to-end budget
    (0.0, 0.3, False),     # SDK too slow
    (0.3, 0.0, False),     # worker starved beyond the budget
])
def test_delay_sweep_respects_end_to_end_budget(monkeypatch, admission, execution, ok):
    """End-to-end (dispatch -> consumed) is the only acceptance rule; margins >= 50 ms."""
    monkeypatch.setattr(sdk_worker, "_worker", _late_admission_worker)
    monkeypatch.setenv("L8_ADMISSION_DELAY", str(admission))
    monkeypatch.setenv("L8_EXECUTION_DELAY", str(execution))
    supervisor = SDKWorker(Event(), LifecycleSDK)
    try:
        supervisor.request("connect", timeout=10)
        if ok:
            assert supervisor.request("pages", 1, 2, 4, timeout=0.15) == (1, 2)
            assert supervisor.process is not None and supervisor.failures == 0
        else:
            with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
                supervisor.request("pages", 1, 2, 4, timeout=0.15)
            assert supervisor.process is None and supervisor.timeouts == 1
    finally:
        supervisor.close(graceful=False)


def _silent_worker(pipe, factory, args, parent_pid):
    """Child entry that announces READY and then never reads a request."""
    class Pipe:
        def __getattr__(self, name):
            return getattr(pipe, name)

        def recv_bytes(self, *a):
            time.sleep(60)
            return pipe.recv_bytes(*a)
    sdk_worker._worker(Pipe(), factory, args, parent_pid)


def test_request_reaches_child_before_reply_reader_thread_starts(monkeypatch, worker):
    """DC-IQA-01 Paket B: thread start/scheduling is not charged to admission.

    The reply reader's ``Thread.start`` is made 400 ms slow (a starved parent
    thread). The request must already be on the wire: the child starts at once,
    finishes its 300 ms read, and the reply is consumed inside the unchanged
    600 ms deadline. Sending from the reader thread would start the child only
    after 400 ms and overrun (400 + 300 > 600).
    """
    import threading

    class SlowStart(threading.Thread):
        def start(self):
            time.sleep(0.4)
            super().start()

    monkeypatch.setenv("L8_EXECUTION_DELAY", "0.3")
    worker.request("connect", timeout=10)
    monkeypatch.setattr(sdk_worker, "Thread", SlowStart)
    began = sdk_worker._clock_ns()
    assert worker.request("pages", 1, 2, 4, timeout=0.6) == (1, 2)
    (started, finished, serialized), delivered = worker.delivery
    assert started - began < 200_000_000, "child admission waited for the reader thread"
    assert worker.failures == 0 and worker.timeouts == 0 and worker.generation_requests == 2


def test_request_send_cannot_block_on_a_child_that_never_reads(monkeypatch):
    """Sending in the caller is bounded: one frame always fits the pipe buffer."""
    from multiprocessing import connection
    assert sdk_worker.MAX_REQUEST + 4 <= connection.BUFSIZE  # 4-byte length header
    monkeypatch.setattr(sdk_worker, "_worker", _silent_worker)
    supervisor = SDKWorker(Event(), LifecycleSDK)
    try:
        supervisor._start()
        pid = supervisor.process.pid
        began = time.perf_counter()
        with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
            supervisor.request("pages", 1, 2, 4, timeout=0.15)
        cleanup = sdk_worker.TERMINATE_WAIT + sdk_worker.KILL_WAIT + sdk_worker.READER_WAIT
        assert time.perf_counter() - began < 0.15 + cleanup + 0.5
        assert supervisor.timeout_phases == {"admission": 1}
        assert supervisor.process is None and not _alive(pid)
    finally:
        supervisor.close(graceful=False)


def test_deadline_log_names_generation_and_request(monkeypatch, caplog, worker):
    monkeypatch.setenv("L8_EXECUTION_DELAY", "1.0")
    pid, elapsed, line = _expire(worker, caplog)
    assert "phase=execution" in line and line.endswith("generation=1 request=2")


def test_late_reply_is_never_delivered_to_the_next_generation(monkeypatch, worker):
    monkeypatch.setenv("L8_EXECUTION_DELAY", "0.25")
    worker.request("connect", timeout=10)
    with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
        worker.request("pages", 1, 2, 4, timeout=0.15)
    monkeypatch.setenv("L8_EXECUTION_DELAY", "0")
    worker.retry_at = 0
    worker.request("connect", timeout=10)
    assert worker.request("pages", 3, 4, 4, timeout=1) == (3, 4)
    assert worker.restarts == 1 and worker.failure_counts == {"SDK_TIMEOUT": 1}


# ---------------------------------------------------------------------------
# EDR-L8-04: cleanup budget
# ---------------------------------------------------------------------------

def test_terminate_resistant_worker_is_killed_within_cleanup_budget(monkeypatch, worker):
    monkeypatch.setenv("L8_IGNORE_SIGTERM", "1")
    monkeypatch.setenv("L8_EXECUTION_DELAY", "5")
    worker.request("connect", timeout=10)
    pid = worker.process.pid
    began = time.perf_counter()
    with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
        worker.request("pages", 1, 2, 4, timeout=0.15)
    budget = 0.15 + sdk_worker.TERMINATE_WAIT + sdk_worker.KILL_WAIT + sdk_worker.READER_WAIT
    assert time.perf_counter() - began < budget + 0.5
    assert worker.process is None and not _alive(pid)


def test_unkillable_worker_is_reported_not_forgotten(worker):
    worker.request("connect", timeout=10)
    real = worker.process

    class Stuck:
        pid = real.pid

        def is_alive(self):
            return True

        def join(self, timeout=None):
            pass

        def terminate(self):
            pass

        def kill(self):
            pass

    worker.process = Stuck()
    with pytest.raises(RuntimeError, match="failed to terminate"):
        worker.close(graceful=False)
    assert isinstance(worker.process, Stuck) and worker.pipe is not None
    worker.process = real


# ---------------------------------------------------------------------------
# Collector level: a recovery timeout is fail-closed, journal consistent, no orphan
# ---------------------------------------------------------------------------

def test_recovery_timeout_stops_session_with_consistent_journal(tmp_path, monkeypatch):
    from test_phase_05c_r3_iqa_delta import LatencySDK, _recovery_backlog, collect
    from xauusd.realtime.market_data.batch import utc_ms
    from xauusd.realtime.market_data.sdk_worker import SupervisedBatchAdapter

    monkeypatch.setenv("IQA_RECOVERY_LATENCY", "0.4")   # beyond the 150 ms recovery deadline
    path = tmp_path / "j.db"
    _recovery_backlog(path)
    with closing(sqlite3.connect(path)) as db:
        ticks_before = db.execute("SELECT count(*) FROM ticks").fetchone()[0]
    stop = Event()
    guard = Timer(25, stop.set)
    guard.start()
    adapter = SupervisedBatchAdapter("XAUUSD", "DEMO LIVE", 1.0, stop, factory=LatencySDK)
    reference = utc_ms(datetime.now(timezone.utc))
    try:
        result = collect(adapter, path, stop, clock_attestation=(
            reference, time.monotonic_ns(), {"source": "l8", "reference_ms": reference}))
    finally:
        guard.cancel()
    assert result is False and not stop.is_set(), "collector must stop itself, not time out"
    assert adapter.worker.process is None and adapter.worker.timeouts == 1
    with closing(sqlite3.connect(path)) as db:
        failures = [json.loads(p)["failure"] for (p,) in db.execute(
            "SELECT payload FROM inputs WHERE kind='RECOVERY'")]
        reason = db.execute("SELECT json_extract(payload, '$.reason') FROM inputs "
                            "WHERE kind='FAULT' ORDER BY id DESC LIMIT 1").fetchone()[0]
        assert db.execute("SELECT count(*) FROM ticks").fetchone()[0] == ticks_before
    assert failures == ["SDK_TIMEOUT"]
    assert reason == "RECOVERY_SESSION_LOST"


# ---------------------------------------------------------------------------
# PAKET-15: P1-01 (READY terlambat) dan P1-02 (fase pada deadline)
# ---------------------------------------------------------------------------
# Aturan batas yang sama dengan penerimaan balasan operasi: sebuah kejadian sah
# hanya bila ``now < deadline``. Tepat di deadline = terlambat.

def _ready_pipe():
    frame = bytes(mp.reduction.ForkingPickler.dumps((sdk_worker.READY_TOKEN, "ready", 9)))
    return type("Pipe", (), {"poll": lambda self, t: True,
                             "recv_bytes": lambda self, limit: frame})()


def _late_wakeup(monkeypatch, after):
    """Antrian READY yang menjalankan ``after`` *sesudah* item diambil.

    Ini memodelkan induk yang bangun/men-decode terlambat secara deterministik: pemeriksaan
    di awal loop masih melihat waktu sebelum deadline, jadi hanya pemeriksaan ulang sesudah
    penerimaan yang bisa menolak READY.
    """
    class LateQueue(sdk_worker.Queue):
        def get(self, *args, **kwargs):
            item = super().get(*args, **kwargs)
            after()
            return item
    monkeypatch.setattr(sdk_worker, "Queue", LateQueue)


@pytest.mark.parametrize("offset, expected", [
    (-1, None), (0, "SDK_STARTUP_TIMEOUT"), (1, "SDK_STARTUP_TIMEOUT")])
def test_ready_boundary_is_strict(monkeypatch, offset, expected):
    now = [1_000]
    deadline = 1_000 + int(sdk_worker.STARTUP_TIMEOUT * 1e9)
    monkeypatch.setattr(sdk_worker, "_clock_ns", lambda: now[0])
    _late_wakeup(monkeypatch, lambda: now.__setitem__(0, deadline + offset))
    worker = SDKWorker(Event(), None)
    assert worker._await_ready(_ready_pipe(), type("P", (), {"pid": 9})(), deadline) == expected


def test_ready_after_stop_during_receive_is_stopping_not_success(monkeypatch):
    worker = SDKWorker(Event(), None)
    _late_wakeup(monkeypatch, worker.stop.set)
    reason = worker._await_ready(_ready_pipe(), type("P", (), {"pid": 9})(),
                                 sdk_worker._clock_ns() + 10**12)
    assert reason == "SDK_STOPPING"


def test_stalled_partial_ready_frame_cannot_outlive_startup_deadline():
    """``poll`` reports bytes, but the frame never completes: the wait is still bounded."""
    release = Event()

    class Partial:
        def poll(self, timeout):
            return True

        def recv_bytes(self, limit):
            release.wait(30)
            raise EOFError

    worker = SDKWorker(Event(), None)
    began = time.perf_counter()
    try:
        reason = worker._await_ready(Partial(), type("P", (), {"pid": 9})(),
                                     sdk_worker._clock_ns() + 300_000_000)
    finally:
        release.set()
    assert reason == "SDK_STARTUP_TIMEOUT"
    assert time.perf_counter() - began < 0.3 + 0.5


def test_held_spawn_charges_startup_budget_and_reaps_without_dispatch(monkeypatch):
    """Spawn tertahan melewati deadline: READY yang tiba sesudahnya ditolak, anak dibersihkan."""
    monkeypatch.setattr(sdk_worker, "STARTUP_TIMEOUT", 0.5)
    spawned = []
    original = mp.get_context("spawn").Process.start

    def held_start(process):
        original(process)
        spawned.append(process.pid)
        time.sleep(0.8)   # lebih lama dari anggaran startup; anak sempat kirim READY
    monkeypatch.setattr(mp.get_context("spawn").Process, "start", held_start)
    supervisor = SDKWorker(Event(), LifecycleSDK)
    try:
        with pytest.raises(AdapterError, match="SDK_STARTUP_TIMEOUT"):
            supervisor.request("connect", timeout=10)
        assert supervisor.process is None and supervisor.reader is None
        assert supervisor.token == 0, "tidak boleh ada dispatch pada generasi yang gagal startup"
        assert supervisor.failure_counts == {"SDK_STARTUP_TIMEOUT": 1}
        assert spawned and not _alive(spawned[0]), "tidak boleh ada PID yatim"
    finally:
        supervisor.close(graceful=False)


def test_late_ready_from_real_child_is_rejected_and_reaped(monkeypatch):
    """Anak nyata mengirim READY setelah batas: bukan sukses, anak dibunuh, tanpa dispatch."""
    monkeypatch.setattr(sdk_worker, "STARTUP_TIMEOUT", 0.6)
    monkeypatch.setenv("L8_STARTUP_DELAY", "1.2")
    pids = []
    original = sdk_worker.SDKWorker._await_ready

    def recording(self, pipe, process, deadline=None):
        pids.append(process.pid)
        return original(self, pipe, process, deadline)
    monkeypatch.setattr(sdk_worker.SDKWorker, "_await_ready", recording)
    supervisor = SDKWorker(Event(), LifecycleSDK)
    try:
        with pytest.raises(AdapterError, match="SDK_STARTUP_TIMEOUT"):
            supervisor.request("connect", timeout=10)
        assert supervisor.token == 0 and supervisor.process is None
        assert pids and not _alive(pids[0])
    finally:
        supervisor.close(graceful=False)


@pytest.mark.parametrize("progress, phase", [
    ((7, 1999, 0, 0), "execution"),         # mulai tepat sebelum deadline
    ((7, 2000, 0, 0), "admission"),         # mulai tepat di deadline = terlambat
    ((7, 2500, 2600, 2700), "admission"),   # mulai sesudah deadline, terlihat belakangan
    ((7, 1100, 1999, 0), "reply"),          # selesai tepat sebelum deadline
    ((7, 1100, 2000, 2001), "execution"),   # selesai tepat di deadline = terlambat
    ((7, 1100, 2600, 2700), "execution"),   # selesai sesudah deadline, induk bangun belakangan
    ((7, 1100, 1500, 2600), "reply"),       # selesai sebelum batas, serialisasi sesudahnya
])
def test_timeout_phase_is_judged_at_the_deadline(progress, phase):
    assert timeout_phase(7, progress, 1000, 2000) == phase


def test_recovery_contract_is_unchanged():
    """PAKET-15 tidak boleh menyentuh kontrak recovery (EDR-L8-05, keputusan Paket 8 A)."""
    assert sdk_worker.RECOVERY_TIMEOUT == 0.15
    assert sdk_worker.RECOVERY_CALLS == 4
    assert sdk_worker.RECOVERY_COMMIT_RESERVE == 0.04
    assert sdk_worker.RECOVERY_SCHEDULING_RESERVE == 0.005
    assert sdk_worker.RECOVERY_FRACTION == 0.8
    assert sdk_worker.STARTUP_TIMEOUT == 10.0
