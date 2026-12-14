"""Shared independent fixtures. Nothing here is imported from the candidate's own tests."""
from collections import defaultdict
import csv
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import functools
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

GB = 10**9
HERE = Path(__file__).resolve().parent
CANDIDATE = Path(os.environ.get("LSIQA_CANDIDATE", os.getcwd())).resolve()
DAY_MS = 86_400_000
HOUR_MS = 3_600_000

STUBS = {
    "Configurable": "public @interface Configurable { String value(); }",
    "Instrument": "public enum Instrument { XAUUSD, EURUSD }",
    "ITick": "public interface ITick { long getTime(); double getBid(); double getAsk(); "
             "double getBidVolume(); double getAskVolume(); }",
    "IContext": "public interface IContext { java.io.File getFilesDir(); IHistory getHistory(); "
                "IConsole getConsole(); java.util.Set<Instrument> getSubscribedInstruments(); "
                "boolean isStopped(); void stop() throws JFException; }",
    "IHistory": "public interface IHistory { java.util.List<ITick> getTicks(Instrument i, long from, long to) "
                "throws JFException; }",
    "IConsole": "public interface IConsole { java.io.PrintStream getErr(); java.io.PrintStream getOut(); }",
    "JFException": "public class JFException extends Exception {}",
    "IStrategy": "public interface IStrategy { void onStart(IContext c) throws JFException; void onStop(); "
                 "void onTick(Instrument i, ITick t); void onBar(Instrument i, Period p, IBar a, IBar b); "
                 "void onMessage(IMessage m); void onAccount(IAccount a); }",
    **{n: f"public interface {n} {{}}" for n in ("IAccount", "IBar", "IMessage", "Period")},
}


@functools.cache
def java_classes(exporter=None):
    """Compile stubs + exporter + independent harness once per process."""
    if not shutil.which("javac"):
        return None
    work = Path(tempfile.mkdtemp(prefix="lsiqa-java-"))
    sources = []
    for name, body in STUBS.items():
        path = work / f"{name}.java"
        path.write_text(f"package com.dukascopy.api;\n{body}\n", encoding="utf-8")
        sources.append(str(path))
    exporter = exporter or str(CANDIDATE / "scripts" / "JForexHistoryExport.java")
    subprocess.run(["javac", "-nowarn", "--release", "8", "-d", str(work), *sources, exporter],
                   check=True, capture_output=True)
    subprocess.run(["javac", "--release", "11", "-cp", str(work), "-d", str(work),
                    str(HERE / "BoundedHarness.java")], check=True, capture_output=True)
    return work


def run_bounded(root, folder, day, system, cache, staging_bytes, cache_bytes, hour_bytes, ticks,
                mode="normal", approval="write", classes=None):
    classes = classes or java_classes()
    env = {**os.environ, "SystemRoot": str(system)}
    tick_file = Path(root).parent / f".{folder}.ticks"
    tick_file.write_text("".join(",".join(map(str, row)) + "\n" for row in ticks))
    try:
        result = subprocess.run(
            ["java", "-cp", str(classes), "BoundedHarness", str(root), folder, day, str(system), str(cache),
             str(staging_bytes), str(cache_bytes), str(hour_bytes), str(tick_file), mode, approval],
            env=env, capture_output=True, text=True, timeout=120)
    finally:
        tick_file.unlink()
    if result.returncode:
        raise RuntimeError(result.stderr)
    fields = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
    return {"calls": int(fields["CALLS"]), "err": fields["ERR"], "out": fields["OUT"]}


def ms(text):
    point = datetime.fromisoformat(text)
    return int((point - datetime(1970, 1, 1, tzinfo=UTC)) / timedelta(milliseconds=1))


def adversarial_day(day):
    """Independent tick script for one UTC day (epoch_ms, bid, ask, bid_volume, ask_volume)."""
    base = ms(f"{day}T00:00:00+00:00")
    rows = [
        (base, 1930.01, 1930.09, 0.0001, 2.0),                 # exactly midnight
        (base, 1930.03, 1930.1, 2.5, 3.0),                     # same-millisecond duplicate, distinct values
        (base, 1930.03, 1930.1, 2.5, 3.0),                     # exact duplicate row (multiplicity)
        (base + 1, 1930.3000000000002, 1930.4, 1234567.0, 0.0),  # 1 ms later, long double lexeme
        (base + 59_999, 1931.0, 1931.5, 1.0, 1.0),             # last ms of minute 0
        (base + 60_000, 1929.5, 1929.75, 1.0, 1.0),            # first ms of minute 1
        (base + 299_999, 1928.0, 1928.25, 1.0, 1.0),           # last ms of M5 bucket 0
        (base + 300_000, 1932.0, 1932.25, 1.0, 1.0),           # first ms of M5 bucket 1
        (base + 899_999, 1933.125, 1933.5, 1.0, 1.0),          # last ms of first M15
        (base + 900_000, 1926.0, 1926.5, 1.0, 1.0),            # first ms of second M15
        # hours 1..2 empty (gap); hour 3 has a single tick at its last millisecond
        (base + 4 * HOUR_MS - 1, 1940.0, 1940.5, 0.5, 0.5),
        (base + 12 * HOUR_MS + 123, 1941.987, 1942.001, 7.25, 1e-07),
        (base + 12 * HOUR_MS + 123, 1941.988, 1942.002, 7.25, 1e-07),
        (base + DAY_MS - 1, 1950.5, 1950.75, 3.0, 4.0),        # last millisecond of the UTC day
    ]
    return rows


def raw_ticks(raw_dir):
    """Independent CSV reader: every owned HDR2 hourly CSV in hour order, rows in file order."""
    out = []
    for path in sorted(Path(raw_dir).glob("*.csv")):
        with path.open(newline="") as stream:
            reader = csv.reader(stream)
            assert next(reader) == ["epoch_ms", "bid", "ask", "bid_volume", "ask_volume"]
            out.extend(tuple(row) for row in reader)
    return out


def oracle_bars(rows, frame):
    """Independent monolithic aggregation from raw lexemes (no candidate code)."""
    buckets = defaultdict(list)
    for stamp, bid, ask, *_ in rows:
        t = int(stamp)
        buckets[t - t % (frame * 60_000)].append((t, Decimal(bid), Decimal(ask)))
    bars = []
    for start in sorted(buckets):
        ticks = buckets[start]
        bids = [b for _, b, _ in ticks]
        asks = [a for _, _, a in ticks]
        spreads = [a - b for _, b, a in ticks]
        bars.append({
            "start_ms": start,
            "bid": (bids[0], max(bids), min(bids), bids[-1]),
            "ask": (asks[0], max(asks), min(asks), asks[-1]),
            "tick_count": len(ticks),
            "observed_m1": len({t - t % 60_000 for t, _, _ in ticks}),
            "spread": (spreads[0], spreads[-1], min(spreads), max(spreads)),
        })
    return bars


def project(bar):
    start = bar["bar_start_utc"]
    return {
        "start_ms": int((start - datetime(1970, 1, 1, tzinfo=UTC)) / timedelta(milliseconds=1)),
        "bid": tuple(bar[f"bid_{s}"] for s in ("open", "high", "low", "close")),
        "ask": tuple(bar[f"ask_{s}"] for s in ("open", "high", "low", "close")),
        "tick_count": bar["tick_count"],
        "observed_m1": bar["observed_m1_count"],
        "spread": tuple(bar[f"spread_{s}"] for s in ("open", "close", "min", "max")),
    }


class Probe:
    """Deterministic volume probe: map path prefixes to (identity, free bytes)."""

    def __init__(self, table, default=None):
        self.table = {Path(k): v for k, v in table.items()}
        self.default = default
        self.calls = []

    def __call__(self, path):
        path = Path(path)
        self.calls.append(path)
        best = None
        for prefix, value in self.table.items():
            if path == prefix or prefix in path.parents:
                if best is None or len(prefix.parts) > len(best[0].parts):
                    best = (prefix, value)
        if best is None:
            if self.default is None:
                raise OSError("unmeasurable volume")
            return self.default
        value = best[1]
        return value() if callable(value) else value
