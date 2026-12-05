"""IQA storage-growth probe: N nominal 1 Hz polls through the operational loop.

Usage: python qa/phase_05c_r5_1_iqa/measure_storage.py <journal outside git> [polls]
Synthetic density: 4 ticks per second. No broker or network access.
"""
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1])]

from iqa_harness import Clock, Feed, Stop, attestation, rows  # noqa: E402
from xauusd.realtime.market_data import tick_capture as capture  # noqa: E402
from xauusd.realtime.market_data.storage_limits import journal_sizes  # noqa: E402

path, polls = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1800
clock = Clock(1_900_000_000_000 + 7000)
stop = Stop(clock, polls)
feed = Feed(clock, stop)
began = time.monotonic()
result = capture.collect_synthetic(feed, path, stop, timer_ns=clock.timer, clock_attestation=attestation(clock))
db, wal, shm = journal_sizes(path)
ticks = rows(path, "SELECT count(*) FROM ticks")[0][0]
print(json.dumps(dict(
    polls=polls, result=result, real_seconds=round(time.monotonic() - began, 2),
    batches=rows(path, "SELECT count(*) FROM inputs WHERE kind='BATCH'")[0][0], ticks=ticks,
    db_bytes=db, wal_bytes=wal, shm_bytes=shm, bytes_per_poll=round(db / polls),
    bytes_per_tick=round(db / max(ticks, 1), 1), projected_mib_per_24h=round(db / polls * 86400 / 2**20, 1),
    faults=[r[0] for r in rows(path, "SELECT json_extract(payload,'$.reason') FROM inputs WHERE kind='FAULT'")],
)))
