"""Diagnostik terisolasi latensi worker SDK (sintetis, tanpa MT5).

Tidak mengubah kode repo, timeout, atau assertion. Memakai SDKWorker apa adanya
dari worktree W-NAT (PYTHONPATH), dengan SDK sintetis yang meniru LatencySDK di
tests/realtime/test_phase_05c_r3_iqa_delta.py. Jam acuan: perf_counter (QPC).
"""
import json
import os
import statistics
import subprocess
import sys
import time
from threading import Event

N_INTERP = 5
N_SPAWN = 12
N_IPC = 200
N_RECOVERY_LOOSE = 200
N_RECOVERY_REAL = 150
LATENCY = 0.13
REAL_TIMEOUT = 0.15
TICK = 0.015625


class DiagSDK:
    def __init__(self, *args):
        self.account = (42, "diag")
        self.instrument = ("XAUUSD", 0.01)

    def connect(self):
        pass

    def pages(self, low, high, *, max_calls, timer_ns):
        t0 = time.perf_counter_ns()
        if max_calls == 4:
            time.sleep(LATENCY)
        return ("child_exec_ns", time.perf_counter_ns() - t0)

    def close(self):
        pass


def dist(xs):
    xs = sorted(xs)
    if not xs:
        return None
    q = lambda p: xs[min(len(xs) - 1, int(p * (len(xs) - 1) + 0.5))]
    return {"n": len(xs), "min": round(xs[0], 4), "p50": round(q(.5), 4), "p90": round(q(.9), 4),
            "p99": round(q(.99), 4), "max": round(xs[-1], 4), "mean": round(statistics.fmean(xs), 4)}


def ms(ns):
    return ns / 1e6


def main():
    from xauusd.realtime.market_data import sdk_worker
    from xauusd.realtime.market_data.sdk_worker import SDKWorker
    from xauusd.realtime.adapters import AdapterError
    py = sys.executable
    out = {"python": sys.version, "monotonic": str(time.get_clock_info("monotonic")),
           "RECOVERY_TIMEOUT": sdk_worker.RECOVERY_TIMEOUT, "latency_injected_s": LATENCY}

    # A. Interpreter dan import (proses baru, tanpa multiprocessing)
    bare, imp = [], []
    for _ in range(N_INTERP):
        t = time.perf_counter_ns(); subprocess.run([py, "-c", "pass"], check=True); bare.append(ms(time.perf_counter_ns() - t))
        t = time.perf_counter_ns(); subprocess.run([py, "-c", "import xauusd.realtime.market_data.sdk_worker"], check=True)
        imp.append(ms(time.perf_counter_ns() - t))
    out["A_interpreter_ms"] = dist(bare)
    out["A_interpreter_plus_import_ms"] = dist(imp)

    stop = Event()

    # B. Spawn, connect dingin, connect hangat, shutdown
    start_ms, cold_ms, warm_ms, close_graceful_ms, close_kill_ms = [], [], [], [], []
    for i in range(N_SPAWN):
        w = SDKWorker(stop, DiagSDK, "XAUUSD", "DEMO LIVE")
        t = time.perf_counter_ns(); w._start(); start_ms.append(ms(time.perf_counter_ns() - t))
        t = time.perf_counter_ns(); w.request("connect", timeout=30); cold_ms.append(ms(time.perf_counter_ns() - t))
        t = time.perf_counter_ns(); w.request("connect", timeout=30); warm_ms.append(ms(time.perf_counter_ns() - t))
        t = time.perf_counter_ns(); w.close(graceful=bool(i % 2))
        (close_graceful_ms if i % 2 else close_kill_ms).append(ms(time.perf_counter_ns() - t))
    out["B_process_start_ms"] = dist(start_ms)
    out["B_first_connect_after_start_ms"] = dist(cold_ms)
    out["B_spawn_plus_connect_ms"] = dist([a + b for a, b in zip(start_ms, cold_ms)])
    out["B_warm_connect_ms"] = dist(warm_ms)
    out["B_close_graceful_ms"] = dist(close_graceful_ms)
    out["B_close_terminate_ms"] = dist(close_kill_ms)

    # C. IPC hangat tanpa latensi baca (pages max_calls=32)
    w = SDKWorker(stop, DiagSDK, "XAUUSD", "DEMO LIVE")
    w.request("connect", timeout=30)
    ipc = []
    for _ in range(N_IPC):
        t = time.perf_counter_ns(); r = w.request("pages", 0, 1000, 32, timeout=5)
        ipc.append(ms(time.perf_counter_ns() - t - r[1]))
    out["C_ipc_roundtrip_overhead_ms"] = dist(ipc)

    # D. Recovery dengan batas longgar 5 dtk: distribusi waktu nyata vs pengukuran GetTickCount64
    total, child, over, mono = [], [], [], []
    for _ in range(N_RECOVERY_LOOSE):
        m0 = time.monotonic_ns(); t = time.perf_counter_ns()
        r = w.request("pages", 0, 1000, 4, timeout=5)
        e = time.perf_counter_ns() - t; m = time.monotonic_ns() - m0
        total.append(ms(e)); child.append(ms(r[1])); over.append(ms(e - r[1])); mono.append(ms(m))
    w.close()
    out["D_recovery_true_elapsed_ms"] = dist(total)
    out["D_child_sleep_actual_ms"] = dist(child)
    out["D_overhead_outside_sleep_ms"] = dist(over)
    out["D_monotonic_measured_ms_values"] = {str(round(k, 3)): mono.count(k) for k in sorted(set(mono))}
    # Peluang timeout per panggilan bila diperiksa dengan jam bertick 15,625 ms (fase seragam)
    def p_timeout(e_s):
        k = int(e_s // TICK)
        if k * TICK >= REAL_TIMEOUT:
            return 1.0
        if (k + 1) * TICK >= REAL_TIMEOUT:
            return (e_s - k * TICK) / TICK
        return 0.0
    probs = [p_timeout(x / 1000) for x in total]
    p_mean = statistics.fmean(probs)
    out["D_model_p_timeout_tick_clock"] = round(p_mean, 4)
    out["D_model_p_timeout_exact_clock"] = round(sum(x / 1000 >= REAL_TIMEOUT for x in total) / len(total), 4)
    out["D_model_p_at_least_one_timeout_in_8_76_recoveries"] = {
        n: round(1 - (1 - p_mean) ** n, 3) for n in (8, 40, 76)}
    out["D_true_elapsed_over_140_625ms"] = sum(x > 140.625 for x in total)

    # E. Recovery dengan batas asli 0,15 dtk (worker baru setelah tiap timeout)
    ok = timeouts = 0
    elapsed_ok, elapsed_to, restart_ms = [], [], []
    w = SDKWorker(stop, DiagSDK, "XAUUSD", "DEMO LIVE"); w.request("connect", timeout=30)
    for _ in range(N_RECOVERY_REAL):
        t = time.perf_counter_ns()
        try:
            w.request("pages", 0, 1000, 4, timeout=REAL_TIMEOUT)
            ok += 1; elapsed_ok.append(ms(time.perf_counter_ns() - t))
        except AdapterError as err:
            elapsed_to.append(ms(time.perf_counter_ns() - t))
            timeouts += str(err) == "SDK_TIMEOUT"
            r0 = time.perf_counter_ns()
            w = SDKWorker(stop, DiagSDK, "XAUUSD", "DEMO LIVE"); w.request("connect", timeout=30)
            restart_ms.append(ms(time.perf_counter_ns() - r0))
    w.close()
    out["E_real_deadline"] = {"calls": N_RECOVERY_REAL, "ok": ok, "sdk_timeout": timeouts,
                              "rate": round(timeouts / N_RECOVERY_REAL, 4)}
    out["E_true_elapsed_ok_ms"] = dist(elapsed_ok)
    out["E_true_elapsed_at_timeout_ms"] = dist(elapsed_to)
    out["E_restart_spawn_connect_ms"] = dist(restart_ms)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
