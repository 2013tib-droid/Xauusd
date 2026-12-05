"""IQA-W: SDK worker lifecycle with real spawned processes (Linux synthetic).

These probes exercise the POSIX code path only. They say nothing about the
Windows Job Object path, which is unreachable on Linux.
"""

import os
from pathlib import Path
import signal
import subprocess
import sys
import textwrap
from threading import Event, Timer
from time import monotonic, sleep

import pytest

from iqa_workers import BlockingSDK, pid_alive
from xauusd.realtime.adapters import AdapterError
from xauusd.realtime.market_data.sdk_worker import RESTART_LIMIT, SDKWorker

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux process-model probes")
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def worker(stop=None, descendant=None, timer=None):
    kwargs = {} if timer is None else {"timer": timer}
    return SDKWorker(stop or Event(), BlockingSDK, "XAUUSD", "DEMO LIVE", descendant, **kwargs)


def wait_gone(pid, seconds=3.0):
    end = monotonic() + seconds
    while monotonic() < end:
        if not pid_alive(pid):
            return True
        sleep(.02)
    return False


def test_blocked_sdk_call_is_bounded_and_child_is_reaped():
    w = worker()
    try:
        w.request("connect", timeout=10)
        pid = w.process.pid
        began = monotonic()
        with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
            w.request("pages", 0, 1000, 32, timeout=.3)
        elapsed = monotonic() - began
        # 0.3 s deadline + terminate/kill joins (<= 0.8 s by construction) + slack.
        assert elapsed < 1.5, elapsed
        assert w.process is None and wait_gone(pid)
        assert w.timeouts == 1 and w.failure_counts["SDK_TIMEOUT"] == 1
    finally:
        w.close(graceful=False)


def test_replacement_generations_and_restart_exhaustion():
    now = [1000.0]
    w = worker(timer=lambda: now[0])
    pids = []
    try:
        for _ in range(RESTART_LIMIT):
            w.retry_at = 0  # skip backoff; exhaustion is counted in the 60 s window
            w.request("connect", timeout=10)
            pids.append(w.process.pid)
            with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
                w.request("pages", 0, 1000, 32, timeout=.2)
        assert len(set(pids)) == RESTART_LIMIT and all(wait_gone(p) for p in pids)
        w.retry_at = 0
        with pytest.raises(AdapterError, match="SDK_RESTART_EXHAUSTED"):
            w.request("connect", timeout=10)
        assert w.process is None
        now[0] += 60.001  # rolling window expires
        w.retry_at = 0
        w.request("connect", timeout=10)
        assert w.process is not None and w.restarts == RESTART_LIMIT
    finally:
        w.close(graceful=False)


def test_stop_during_blocked_call_returns_promptly():
    stop = Event()
    w = worker(stop)
    try:
        w.request("connect", timeout=10)
        pid = w.process.pid
        Timer(.2, stop.set).start()
        began = monotonic()
        with pytest.raises(AdapterError, match="SDK_STOPPING"):
            w.request("pages", 0, 1000, 32, timeout=30)
        assert monotonic() - began < 1.5
        assert w.process is None and wait_gone(pid)
        assert w.failure_counts == {}  # stopping is not booked as an SDK failure
    finally:
        w.close(graceful=False)


def test_linux_descendants_survive_worker_kill(tmp_path):
    """Characterization: on Linux nothing contains grandchildren of the worker.

    PR_SET_PDEATHSIG covers the direct child only. Descendant cleanup on the
    target platform depends entirely on the Windows Job Object, which this
    container cannot exercise.
    """
    marker = tmp_path / "grandchild.pid"
    w = worker(descendant=str(marker))
    grandchild = None
    try:
        w.request("connect", timeout=10)
        grandchild = int(marker.read_text())
        with pytest.raises(AdapterError, match="SDK_TIMEOUT"):
            w.request("pages", 0, 1000, 32, timeout=.2)
        sleep(.3)
        assert pid_alive(grandchild), "unexpected: Linux killed the grandchild"
    finally:
        w.close(graceful=False)
        if grandchild:
            try:
                os.kill(grandchild, signal.SIGKILL)
            except ProcessLookupError:
                pass


PARENT = textwrap.dedent("""
    import os, sys
    from threading import Event
    sys.path[:0] = [{here!r}, {repo!r}]
    from iqa_workers import BlockingSDK
    from xauusd.realtime.market_data.sdk_worker import SDKWorker
    if __name__ == "__main__":
        w = SDKWorker(Event(), BlockingSDK, "XAUUSD", "DEMO LIVE", None)
        w.request("connect", timeout=10)
        print(w.process.pid, flush=True)
        os.kill(os.getpid(), 9)
""")


def test_supervisor_sigkill_takes_worker_down(tmp_path):
    script = tmp_path / "parent.py"
    script.write_text(PARENT.format(here=str(HERE), repo=str(REPO)))
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=60)
    assert result.returncode == -signal.SIGKILL, result.stderr
    child = int(result.stdout.split()[0])
    assert wait_gone(child, 5.0), "worker outlived a SIGKILLed supervisor"
