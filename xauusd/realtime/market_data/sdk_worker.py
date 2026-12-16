"""Process boundary for synchronous, read-only MT5 operations."""

from datetime import datetime, timezone
from collections import Counter, deque
import ctypes
import multiprocessing as mp
import logging
import math
from dataclasses import is_dataclass
import os
from queue import Empty, Queue
import signal
from struct import Struct
import sys
from threading import Thread
from time import monotonic, monotonic_ns, perf_counter_ns

from ..adapters import AdapterError
from .batch import ClockAnomaly, MT5TickBatchAdapter, Page, Tick


MAX_REPLY = 8 * 1024 * 1024
MAX_REQUEST = 4096
RESTART_LIMIT = 4
RESTART_WINDOW = 60.0
RECOVERY_TIMEOUT = 0.15
RECOVERY_COMMIT_RESERVE = 0.04
RECOVERY_CALLS = 4
RECOVERY_FRACTION = 0.8
RECOVERY_SCHEDULING_RESERVE = 0.005
FOREGROUND_TIMEOUT = 0.75
# Startup budget: spawn, interpreter import and factory construction, ending
# with the READY handshake. It is separate from every operation deadline, so
# platform spawn cost (Windows ``spawn``: 1.4-4.5 s measured on the owner
# laptop, 12 Dec 2026) is never charged to ``connect`` or to a recovery read.
STARTUP_TIMEOUT = 10.0
READY_TOKEN = 0
# Cleanup budget of ``close``: graceful close, terminate, kill, reader join.
CLOSE_GRACE = 0.05
TERMINATE_WAIT = 0.25
KILL_WAIT = 0.5
READER_WAIT = 0.25
TIMING_FRAME = Struct("!QQQ")
LOG = logging.getLogger(__name__)
# Deadline clock (DC-IQA-01, EDR-L8-01). ``time.monotonic`` on CPython < 3.13
# for Windows is GetTickCount64 (15.625 ms ticks, observed lagging by up to
# 18 ms), which fired the 150 ms recovery deadline after 131.6-148.8 ms of
# real time. ``perf_counter_ns`` is QueryPerformanceCounter on Windows and
# CLOCK_MONOTONIC on Linux: high resolution, monotonic and system-wide, so
# child stamps and parent deadlines are comparable. The budget is unchanged;
# only its measurement becomes exact.
_clock_ns = perf_counter_ns


def timeout_phase(token, progress, dispatched, deadline):
    """Classify where an expired request was *at its deadline* (P1-02).

    The child's stamps are compared with the absolute ``deadline``, not with
    the moment the parent happens to observe them: a parent that wakes late
    must not relabel an execution overrun as ``reply``. An event stamped at or
    after the deadline did not happen in time, the same rule that refuses a
    reply consumed at ``deadline`` (accepted only when ``now < deadline``).

    ``admission``: the child had not begun this request before the deadline
    (scheduling of the worker, or request IPC). ``execution``: the SDK call had
    begun but not finished before the deadline. ``reply``: the child finished
    before the deadline; serialization, reply IPC or parent scheduling consumed
    the remainder. Stamps are diagnostic only: they never extend a deadline.
    """
    stamped, started, finished, serialized = progress
    if stamped != token or not dispatched <= started < deadline:
        return "admission"
    if not started <= finished < deadline:
        return "execution"
    return "reply"


def _parent_watch():
    parent = mp.parent_process()
    parent.join()
    os._exit(1)


def _worker(pipe, factory, args, parent_pid):
    if sys.platform == "linux":
        if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid() != parent_pid:
            os._exit(1)
    Thread(target=_parent_watch, daemon=True).start()
    factory_args, progress = args
    adapter = factory(*factory_args)
    try:
        pipe.send_bytes(mp.reduction.ForkingPickler.dumps((READY_TOKEN, "ready", os.getpid())))
        while True:
            token, operation, params = mp.reduction.ForkingPickler.loads(pipe.recv_bytes(MAX_REQUEST))
            started = _clock_ns()
            progress[0], progress[1] = token, started
            try:
                if operation == "connect":
                    adapter.connect()
                    result = adapter.account, adapter.instrument
                elif operation == "pages":
                    low, high, max_calls = params
                    # Data-path durations stay on the collector clock (ReadClock), not the deadline clock.
                    result = adapter.pages(low, high, max_calls=max_calls, timer_ns=monotonic_ns)
                elif operation == "native":
                    result = adapter.native_bid_m1(*params)
                elif operation == "close":
                    adapter.close()
                    return
                else:
                    return
                reply = token, "ok", result
            except ClockAnomaly as error:
                reply = token, "clock", str(error)
            except AdapterError as error:
                reply = token, "adapter", str(error)
            finished = progress[2] = _clock_ns()
            frame = mp.reduction.ForkingPickler.dumps(reply)
            if len(frame) + TIMING_FRAME.size > MAX_REPLY:
                frame = mp.reduction.ForkingPickler.dumps((token, "adapter", "SDK_REPLY_LIMIT"))
            serialized = progress[3] = _clock_ns()
            pipe.send_bytes(bytes(frame) + TIMING_FRAME.pack(started, finished, serialized))
    except (EOFError, OSError):
        pass
    finally:
        pipe.close()



def _windows_job(process):
    """Arrange kernel cleanup even when the SDK holds the child GIL."""
    from ctypes import wintypes

    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("process_time", ctypes.c_longlong), ("job_time", ctypes.c_longlong),
            ("flags", wintypes.DWORD), ("min_working_set", ctypes.c_size_t),
            ("max_working_set", ctypes.c_size_t), ("active_processes", wintypes.DWORD),
            ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
            ("scheduling", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [("basic", BasicLimits), ("io", ctypes.c_ulonglong * 6),
                    ("memory", ctypes.c_size_t * 4)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.CreateJobObjectW(None, None)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    limits = ExtendedLimits()
    limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (kernel.SetInformationJobObject(handle, 9, ctypes.byref(limits), ctypes.sizeof(limits))
            and kernel.AssignProcessToJobObject(handle, process.sentinel)):
        code = ctypes.get_last_error()
        kernel.CloseHandle(handle)
        raise ctypes.WinError(code)
    return lambda: kernel.CloseHandle(handle)


class SDKWorker:
    """One outstanding request per spawn generation, with external deadlines."""

    def __init__(self, stop, factory, *args, timer=monotonic):
        self.stop, self.factory, self.args = stop, factory, args
        self.process = self.pipe = self.reader = None
        self.token = self.restarts = self.timeouts = 0
        self.timer = timer
        self.failure_times = deque()
        self.generations = 0
        self.retry_at = 0.0
        self.failure_counts = Counter()
        self.delivery = None
        self.progress = None
        self.close_job = None
        self.timeout_phases = Counter()
        self.startup_ns = None
        self.generation_requests = 0

    @property
    def failures(self):
        cutoff = self.timer() - RESTART_WINDOW
        while self.failure_times and self.failure_times[0] <= cutoff:
            self.failure_times.popleft()
        return len(self.failure_times)

    def _start(self):
        if self.failures >= RESTART_LIMIT:
            raise AdapterError("SDK_RESTART_EXHAUSTED")
        if self.timer() < self.retry_at:
            raise AdapterError("SDK_RESTART_BACKOFF")
        # P1-01: the startup deadline is absolute and fixed *before* spawn, so
        # process creation, Job Object assignment, child import, factory
        # construction and the READY frame are all charged to one budget.
        began = _clock_ns()
        deadline = began + int(STARTUP_TIMEOUT * 1e9)
        ctx = mp.get_context("spawn")
        pipe, remote = ctx.Pipe()
        self.progress = ctx.RawArray("Q", 4)
        process = ctx.Process(target=_worker,
                              args=(remote, self.factory, (self.args, self.progress), os.getpid()), daemon=True)
        try:
            process.start()
        except (OSError, RuntimeError):
            pipe.close()
            self._failed("SDK_SPAWN_FAILED")
        finally:
            remote.close()
        self.process, self.pipe = process, pipe
        if sys.platform == "win32":
            try:
                self.close_job = _windows_job(process)
            except OSError:
                self._failed("SDK_WINDOWS_JOB_UNAVAILABLE")
        if self.generations:
            self.restarts += 1
        self.generations += 1
        self.generation_requests = 0
        reason = self._await_ready(pipe, process, deadline)
        if reason is not None:
            LOG.debug("sdk_startup outcome=%s elapsed_ns=%s budget_ns=%s",
                      reason, _clock_ns() - began, int(STARTUP_TIMEOUT * 1e9))
            # The generation is reaped without any dispatch (token unchanged).
            self._failed(reason)
        self.startup_ns = _clock_ns() - began
        LOG.debug("sdk_startup outcome=READY elapsed_ns=%s budget_ns=%s",
                  self.startup_ns, int(STARTUP_TIMEOUT * 1e9))

    def _await_ready(self, pipe, process, deadline=None):
        """Wait for the child's READY frame within the absolute startup deadline.

        The frame is read on a helper thread so that a stalled or partial frame
        cannot hold the parent past the deadline (``poll`` only reports that
        *some* bytes arrived). A READY is accepted only if, after it was
        decoded, ``stop`` is clear and ``now < deadline``: a READY observed at
        or after the deadline is a startup timeout, never a success (P1-01).
        """
        if deadline is None:
            deadline = _clock_ns() + int(STARTUP_TIMEOUT * 1e9)
        result = Queue(maxsize=1)

        def receive():
            try:
                result.put(mp.reduction.ForkingPickler.loads(pipe.recv_bytes(MAX_REQUEST)))
            except BaseException:
                result.put(None)

        # Registered as the generation's reader so ``close`` joins it (bounded).
        self.reader = Thread(target=receive, daemon=True)
        self.reader.start()
        reply = None
        while True:
            if self.stop.is_set():
                return "SDK_STOPPING"
            remaining = (deadline - _clock_ns()) / 1e9
            if remaining <= 0:
                return "SDK_STARTUP_TIMEOUT"
            try:
                reply = result.get(timeout=min(remaining, 0.05))
            except Empty:
                continue
            break
        # Re-check after the (possibly slow) receive and decode.
        if self.stop.is_set():
            return "SDK_STOPPING"
        if _clock_ns() >= deadline:
            return "SDK_STARTUP_TIMEOUT"
        if (type(reply) is tuple and len(reply) == 3 and type(reply[0]) is int
                and reply[0] == READY_TOKEN and reply[1] == "ready"
                and type(reply[2]) is int and reply[2] == process.pid):
            self.reader.join()
            self.reader = None
            return None
        return "SDK_STARTUP_FAILED"

    def _receive(self, pipe, result):
        try:
            frame = pipe.recv_bytes(MAX_REPLY)
            reply = mp.reduction.ForkingPickler.loads(frame)
            self.delivery = TIMING_FRAME.unpack(frame[-TIMING_FRAME.size:]), _clock_ns()
            result.put(reply)
        except Exception:
            result.put(None)

    def request(self, operation, *params, timeout):
        if self.stop.is_set():
            raise AdapterError("SDK_STOPPING")
        if self.process is None:
            # Startup has its own budget; the operation deadline starts after READY.
            self._start()
        dispatched = _clock_ns()
        deadline = dispatched + int(timeout * 1e9)
        self.token += 1
        payload = mp.reduction.ForkingPickler.dumps((self.token, operation, params))
        if len(payload) > MAX_REQUEST:
            raise ValueError("SDK request exceeds protocol limit")
        result = Queue(maxsize=1)
        try:
            self.delivery = None
            self.progress[:] = (0, 0, 0, 0)
            # DC-IQA-01 (Paket B, 16 Des): the request goes on the wire from the
            # calling thread, *before* the reply reader exists. Creating and
            # scheduling a new thread (and the GIL hand-off to it) used to sit
            # between ``dispatched`` and the child's first byte, inside the
            # deadline; under CPU contention that hop alone cost 3-9 ms on Linux.
            # The send cannot block: one outstanding request per generation and
            # a frame <= MAX_REQUEST fit in the smallest pipe buffer
            # (multiprocessing BUFSIZE 8192 on Windows); a dead child raises
            # OSError/EOFError -> SDK_INTERRUPTED_IPC. The deadline is unchanged.
            self.pipe.send_bytes(payload)
            self.generation_requests += 1
            self.reader = Thread(target=self._receive, args=(self.pipe, result), daemon=True)
            self.reader.start()
            while not self.stop.is_set() and (remaining := (deadline - _clock_ns()) / 1e9) > 0:
                try:
                    reply = result.get(timeout=min(remaining, 0.05))
                except Empty:
                    continue
                if _clock_ns() >= deadline:
                    break
                if (type(reply) is not tuple or len(reply) != 3 or type(reply[0]) is not int
                        or type(reply[1]) is not str or reply[1] not in ("ok", "clock", "adapter")):
                    self._failed("SDK_INTERRUPTED_IPC")
                if reply[0] != self.token:
                    self._failed("SDK_STALE_REPLY")
                _, status, value = reply
                self.reader.join()
                self.reader = None
                consumed = _clock_ns()
                if self.delivery is not None:
                    (started, finished, serialized), delivered = self.delivery
                    if dispatched <= started <= finished <= serialized <= delivered <= consumed:
                        LOG.debug("sdk_latency operation=%s recovery=%s dispatch_ns=%s execution_ns=%s "
                                  "serialization_ns=%s ipc_ns=%s scheduling_ns=%s total_ns=%s",
                                  operation, operation == "pages" and params[2] == 4,
                                  started - dispatched, finished - started, serialized - finished,
                                  delivered - serialized, consumed - delivered, consumed - dispatched)
                if status != "ok" and (type(value) is not str or not 0 < len(value) <= 256):
                    self._failed("SDK_INTERRUPTED_IPC")
                if status == "clock":
                    if value not in ("CLOCK_REGRESSION", "CLOCK_MONOTONIC_REGRESSION", "CLOCK_SKEW", "CLOCK_INVALID_WALL"):
                        self._failed("SDK_INTERRUPTED_IPC")
                    # Child claims are diagnostic input. The collector samples its
                    # own clocks before deciding whether to latch durable trust.
                    self._failed("SDK_INVALID_PAYLOAD")
                if status == "adapter":
                    if operation == "connect" or value.startswith("MT5_"):
                        self._failed(value)
                    raise AdapterError(value)
                return value
        except (EOFError, OSError):
            self._failed("SDK_INTERRUPTED_IPC")
        if not self.stop.is_set():
            token, started, finished, serialized = progress = tuple(self.progress[:])
            phase = timeout_phase(self.token, progress, dispatched, deadline)
            self.timeout_phases[phase] += 1
            # ``generation``/``request`` locate the timeout inside its spawn
            # generation: 4 of 6 native failures on 15 Dec hit the first
            # recovery of a fresh worker. ``worker_started_ns`` is the
            # admission time; phase=execution only says the child had begun.
            LOG.debug("sdk_deadline operation=%s recovery=%s phase=%s deadline_ns=%s elapsed_ns=%s "
                      "worker_started_ns=%s worker_finished_ns=%s worker_serialized_ns=%s "
                      "generation=%s request=%s",
                      operation, operation == "pages" and params[2] == 4, phase, int(timeout * 1e9),
                      _clock_ns() - dispatched,
                      started - dispatched if token == self.token and started >= dispatched else None,
                      finished - dispatched if token == self.token and finished >= dispatched else None,
                      serialized - dispatched if token == self.token and serialized >= dispatched else None,
                      self.generations, self.generation_requests)
        self._failed("SDK_STOPPING" if self.stop.is_set() else "SDK_TIMEOUT")

    def _failed(self, reason):
        if reason != "SDK_STOPPING":
            self.failure_counts[reason] += 1
            self.failure_times.append(self.timer())
            self.retry_at = self.timer() + min(30, 2 ** (self.failures - 1))
            self.timeouts += reason == "SDK_TIMEOUT"
        self.close(graceful=False)
        raise AdapterError(reason)

    def close(self, *, graceful=True):
        if self.process is None:
            return
        if graceful and self.reader is None and self.process.is_alive() and self.token:
            try:
                self.pipe.send_bytes(mp.reduction.ForkingPickler.dumps((self.token, "close", ())))
            except (OSError, EOFError):
                pass
            self.process.join(CLOSE_GRACE)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(TERMINATE_WAIT)
        if self.process.is_alive():
            self.process.kill()
            self.process.join(KILL_WAIT)
        if self.process.is_alive():
            raise RuntimeError("SDK worker failed to terminate")
        if self.reader is not None:
            self.reader.join(READER_WAIT)
            self.reader = None
        self.pipe.close()
        if self.close_job is not None:
            self.close_job()
            self.close_job = None
        self.process.close()
        self.process = self.pipe = None


def _valid_pages(pages, low, high, max_calls, before, after, elapsed):
    if type(pages) is not tuple or not 0 < len(pages) <= max_calls:
        return False
    cursor = low
    previous_receipt = before
    read_elapsed = 0
    for page in pages:
        if (type(page) is not Page
                or any(type(number) is not int for number in
                       (page.start_ms, page.end_ms, page.retrieved_ms, page.retrieval_ns))
                or page.start_ms != cursor or not cursor < page.end_ms <= high
                or page.end_ms % 1000 or not max(page.end_ms, previous_receipt) <= page.retrieved_ms <= after
                or not 0 <= page.retrieval_ns <= elapsed
                or type(page.ticks) is not tuple or len(page.ticks) > 2048):
            return False
        previous_receipt = page.retrieved_ms
        read_elapsed += page.retrieval_ns
        count = 0
        previous_tick = None
        for item in page.ticks:
            if type(item) is not tuple or len(item) != 2:
                return False
            tick, multiplicity = item
            if (type(tick) is not Tick or type(multiplicity) is not int or not 0 < multiplicity <= 2048
                    or any(type(number) is not int for number in (tick.event_ms, tick.volume, tick.flags))
                    or not page.start_ms <= tick.event_ms < page.end_ms
                    or tick.event_ms > page.retrieved_ms or min(tick.volume, tick.flags) < 0
                    or any(type(number) not in (float, int) or not -math.inf < number < math.inf
                           for number in (tick.bid, tick.ask, tick.last, tick.volume_real))
                    or not 0 < tick.bid <= tick.ask or tick.volume_real < 0
                    or (previous_tick is not None and tick <= previous_tick)):
                return False
            previous_tick = tick
            count += multiplicity
        if count > 2048:
            return False
        cursor = page.end_ms
    return cursor == high and read_elapsed <= elapsed


class SupervisedBatchAdapter:
    def __init__(self, symbol, environment, poll_seconds, stop, *, factory=MT5TickBatchAdapter):
        from .feed import Source
        self.source = Source("MT5", symbol, environment, 1000, "SNAPSHOT")
        self.poll_seconds = poll_seconds
        self.worker = SDKWorker(stop, factory, symbol, environment)
        self.api = self.account = self.instrument = None
        self.capture_timeout = min(FOREGROUND_TIMEOUT, poll_seconds)

    @staticmethod
    def clock():
        return datetime.now(timezone.utc)

    def connect(self):
        result = self.worker.request("connect", timeout=10)
        if (type(result) is not tuple or len(result) != 2
                or type(result[0]) is not tuple or len(result[0]) != 2
                or type(result[0][0]) is not int or result[0][0] <= 0
                or type(result[0][1]) is not str or not 0 < len(result[0][1]) <= 256
                or not is_dataclass(result[1]) or isinstance(result[1], type)
                or getattr(result[1], "symbol", None) != self.source.symbol
                or type(getattr(result[1], "tick_size", None)) not in (int, float)
                or not 0 < result[1].tick_size < math.inf):
            self.worker._failed("SDK_INVALID_PAYLOAD")
        self.account, self.instrument = result
        self.api = True

    def pages(self, low, high, *, timer_ns, read_clock, recovery_timeout=None):
        before, began = read_clock.sample()
        recovery = recovery_timeout is not None
        max_calls = 4 if recovery else 32
        pages = self.worker.request("pages", low, high, max_calls,
                                    timeout=recovery_timeout if recovery else self.capture_timeout)
        after, finished = read_clock.sample()
        if not _valid_pages(pages, low, high, max_calls, before, after, finished - began):
            self.worker._failed("SDK_INVALID_PAYLOAD")
        return pages

    def native_bid_m1(self, start_ms, *, timeout=1):
        result = self.worker.request("native", start_ms, timeout=timeout)
        if type(result) is tuple and len(result) == 2:
            status, bars = result
            if status in ("MISSING", "INCOMPARABLE") and bars is None:
                return result
            if (status == "COMPARABLE" and type(bars) is tuple and len(bars) == 4
                    and all(type(price) in (int, float) and 0 < price < math.inf for price in bars)
                    and bars[2] <= min(bars[0], bars[3]) <= max(bars[0], bars[3]) <= bars[1]):
                return result
        self.worker._failed("SDK_INVALID_PAYLOAD")

    def close(self):
        self.api = None
        self.worker.close()
