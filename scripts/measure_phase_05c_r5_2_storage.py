"""Ukur byte journal per poll pada collector tick sintetis (tanpa broker, tanpa jaringan).

Contoh:
    python scripts/measure_phase_05c_r5_2_storage.py /tmp/j.sqlite3 --density 4 --polls 1800
    python scripts/measure_phase_05c_r5_2_storage.py /tmp/j.sqlite3 --profile iqa --density 4

Profil:
  iqa     tick beraturan tiap 1000/density ms dengan halaman satu detik, persis seperti
          probe auditor R5.1 (qa/phase_05c_r5_1_iqa/measure_storage.py) pada density 4.
  random  jumlah tick per detik ~ Poisson(density), offset milidetik acak, harga random
          walk dua desimal, spread acak; satu halaman per jendela seperti adapter MT5
          yang tidak jenuh. Deterministik terhadap --seed.

Semua angka SINTETIS di Linux. Densitas tick asli XAUUSD dari MT5 harus diukur sendiri.
"""

from argparse import ArgumentParser
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import random
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from xauusd.realtime.market_data import tick_capture as capture  # noqa: E402
from xauusd.realtime.market_data.batch import Page, Tick  # noqa: E402
from xauusd.realtime.market_data.sdk_worker import SDKWorker, SupervisedBatchAdapter  # noqa: E402
from xauusd.realtime.market_data.storage_limits import journal_sizes  # noqa: E402
from xauusd.realtime.market_data import tick_journal  # noqa: E402
from xauusd.realtime.market_data.tick_journal import replay_ticks  # noqa: E402

EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Spec:
    symbol: str = "XAUUSD"
    tick_size: float = 0.01


class Clock:
    def __init__(self, wall_ms):
        self.wall_ms, self.mono_ns = wall_ms, 5 * 10**12

    def wall(self):
        return EPOCH + timedelta(milliseconds=self.wall_ms)

    def timer(self):
        return self.mono_ns

    def advance(self, seconds):
        self.wall_ms += round(seconds * 1000)
        self.mono_ns += round(seconds * 1e9)


class Stop:
    def __init__(self, clock, polls):
        self.clock, self.remaining = clock, polls

    def is_set(self):
        return self.remaining <= 0

    def wait(self, seconds):
        self.remaining -= 1
        self.clock.advance(seconds)


class Ticks:
    """Tick per detik yang stabil terhadap pembacaan ulang (overlap dan recovery)."""

    def __init__(self, profile, density, seed):
        self.profile, self.density, self.seed = profile, density, seed
        self.cache = {}
        self.price = {}

    def second(self, start):
        if start in self.cache:
            return self.cache[start]
        if self.profile == "iqa":
            every = round(1000 / self.density)
            rows = tuple(Tick(ms, 2400 + (ms % 7000) / 1000, 2400.30, 0.0, 0, 6, 0.0)
                         for ms in range(start, start + 1000, every))
        else:
            rng = random.Random(self.seed * 1_000_003 + start)
            mid = self._mid(start)
            # Poisson lewat inversi; cukup untuk density <= 50.
            count, limit, product = 0, math.exp(-self.density), rng.random()
            while product > limit:
                count += 1
                product *= rng.random()
            stamps = sorted(rng.randrange(start, start + 1000) for _ in range(count))
            rows = []
            for stamp in stamps:
                mid += rng.choice((-3, -2, -1, -1, 0, 0, 1, 1, 2, 3)) / 100
                spread = rng.choice((10, 12, 15, 18, 20, 25, 30)) / 100
                bid = round(mid - spread / 2, 2)
                rows.append(Tick(stamp, bid, round(bid + spread, 2), 0.0, 0, rng.choice((2, 4, 6)), 0.0))
            rows = tuple(rows)
        self.cache[start] = rows
        return rows

    def _mid(self, start):
        if start not in self.price:
            previous = self.price.get(start - 1000)
            if previous is None:
                previous = 2650.00
            rng = random.Random(self.seed * 7_919 + start)
            self.price[start] = round(previous + rng.gauss(0, 0.15), 2)
        return self.price[start]

    def page(self, low, high, received):
        rows = [tick for second in range(low, high, 1000) for tick in self.second(second)]
        return Page(low, high, received, 0, tuple((tick, 1) for tick in rows))


class Feed(SupervisedBatchAdapter):
    def __init__(self, clock, stop, ticks, split):
        self.clock_source = clock
        self.poll_seconds = 1.0
        self.capture_timeout = 0.75
        self.source = type("Source", (), {"environment": "DEMO LIVE", "symbol": "XAUUSD"})()
        self.worker = SDKWorker(stop, object)
        self.worker.process = object()  # jalur operasional; worker tidak pernah dijalankan
        self.api = None
        self.account = (7001, "storage-probe")
        self.instrument = Spec()
        self.ticks, self.split = ticks, split

    def clock(self):
        return self.clock_source.wall()

    def connect(self):
        self.api = True

    def close(self):
        self.api = None

    def pages(self, low, high, *, timer_ns, read_clock, recovery_timeout=None):
        read_clock.sample()
        received, _ = read_clock.sample()
        if self.split:
            return tuple(self.ticks.page(t, t + 1000, received) for t in range(low, high, 1000))
        return (self.ticks.page(low, high, received),)


def breakdown(path):
    with closing(sqlite3.connect(path)) as db:
        try:
            rows = db.execute("SELECT name, sum(pgsize) FROM dbstat GROUP BY name ORDER BY 2 DESC").fetchall()
        except sqlite3.OperationalError:
            return None
        kinds = db.execute("""
            SELECT kind, count(*), sum(length(payload)), sum(instr(payload, '"pages_codec"') > 0)
            FROM inputs GROUP BY kind ORDER BY kind
        """).fetchall()
    return {"tables": {name: size for name, size in rows if size > 4096},
            "inputs_by_kind": {kind: {"rows": n, "payload_bytes": size, "compact_rows": blobs}
                               for kind, n, size, blobs in kinds}}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--polls", type=int, default=1800)
    parser.add_argument("--density", type=float, default=4.0)
    parser.add_argument("--profile", choices=("iqa", "random"), default="random")
    parser.add_argument("--split", choices=("auto", "second", "window"), default="auto",
                        help="halaman per detik (iqa) atau satu halaman per jendela (random)")
    parser.add_argument("--seed", type=int, default=52)
    parser.add_argument("--replay", type=Path, help="replay journal ke file ini dan cek kesamaannya")
    parser.add_argument("--legacy-encoding", action="store_true",
                        help="tulis payload JSON polos seperti R5.1 (baseline pembanding)")
    args = parser.parse_args()
    if args.legacy_encoding:
        tick_journal.store_payload = lambda kind, payload: tick_journal.encode(payload)
    if args.journal.exists():
        raise SystemExit(f"{args.journal} sudah ada")
    split = args.profile == "iqa" if args.split == "auto" else args.split == "second"
    clock = Clock(1_900_000_000_000 + 7000)
    stop = Stop(clock, args.polls)
    feed = Feed(clock, stop, Ticks(args.profile, args.density, args.seed), split)
    began = time.monotonic()
    result = capture.collect_synthetic(feed, args.journal, stop, timer_ns=clock.timer,
                                       clock_attestation=(clock.wall_ms, clock.mono_ns,
                                                          {"source": "r5.2 synthetic storage probe"}))
    seconds = time.monotonic() - began
    db, wal, shm = journal_sizes(args.journal)
    with closing(sqlite3.connect(args.journal)) as conn:
        ticks = conn.execute("SELECT count(*) FROM ticks").fetchone()[0]
        batches = conn.execute("SELECT count(*) FROM inputs WHERE kind='BATCH'").fetchone()[0]
        faults = conn.execute("SELECT count(*) FROM inputs WHERE kind='FAULT'").fetchone()[0]
    report = dict(
        encoding="legacy" if args.legacy_encoding else "compact",
        profile=args.profile, density=args.density, pages="second" if split else "window",
        polls=args.polls, result=result, real_seconds=round(seconds, 2), batches=batches, faults=faults,
        ticks=ticks, db_bytes=db, wal_bytes=wal, shm_bytes=shm, bytes_per_poll=round(db / args.polls),
        gib_per_24h=round(db / args.polls * 86400 / 2**30, 3), breakdown=breakdown(args.journal),
    )
    if args.replay:
        replay_ticks(args.journal, args.replay)
        tables = ("state", "ticks", "candles", "quality", "corrections", "coverage_reads",
                  "coverage_intervals", "reconciliation")
        with closing(sqlite3.connect(args.journal)) as a, closing(sqlite3.connect(args.replay)) as b:
            report["replay_identical"] = all(
                a.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()
                == b.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall() for t in tables)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
