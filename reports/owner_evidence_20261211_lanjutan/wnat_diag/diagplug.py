"""Plugin pytest pasif: mencatat waktu nyata (QPC) tiap SDKWorker.request dan jeda GC.

Tidak mengubah argumen, timeout, hasil, maupun exception. Overhead: dua panggilan
perf_counter_ns + satu append per request.
"""
import gc
import json
import os
import time

RECORDS = []
GC = []
_gc_start = {}


def _gc_cb(phase, info):
    if phase == "start":
        _gc_start["t"] = time.perf_counter_ns()
    elif "t" in _gc_start:
        GC.append((_gc_start.pop("t"), time.perf_counter_ns(), info.get("generation")))


def pytest_configure(config):
    from xauusd.realtime.market_data import sdk_worker
    original_request = sdk_worker.SDKWorker.request
    original_start = sdk_worker.SDKWorker._start

    def request(self, operation, *params, timeout):
        rec = {"op": operation, "max_calls": params[2] if operation == "pages" else None,
               "timeout": timeout, "spawn": self.process is None,
               "t0": time.perf_counter_ns(), "m0": time.monotonic_ns()}
        try:
            value = original_request(self, operation, *params, timeout=timeout)
            rec["outcome"] = "ok"
            return value
        except Exception as error:  # dicatat lalu dilempar ulang apa adanya
            rec["outcome"] = str(error)
            raise
        finally:
            rec["t1"], rec["m1"] = time.perf_counter_ns(), time.monotonic_ns()
            RECORDS.append(rec)

    def _start(self):
        t = time.perf_counter_ns()
        try:
            return original_start(self)
        finally:
            RECORDS.append({"op": "_start", "t0": t, "t1": time.perf_counter_ns()})

    original_receive = sdk_worker.SDKWorker._receive
    original_failed = sdk_worker.SDKWorker._failed
    original_close = sdk_worker.SDKWorker.close

    def _receive(self, pipe, result):
        # Hanya membungkus pipe.recv_bytes agar waktu tiba balasan tercatat;
        # isi frame dan alur _receive tidak berubah.
        class Timed:
            def recv_bytes(_, *a):
                frame = pipe.recv_bytes(*a)
                RECORDS.append({"op": "_reply_arrived", "t": time.perf_counter_ns()})
                return frame
        return original_receive(self, Timed(), result)

    def _failed(self, reason):
        RECORDS.append({"op": "_failed", "reason": reason, "t": time.perf_counter_ns()})
        return original_failed(self, reason)

    def close(self, *, graceful=True):
        t = time.perf_counter_ns()
        try:
            return original_close(self, graceful=graceful)
        finally:
            RECORDS.append({"op": "_close", "graceful": graceful, "t0": t, "t1": time.perf_counter_ns()})

    sdk_worker.SDKWorker.request = request
    sdk_worker.SDKWorker._start = _start
    sdk_worker.SDKWorker._receive = _receive
    sdk_worker.SDKWorker._failed = _failed
    sdk_worker.SDKWorker.close = close
    gc.callbacks.append(_gc_cb)


def pytest_sessionfinish(session, exitstatus):
    out = os.environ["DIAG_OUT"]
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"exitstatus": int(exitstatus), "records": RECORDS, "gc": GC}, fh)
