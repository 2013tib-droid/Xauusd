"""Measure fresh-spawn SDKWorker connect latency (diagnostic, no repo change)."""
import sys, time, os
sys.path.insert(0, os.path.join(os.getcwd(), "tests", "realtime")); sys.path.insert(0, os.getcwd())
from threading import Event
from xauusd.realtime.market_data import sdk_worker
from test_phase_05c_r3_reliability import SyntheticSDK

if __name__ == "__main__":
    n = int(sys.argv[1]); out = []
    for i in range(n):
        w = sdk_worker.SDKWorker(Event(), SyntheticSDK)
        t0 = time.perf_counter()
        try:
            w.request("connect", timeout=30)
            out.append(time.perf_counter() - t0)
        finally:
            w.close()
    out.sort()
    print(f"{sys.argv[2]} n={n} connect_after_spawn_s min={out[0]:.2f} p50={out[n//2]:.2f} max={out[-1]:.2f} all={[round(x,2) for x in out]}")
