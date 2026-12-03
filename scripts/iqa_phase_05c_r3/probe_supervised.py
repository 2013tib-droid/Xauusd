"""Independent R3 probes of the production (supervised) collect path."""
import json, sqlite3, sys, time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from threading import Event, Timer
from time import monotonic_ns
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
from xauusd.realtime.market_data import tick_journal as storage
from xauusd.realtime.market_data.batch import Page
from xauusd.realtime.market_data.sdk_worker import SupervisedBatchAdapter
from xauusd.realtime.market_data.tick_capture import collect
from synthsdk import SynthSDK, now_ms
SEC = 1000

def run(path, env, seconds, *, ref_offset_ms=0, host_offset_ms=0, step_at=None, step_ms=0):
    stop = Event()
    adapter = SupervisedBatchAdapter(env, "DEMO LIVE", 1.0, stop, factory=SynthSDK)
    t0 = time.monotonic()
    def clock():
        off = host_offset_ms + (step_ms if step_at is not None and time.monotonic() - t0 > step_at else 0)
        return datetime.now(timezone.utc) + timedelta(milliseconds=off)
    adapter.clock = clock
    measured = monotonic_ns()
    reference = now_ms() + ref_offset_ms
    timer = Timer(seconds, stop.set); timer.start()
    began = time.monotonic()
    try:
        result = collect(adapter, path, stop, clock_attestation=(reference, measured, {"source": "probe", "reference_ms": reference}))
    finally:
        timer.cancel(); stop.set()
    return result, round(time.monotonic() - began, 1), adapter.worker.failures, adapter.worker.restarts

def state(path):
    with closing(sqlite3.connect(path)) as db:
        st = db.execute("SELECT cursor_ms, accepted_ms FROM state").fetchone()
        trust = db.execute("SELECT status FROM clock_trust").fetchone()
        kinds = db.execute("SELECT kind, count(*) FROM inputs GROUP BY kind").fetchall()
        faults = [json.loads(p)["reason"] for (p,) in db.execute("SELECT payload FROM inputs WHERE kind='FAULT'")]
        cov = db.execute("SELECT recovery_status, count(*), sum(attempts) FROM coverage_intervals GROUP BY 1").fetchall()
    return dict(cursor=st[0], accepted=st[1], trust=trust and trust[0], kinds=kinds, faults=faults, coverage=cov)


if __name__ == "__main__":
    import tempfile, pathlib
    d = pathlib.Path(tempfile.mkdtemp(dir=sys.argv[3]))
    case = sys.argv[4]
    p = d / "j.db"
    if case == "attest_ok":
        print(run(p, "NORMAL", 4)); print(state(p))
    elif case == "attest_off5s":
        print(run(p, "NORMAL", 4, ref_offset_ms=-5000)); print(state(p))
    elif case == "fwdstep_restart":
        print("run1", run(p, "NORMAL", 6, step_at=3, step_ms=3_600_000)); s1 = state(p); print(s1)
        print("run2 host+1h, true ref", run(p, "NORMAL", 3, host_offset_ms=3_600_000)); print(state(p))
        print("run3 host+1h, ref=host", run(p, "NORMAL", 3, host_offset_ms=3_600_000, ref_offset_ms=3_600_000)); print(state(p))
        print("run4 host fixed, true ref", run(p, "NORMAL", 4)); s4 = state(p); print(s4)
    elif case == "budget":
        # seed old due recovery intervals so every poll attempts recovery
        origin = (now_ms() // 60000 - 10) * 60000
        from synthsdk import Instrument
        from dataclasses import asdict
        b = ["DEMO LIVE", 42, "synthetic", asdict(Instrument())]
        with closing(storage.TickJournal(p, b, origin)) as j:
            c = origin
            while c + 1000 < now_ms() - 120_000:
                j.ingest((Page(c, c + 1000, c + 2000, 0, ()),), c + 2000, j.checkpoint()); c += 1000
            j.ingest((Page(c, (now_ms()//1000 - 5) * 1000, now_ms() - 3000, 0, ()),), now_ms() - 3000, j.checkpoint())
        print(run(p, "SLOWREC:300", 120)); print(state(p))
