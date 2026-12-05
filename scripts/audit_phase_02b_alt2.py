"""Private diagnostic audit. Writes aggregate evidence and temporary Parquet only."""
import argparse
import gzip
import hashlib
import io
import json
import resource
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

OHLC = ["open", "high", "low", "close"]
PILOTS = ["2023-03", "2020-03", "2026-11", "2022-12", "2021-11",
          "2024-11", "2025-03", "2026-03"]


def read_archive(path):
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            expected = {f"xauusd_{tf}.csv" for tf in
                        ("m1", "m5", "m10", "m15", "m30", "h1")}
            if len(names) != len(expected) or set(names) != expected:
                raise ValueError("Unexpected ZIP members")
            if sum(item.file_size for item in archive.infolist()) > 200_000_000:
                raise ValueError("ZIP expansion exceeds audit bound")
            return {name: archive.read(name) for name in names}
    if path.suffix == ".gz":
        with gzip.open(path) as archive:
            contents = archive.read(50_000_001)
        if len(contents) > 50_000_000:
            raise ValueError("Gzip expansion exceeds audit bound")
    else:
        contents = path.read_bytes()
    return {path.name: contents}


def parse(name, contents):
    if name.endswith(".gz"):
        frame = pd.DataFrame(json.loads(contents))
        expected = ["ts", "o", "h", "l", "c", "ao", "ah", "al", "ac", "v"]
        if sorted(frame.columns) != sorted(expected):
            raise ValueError(f"Unexpected JSON columns for {name}")
        stamps = pd.to_datetime(frame["ts"], unit="s", utc=True, errors="coerce")
        return [(side, stamps, frame[cols].set_axis(OHLC, axis=1), expected)
                for side, cols in (("bid", expected[1:5]), ("ask", expected[5:9]))]
    expected = (["timestamp", *OHLC] if name.startswith("A-") else
                ["time", *OHLC, "tick_volume", "spread", "real_volume"])
    header = contents.split(b"\n", 1)[0].decode("utf-8").strip().split(",")
    if header != expected:
        raise ValueError(f"Unexpected header for {name}")
    frame = pd.read_csv(io.BytesIO(contents), encoding="utf-8", index_col=False,
                        on_bad_lines="error")
    if len(frame) != contents.count(b"\n") - int(contents.endswith(b"\n")):
        raise ValueError(f"Unexpected CSV record count for {name}")
    if name.startswith("A-"):
        stamps = pd.to_datetime(frame["timestamp"], unit="ms", utc=True, errors="coerce")
    else:
        stamps = pd.to_datetime(frame["time"], format="%Y-%m-%d %H:%M:%S",
                                utc=True, errors="coerce")
    return [(name.split("-")[1] if name.startswith("A-") else "bid",
             stamps, frame[OHLC], expected)]


def audit(stamps, candles, minutes):
    numeric = candles.apply(pd.to_numeric, errors="coerce")
    matrix = numeric.to_numpy(dtype=float)
    opening, high, low, close = matrix.T
    invalid = (~np.isfinite(matrix).all(axis=1) | (matrix <= 0).any(axis=1)
               | (low > np.minimum(opening, close))
               | (high < np.maximum(opening, close)) | (high < low))
    aligned = stamps.notna() & (stamps == stamps.dt.floor(f"{minutes}min"))
    valid = numeric.loc[aligned].set_axis(pd.DatetimeIndex(stamps[aligned], name="index"))
    ordered = valid.index.sort_values().unique()
    duplicate = valid.index.duplicated(keep=False)
    versions = valid.loc[duplicate].reset_index().drop_duplicates()
    conflicts = versions["index"].duplicated(keep=False)
    steps = pd.Series(ordered).diff().dt.total_seconds()
    spans = steps[steps > minutes * 60]
    valid_close = valid.close.where(valid.close > 0)
    change = np.log(valid_close).diff().abs()
    flat = valid.eq(valid.open, axis=0).all(axis=1)
    unchanged = valid.eq(valid.shift()).all(axis=1)
    adjacent = pd.Series(valid.index, index=valid.index).diff().eq(pd.Timedelta(minutes=minutes))
    repeated = unchanged & adjacent
    boundaries = np.flatnonzero(np.r_[~repeated.to_numpy(), True])
    repeat_run = int(np.diff(boundaries).max()) if len(boundaries) > 1 else 0
    metrics = {
        "saturday_rows_utc": int((valid.index.day_of_week == 5).sum()),
        "saturday_flat_rows_utc": int((flat & (valid.index.day_of_week == 5)).sum()),
        "longest_unchanged_adjacent_run": repeat_run,
        "rows": len(stamps), "invalid_ohlc": int(invalid.sum()),
        "nan_values": int(np.isnan(matrix).sum()), "infinite_values": int(np.isinf(matrix).sum()),
        "nonpositive_values": int((matrix <= 0).sum()),
        "timestamp_invalid": int(stamps.isna().sum()),
        "timestamp_misaligned": int((stamps.notna() & ~aligned).sum()),
        "out_of_order": int((pd.Series(valid.index).diff().dt.total_seconds() < 0).sum()),
        "identical_duplicate_rows": int(duplicate.sum() - len(versions)),
        "conflicting_timestamps": int(versions.loc[conflicts, "index"].nunique()),
        "observed_gap_count": len(spans),
        "gap_intervals_at_least_five_missing_minutes": int((spans >= (minutes + 5) * 60).sum()),
        "largest_observed_gap_minutes": int(spans.max() / 60 - minutes) if len(spans) else 0,
        "max_absolute_adjacent_log_return": float(change.max()) if change.notna().any() else None,
        "adjacent_log_returns_over_2pct": int((change > .02).sum()),
        "max_decimal_places_as_parsed": max(
            (len(str(value).partition(".")[2].rstrip("0"))
             for value in np.unique(matrix[np.isfinite(matrix)])), default=0),
        "first": ordered[0].isoformat() if len(ordered) else None,
        "last": ordered[-1].isoformat() if len(ordered) else None,
        "expected_active_minutes": None, "missing_ratio": None,
    }
    if len(ordered):
        days = pd.date_range(ordered[0].normalize(), ordered[-1].normalize(), freq="D")
        metrics["unobserved_dates_inside_extent"] = [d.date().isoformat() for d in
                                                      days.difference(ordered.normalize())]
    metrics["gap_examples"] = [
        {"previous": ordered[i - 1].isoformat(), "next": ordered[i].isoformat(),
         "duration_minutes": int(seconds / 60)}
        for i, seconds in spans.nlargest(12).items()]
    return metrics, valid


def resample(candles, minutes, as_of):
    duration = pd.Timedelta(minutes=minutes)
    visible = candles.loc[candles.index + pd.Timedelta(minutes=1) <= as_of]
    groups = visible.groupby(visible.index.floor(f"{minutes}min"))
    bars = groups.agg(dict(open="first", high="max", low="min", close="last"))
    bars["incomplete"] = groups.size() != minutes
    bars["available_at"] = bars.index + duration
    return bars.loc[bars.available_at <= as_of]


def verify_adapters(bars, root):
    from xauusd.data import load_csv

    sample = bars[OHLC].head(32)
    with tempfile.NamedTemporaryFile(dir=root, suffix=".csv") as stream:
        sample.rename_axis("datetime").to_csv(stream.name, date_format="%Y-%m-%d %H:%M:%S")
        python_rows = load_csv(stream.name)
        pd.testing.assert_frame_equal(python_rows[OHLC], sample,
                                      check_names=False, check_freq=False, check_dtype=False,
                                      check_index_type=False)
        script = """
import {readFileSync} from 'node:fs';
import {parseCsv} from './web/js/data.js';
const bars = parseCsv(readFileSync(process.argv[1], 'utf8'));
console.log(JSON.stringify(Array.from(bars.ts, (ts, i) =>
    [ts, bars.open[i], bars.high[i], bars.low[i], bars.close[i]])));
"""
        rows = json.loads(subprocess.check_output(
            ["node", "--input-type=module", "-e", script, stream.name],
            cwd=Path(__file__).resolve().parents[1], text=True))
    expected = [[int(stamp.timestamp() * 1000), *prices] for stamp, *prices in sample.itertuples()]
    assert rows == expected
    return len(rows)


def compare(left, right):
    common = left.index.intersection(right.index)
    union = left.index.union(right.index)
    if not len(common):
        return None
    def intervals(index):
        segments = index.to_series().diff().ne(pd.Timedelta(minutes=1)).cumsum()
        groups = index.to_series().groupby(segments)
        return {"count": groups.ngroups, "examples": [
            [values.iloc[0].isoformat(), values.iloc[-1].isoformat()]
            for _, values in list(groups)[:12]]}

    one_sided = {"a": intervals(left.index.difference(right.index)),
                 "c": intervals(right.index.difference(left.index))}
    left, right = left.loc[common], right.loc[common]
    delta = (left - right).abs()
    returns = np.log(pd.concat([left.close, right.close], axis=1)).diff()
    returns = returns.loc[common.to_series().diff().eq(pd.Timedelta(minutes=1))]
    a, b = returns.iloc[:, 0], returns.iloc[:, 1]
    return {
        "intersection": len(common), "union": len(union), "matched_ratio": len(common) / len(union),
        "one_sided_intervals": one_sided,
        "exact_ohlc_ratio": float(delta.eq(0).all(axis=1).mean()), "mae": delta.mean().to_dict(),
        "absolute_ohlc_difference_quantiles": dict(zip(("p50", "p95", "p99"),
                                                       np.quantile(delta, (.5, .95, .99)))),
        "return_correlation": float(a.corr(b)), "directional_agreement": float((np.sign(a) == np.sign(b)).mean()),
        "realized_volatility": [float(np.sqrt((series ** 2).sum())) for series in (a, b)],
        "extreme_2pct_directional_disagreement": int(
            (((a.abs() > .02) | (b.abs() > .02)) & (np.sign(a) != np.sign(b))).sum()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_root", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    root = args.private_root.resolve()
    repo = Path(__file__).resolve().parents[1]
    if root.is_relative_to(repo) or repo.is_relative_to(root):
        parser.error("Private data must reside outside the repository")
    evidence = args.evidence
    evidence.mkdir(parents=True, exist_ok=True)
    started_audit = time.perf_counter()
    quality, manifests, benchmark, consistency, monthly, diagnostics = [], [], [], [], [], []
    bid_pilots = {}
    files = [*sorted(root.glob("A-*.csv")), root / "C.zip", root / "B-M5.gz"]
    for path in files:
        if not path.is_file():
            continue
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        manifests.append({"file": path.name, "sha256": digest, "bytes": path.stat().st_size})
        total = dict(decompress_seconds=0, parse_seconds=0, validation_seconds=0,
                     expanded_bytes=0, parquet_bytes=0, parquet_seconds=0)
        started = time.perf_counter()
        contents = read_archive(path)
        total["decompress_seconds"] = time.perf_counter() - started
        for name, blob in contents.items():
            total["expanded_bytes"] += len(blob)
            timeframe = 5 if name.endswith(".gz") else (
                60 if name.endswith("_h1.csv") else
                int(name.split("_m")[-1].split(".")[0]) if name.startswith("xauusd_") else 1)
            started = time.perf_counter()
            items = parse(name, blob)
            total["parse_seconds"] += time.perf_counter() - started
            for side, stamps, candles, schema in items:
                started = time.perf_counter()
                metrics, clean = audit(stamps, candles, timeframe)
                record = dict(file=path.name, member=name, side=side, timeframe_minutes=timeframe,
                              schema=schema, **metrics)
                quality.append(record)
                if timeframe == 1:
                    dates = stamps.dt.strftime("%Y-%m")
                    for month in sorted(dates.dropna().unique()):
                        actual = stamps[dates == month]
                        monthly.append({"file": path.name, "side": side, "month": month,
                                        "rows": len(actual), "first": actual.min().isoformat(),
                                        "last": actual.max().isoformat()})
                    structural = ("invalid_ohlc", "timestamp_invalid", "timestamp_misaligned",
                                  "out_of_order", "identical_duplicate_rows", "conflicting_timestamps")
                    if not any(metrics[key] for key in structural):
                        for month in PILOTS:
                            sample = clean.loc[month:month] if clean.index.is_monotonic_increasing else clean.iloc[:0]
                            if sample.empty:
                                continue
                            if side == "bid":
                                bid_pilots[path.name[0], month] = sample
                            cutoff = sample.index[-1].normalize() + pd.Timedelta(hours=12)
                            end = sample.index[-1] + pd.Timedelta(minutes=1)
                            for size in (5, 15, 60, 240):
                                full = resample(sample, size, end)
                                prefix = resample(sample.loc[:cutoff], size, cutoff)
                                pd.testing.assert_frame_equal(prefix, full.loc[full.available_at <= cutoff])
                                adapter_rows = verify_adapters(full, root) if size == 15 and len(full) else 0
                                diagnostics.append(dict(file=path.name, side=side, month=month,
                                                        minutes=size, closed=len(full), adapter_rows=adapter_rows,
                                                        incomplete=int(full.incomplete.sum())))
                total["validation_seconds"] += time.perf_counter() - started
                started = time.perf_counter()
                parquet = root / "benchmark.parquet"
                try:
                    clean.to_parquet(parquet, compression="zstd")
                    total["parquet_bytes"] += parquet.stat().st_size
                finally:
                    parquet.unlink(missing_ok=True)
                total["parquet_seconds"] += time.perf_counter() - started
        benchmark.append({"file": path.name, **total})
    for month in PILOTS:
        left, right = (bid_pilots.get((provider, month)) for provider in ("A", "C"))
        if left is not None and right is not None:
            result = compare(left, right)
            if result:
                result.update(month=month, a_only=len(left.index.difference(right.index)),
                              c_only=len(right.index.difference(left.index)),
                              source_relationship="upstream independence unverified")
                consistency.append(result)
    records = {"raw_checksums": manifests, "data_quality": quality, "processing": benchmark,
               "consistency": consistency, "actual_months": monthly, "resampling": diagnostics,
               "audit_run": {"peak_process_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                             "wall_seconds": time.perf_counter() - started_audit},
               "gaps": [{key: row.get(key) for key in ("file", "member", "side", "timeframe_minutes",
                         "expected_active_minutes", "missing_ratio", "observed_gap_count",
                         "gap_intervals_at_least_five_missing_minutes", "largest_observed_gap_minutes",
                         "unobserved_dates_inside_extent", "gap_examples")} for row in quality]}
    for name, result in records.items():
        (evidence / f"{name}.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
