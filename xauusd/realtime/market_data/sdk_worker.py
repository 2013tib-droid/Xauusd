"""Process boundary for synchronous, read-only MT5 operations."""

from datetime import datetime, timezone
import ctypes
import multiprocessing as mp
import os
from queue import Empty, Queue
import signal
import sys
from threading import Thread
from time import monotonic, monotonic_ns

from ..adapters import AdapterError
from .batch import ClockAnomaly, MT5TickBatchAdapter


MAX_REPLY = 8 * 1024 * 1024
MAX_REQUEST = 4096
RESTART_LIMIT = 4
HEALTHY_SECONDS = 30
RECOVERY_CALLS = 4
RECOVERY_FRACTION = 0.6


def _parent_watch():
    parent = mp.parent_process()
    parent.join()
    os._exit(1)


def _worker(pipe, factory, args, parent_pid):
    if sys.platform == "linux":
        if ctypes.CDLL(None).prctl(1, signal.SIGKILL, 0, 0, 0) or os.getppid() != parent_pid:
            os._exit(1)
    Thread(target=_parent_watch, daemon=True).start()
    adapter = factory(*args)
    try:
        while True:
            token, operation, params = mp.reduction.ForkingPickler.loads(pipe.recv_bytes(MAX_REQUEST))
            try:
                if operation == "connect":
                    adapter.connect()
                    result = adapter.account, adapter.instrument
                elif operation == "pages":
                    low, high, max_calls = params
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
            frame = mp.reduction.ForkingPickler.dumps(reply)
            if len(frame) > MAX_REPLY:
                frame = mp.reduction.ForkingPickler.dumps((token, "adapter", "SDK_REPLY_LIMIT"))
            pipe.send_bytes(frame)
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

    def __init__(self, stop, factory, *args):
        self.stop, self.factory, self.args = stop, factory, args
        self.process = self.pipe = self.reader = None
        self.token = self.consecutive_failures = self.restarts = 0
        self.healthy_since = None
        self.retry_at = 0.0
        self.close_job = None

    def _start(self):
        if self.consecutive_failures >= RESTART_LIMIT:
            raise AdapterError("SDK_RESTART_EXHAUSTED")
        if monotonic() < self.retry_at:
            raise AdapterError("SDK_RESTART_BACKOFF")
        ctx = mp.get_context("spawn")
        pipe, remote = ctx.Pipe()
        process = ctx.Process(target=_worker, args=(remote, self.factory, self.args, os.getpid()), daemon=True)
        try:
            process.start()
        except BaseException:
            pipe.close()
            raise
        finally:
            remote.close()
        self.process, self.pipe = process, pipe
        if sys.platform == "win32":
            try:
                self.close_job = _windows_job(process)
            except OSError:
                self._failed("SDK_WINDOWS_JOB_UNAVAILABLE")
        if self.token:
            self.restarts += 1

    def _receive(self, pipe, result):
        try:
            result.put(mp.reduction.ForkingPickler.loads(pipe.recv_bytes(MAX_REPLY)))
        except Exception:
            result.put(None)

    def request(self, operation, *params, timeout):
        if self.stop.is_set():
            raise AdapterError("SDK_STOPPING")
        deadline = monotonic() + timeout
        if self.process is None:
            self._start()
        self.token += 1
        payload = mp.reduction.ForkingPickler.dumps((self.token, operation, params))
        if len(payload) > MAX_REQUEST:
            raise ValueError("SDK request exceeds protocol limit")
        result = Queue(maxsize=1)
        try:
            self.pipe.send_bytes(payload)
            self.reader = Thread(target=self._receive, args=(self.pipe, result), daemon=True)
            self.reader.start()
            while not self.stop.is_set() and (remaining := deadline - monotonic()) > 0:
                try:
                    reply = result.get(timeout=min(remaining, 0.05))
                except Empty:
                    continue
                if monotonic() >= deadline:
                    break
                if reply is None or reply[0] != self.token:
                    self._failed("SDK_INTERRUPTED_IPC" if reply is None else "SDK_STALE_REPLY")
                _, status, value = reply
                self.reader.join()
                self.reader = None
                if status == "clock":
                    raise ClockAnomaly(value)
                if status == "adapter":
                    if operation == "connect" or value.startswith("MT5_"):
                        self._failed(value)
                    raise AdapterError(value)
                return value
        except (EOFError, OSError):
            self._failed("SDK_INTERRUPTED_IPC")
        self._failed("SDK_STOPPING" if self.stop.is_set() else "SDK_TIMEOUT")

    def _failed(self, reason):
        if reason != "SDK_STOPPING":
            self.consecutive_failures += 1
            self.retry_at = monotonic() + 2 ** (self.consecutive_failures - 1)
        self.close(graceful=False)
        raise AdapterError(reason)

    def record_poll(self, *, committed, healthy):
        """Rearm only after sustained healthy polling with committed scans."""
        if not healthy:
            self.healthy_since = None
        elif committed and self.consecutive_failures:
            now = monotonic()
            if self.healthy_since is None:
                self.healthy_since = now
            elif now - self.healthy_since >= HEALTHY_SECONDS:
                self.consecutive_failures = 0
                self.retry_at = 0.0
                self.healthy_since = None

    def close(self, *, graceful=True):
        self.healthy_since = None
        if self.process is None:
            return
        if graceful and self.reader is None and self.process.is_alive() and self.token:
            try:
                self.pipe.send_bytes(mp.reduction.ForkingPickler.dumps((self.token, "close", ())))
            except (OSError, EOFError):
                pass
            self.process.join(0.05)
        if self.process.is_alive():
            self.process.terminate()
            self.process.join(0.25)
        if self.process.is_alive():
            self.process.kill()
            self.process.join(0.5)
        if self.process.is_alive():
            raise RuntimeError("SDK worker failed to terminate")
        if self.reader is not None:
            self.reader.join(0.25)
            self.reader = None
        self.pipe.close()
        if self.close_job is not None:
            self.close_job()
            self.close_job = None
        self.process.close()
        self.process = self.pipe = None


class SupervisedBatchAdapter:
    def __init__(self, symbol, environment, poll_seconds, stop, *, factory=MT5TickBatchAdapter):
        from .feed import Source
        self.source = Source("MT5", symbol, environment, 1000, "SNAPSHOT")
        self.poll_seconds = poll_seconds
        self.worker = SDKWorker(stop, factory, symbol, environment)
        self.api = self.account = self.instrument = None

    @staticmethod
    def clock():
        return datetime.now(timezone.utc)

    def connect(self):
        self.account, self.instrument = self.worker.request("connect", timeout=10)
        self.api = True

    def pages(self, low, high, *, timer_ns, read_clock, recovery_timeout=None):
        read_clock.sample()
        recovery = recovery_timeout is not None
        return self.worker.request("pages", low, high, 4 if recovery else 32,
                                   timeout=recovery_timeout if recovery else 10)

    def native_bid_m1(self, start_ms):
        return self.worker.request("native", start_ms, timeout=1)

    def close(self):
        self.api = None
        self.worker.close()
