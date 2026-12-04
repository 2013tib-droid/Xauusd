"""Audit one preselected HistData pilot using the existing offline pipeline."""

import argparse
import resource
import time
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

from xauusd.data_pipeline import aggregate, config, export, normalize, report, validate
from xauusd.data_pipeline.calendar import Calendar
from xauusd.data_pipeline.cli import Run
from xauusd.data_pipeline.ingest import GOOD, RawStore, partitions
from xauusd.data_pipeline.providers import histdata
from xauusd.data_pipeline.schema import DAY, FRAMES, MINUTE, SIDES, floor, intervals, utc
from xauusd.data_pipeline.storage import read_json, read_table, write_json

M1_PILOTS = ("2020-03", "2021-11", "2022-12", "2023-03", "2024-11",
             "2025-03", "2026-03", "2026-11")
TICK_PILOTS = ("2020-03", "2022-12", "2026-03", "2026-11")
LAYERS = ("normalized", "validated", "processed")


def month_bounds(month):
    start = utc(f"{month}-01T00:00:00Z")
    year, number = map(int, month.split("-"))
    end = start.replace(year=year + number // 12, month=number % 12 + 1)
    return start, end


def parquet_view(conn, run, layer, name, timeframe=None):
    paths = [str(run.store.root / item["path"]) for item in run.load(layer)["files"]
             if timeframe is None or item["timeframe"] == timeframe]
    conn.read_parquet(paths, hive_partitioning=False).create_view(name)


def m1_duplicate_structure(run):
    if not run.load("normalized")["files"]:
        return None
    with duckdb.connect(config={"threads": "1"}) as conn:
        parquet_view(conn, run, "normalized", "bars")
        payload_duplicates, price_conflicts = conn.execute("""
            WITH grouped AS (
                SELECT timestamp_utc, bid_open, bid_high, bid_low, bid_close,
                    count(*) AS n FROM bars GROUP BY ALL
            ), by_stamp AS (
                SELECT sum(n) - count(*) AS same_ohlc_repeats, count(*) AS distinct_ohlc
                FROM grouped GROUP BY timestamp_utc
            )
            SELECT sum(same_ohlc_repeats), count(*) FILTER (WHERE distinct_ohlc > 1)
            FROM by_stamp
        """).fetchone()
    return {"identical_ohlc_extra_rows": payload_duplicates, "price_conflict_groups": price_conflicts}


def raw_m1_duplicate_structure(run):
    grouped = defaultdict(Counter)
    for item in run.inventory:
        if item["status"] not in GOOD:
            continue
        for row in histdata.rows(run.store.verify(item), "m1", (run.start, run.end)):
            if "bid_open" in row:
                stamp = row["timestamp_utc"]
                grouped[stamp][tuple(row[f"bid_{side}"] for side in SIDES)] += 1
    repeats = {stamp: values for stamp, values in grouped.items() if sum(values.values()) > 1}
    return {
        "method": "group parsed raw UTC-minute rows by timestamp and bid OHLC",
        "in_window_duplicate_extra_rows": sum(sum(v.values()) - 1 for v in repeats.values()),
        "in_window_conflicting_ohlc_timestamp_groups": sum(len(v) > 1 for v in repeats.values()),
        "in_window_identical_payload_extra_rows": sum(sum(v.values()) - len(v) for v in repeats.values()),
        "first_relevant_utc": min(repeats, default=None),
        "last_relevant_utc": max(repeats, default=None),
    }


def tick_statistics(run):
    settings = {"threads": "1", "memory_limit": "768MB",
                "temp_directory": str(run.store.root / "duckdb-spill")}
    with duckdb.connect(config=settings) as conn:
        parquet_view(conn, run, "normalized", "quotes")
        parquet_view(conn, run, "validated", "valid_quotes")
        parquet_view(conn, run, "processed", "minutes", timeframe=1)
        negative, zero, same_payload, same_stamp, varied_stamp = conn.execute("""
            WITH grouped AS (
                SELECT timestamp_utc, bid, ask, count(*) AS n
                FROM quotes GROUP BY ALL
            ), by_stamp AS (
                SELECT sum(n) AS n, count(*) AS distinct_quotes,
                    sum(n) FILTER (WHERE ask < bid) AS negative_count,
                    sum(n) FILTER (WHERE ask = bid) AS zero_count
                FROM grouped GROUP BY timestamp_utc
            )
            SELECT coalesce(sum(negative_count), 0), coalesce(sum(zero_count), 0),
                sum(n - distinct_quotes), sum(n - 1), count(*) FILTER (WHERE distinct_quotes > 1)
            FROM by_stamp
        """).fetchone()
        spread = conn.execute(
            "SELECT quantile_cont(spread::DOUBLE, [0.5, 0.95, 0.99, 1.0]) FROM valid_quotes"
        ).fetchone()[0]
        frequency = conn.execute(
            "SELECT quantile_cont(tick_count::DOUBLE, [0.5, 0.95, 0.99, 1.0]) FROM minutes"
        ).fetchone()[0]
    labels = ("median", "p95", "p99", "max")
    return {
        "negative_spread_count": negative,
        "zero_spread_count": zero,
        "same_timestamp_same_bid_ask_extra_rows": same_payload,
        "same_timestamp_extra_rows": same_stamp,
        "timestamps_with_multiple_bid_ask_pairs": varied_stamp,
        "tick_spread_distribution": dict(zip(labels, spread, strict=True)),
        "ticks_per_observed_minute_distribution": dict(zip(labels, frequency, strict=True)),
    }


def audit(root, output, kind, month, compare_tick, rebuild=True):
    cfg = config.load(config.DEFAULT)
    calendar = Calendar("histdata", cfg["calendar"], instrument="XAUUSD")
    start, end = month_bounds(month)
    layout = "yearly" if kind == "m1" and start.year < 2026 else "monthly"
    store = RawStore(root, "histdata", "XAUUSD", kind, cfg, calendar, layout)
    inventory = list(store.inventory(partitions("histdata", kind, start, end, layout)))
    run = Run(store, start, end, cfg, inventory)
    started = time.monotonic()
    stage_seconds = {}
    if rebuild:
        for name, operation, args in (
            ("normalize", normalize.normalize, (run, inventory)),
            ("validate", validate.validate, (run,)),
            ("aggregate", aggregate.aggregate, (run,)),
        ):
            stage_start = time.monotonic()
            operation(*args)
            stage_seconds[name] = round(time.monotonic() - stage_start, 3)
            print(f"{month} {kind} {name} {stage_seconds[name]:.3f}s", flush=True)
    processing_seconds = round(time.monotonic() - started, 3) if rebuild else None
    processing_peak_mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 if rebuild else None
    manifests = {layer: run.load(layer) for layer in LAYERS}
    norm = manifests["normalized"]["counts"]
    valid = manifests["validated"]["counts"]
    starts = set()
    anomaly_counts = Counter()
    findings = []
    alignment = Counter()
    for entry in manifests["processed"]["files"]:
        frame = entry["timeframe"]
        rows = read_table(root, entry).to_pylist()
        for c in rows:
            stamp = c["bar_start_utc"]
            assert c["available_at_utc"] == c["bar_end_utc"] == stamp + frame * MINUTE
            assert floor(stamp, frame) == stamp
            alignment[frame] += 1
        if frame == 1:
            day_findings = report.diagnostics(rows, cfg["diagnostics"])
            findings.extend(day_findings)
            anomaly_counts.update(flag for _, flag in day_findings)
            starts.update(c["bar_start_utc"] for c in rows)
    unchanged_close_runs = []
    for stamp, flag in sorted(findings):
        if flag != "repeated_unchanged_close":
            continue
        if unchanged_close_runs and unchanged_close_runs[-1]["last_flag_utc"] + MINUTE == stamp:
            unchanged_close_runs[-1]["last_flag_utc"] = stamp
        else:
            unchanged_close_runs.append({"first_flag_utc": stamp, "last_flag_utc": stamp})
    out_of_order = 0
    for entry in manifests["normalized"]["files"]:
        flags = read_table(root, entry)["quality_flags"].to_pylist()
        out_of_order += sum("unsorted_timestamp" in row for row in flags)
    for entry in inventory:
        name = entry["partition"]
        issue_path = run.base("quarantine") / "normalize" / f"{name}.json"
        if issue_path.exists():
            out_of_order += sum(row["error"] == "unsorted_timestamp_across_utc_days"
                                for row in read_json(issue_path))

    good_ranges = [(utc(item["start"]), utc(item["end"])) for item in inventory if item["status"] in GOOD]
    gaps = []
    for stamp in intervals(start, end, MINUTE):
        if stamp in starts:
            continue
        status = ("unknown_schedule" if any(low <= stamp < high for low, high in good_ranges)
                  else "missing_raw_partition")
        if gaps and gaps[-1]["end"] == stamp and gaps[-1]["status"] == status:
            gaps[-1]["end"] += MINUTE
            gaps[-1]["minutes"] += 1
        else:
            gaps.append({"start": stamp, "end": stamp + MINUTE, "minutes": 1, "status": status})
    for gap in gaps:
        gap["investigation_required"] = gap["minutes"] >= cfg["investigate_gap_minutes"]
        gap["calendar_conclusion"] = "UNKNOWN"

    quality = report.summarize(run)
    assert quality["acceptance_verdict"] == "NOT VERIFIED"
    assert quality["missing_ratio"] is None
    assert quality["observed_m1"] == len(starts)
    tick_details = None
    if kind == "tick" and manifests["validated"]["files"]:
        tick_details = {"stale_quote_periods": quality["stale_quote_periods"],
                        "tick_gap_intervals": quality["tick_gap_intervals"],
                        **tick_statistics(run)}
    checks = {}
    for frame in (5, 15):
        try:
            export.export(run, frame, quality)
        except ValueError as error:
            assert str(error) == "accepted CSV requires dataset verdict ACCEPTED"
            assert not export.export_path(run, frame).exists()
            checks[frame] = "blocked"
        else:
            raise AssertionError("unverified dataset produced accepted CSV")

    assert set(alignment) <= set(FRAMES)
    verification_start = time.monotonic()
    logical = run.verify()
    verify_seconds = round(time.monotonic() - verification_start, 3)
    month_minutes = int((end - start) // MINUTE)
    result = {
        "month": month, "kind": kind, "requested_utc": [start, end],
        "actual_first_m1_utc": min(starts, default=None), "actual_last_m1_utc": max(starts, default=None),
        "raw_archive_records_scanned": norm.get("records", 0),
        "raw_parse_failures": norm.get("invalid", 0),
        "outside_requested_window": norm.get("outside_requested_window", 0),
        "parsed_record_count": sum(item["rows"] for item in manifests["normalized"]["files"]),
        "validated_record_count": sum(item["rows"] for item in manifests["validated"]["files"]),
        "invalid_record_count": norm.get("invalid", 0) + valid.get("quarantine", 0),
        "discarded_on_partition_error": norm.get("discarded_on_partition_error", 0),
        "duplicate_count": valid.get("duplicates", 0),
        "conflicting_duplicate_count": valid.get("conflicts", 0),
        "m1_payload_duplicate_structure": m1_duplicate_structure(run) if kind == "m1" else None,
        "raw_ohlc_duplicate_inspection": raw_m1_duplicate_structure(run) if kind == "m1" else None,
        "out_of_order_count": out_of_order,
        "invalid_ohlc_count": valid.get("invalid_ohlc", 0) if kind == "m1" else None,
        "negative_spread_count": tick_details["negative_spread_count"] if tick_details else None,
        "zero_spread_count": tick_details["zero_spread_count"] if tick_details else None,
        "timestamp_misalignment": valid.get("timestamp_misalignment", 0) if kind == "m1" else None,
        "missing_archive_count": sum(item["status"] not in GOOD for item in inventory),
        "observed_m1": len(starts), "verified_expected_active_minutes": None,
        "calendar_unverified_minutes": month_minutes, "missing_active_minutes": None,
        "monthly_missing_ratio": None, "maximum_unexpected_gap_minutes": None,
        "largest_observed_no_bar_run_minutes": max((gap["minutes"] for gap in gaps), default=None),
        "observed_gap_length_histogram": Counter(str(gap["minutes"]) for gap in gaps),
        "observed_no_bar_minutes": month_minutes - len(starts),
        "price_anomaly_count": sum(anomaly_counts[name] for name in ("extreme_return", "abnormal_range")),
        "price_anomaly_distinct_minutes": len({s for s, f in findings if f in ("extreme_return", "abnormal_range")}),
        "diagnostic_counts": anomaly_counts,
        "repeated_close_flagged_minutes": anomaly_counts["repeated_unchanged_close"],
        "repeated_close_flagged_period_count": len(unchanged_close_runs),
        "stale_tick_quote_period_count": len(tick_details["stale_quote_periods"]) if tick_details else None,
        "tick_spread_distribution": tick_details["tick_spread_distribution"] if tick_details else None,
        "tick_frequency_distribution": tick_details["ticks_per_observed_minute_distribution"] if tick_details else None,
        "acceptance_verdict": "NOT VERIFIED",
        "runtime_export_gate": checks, "aligned_processed_rows": alignment,
        "stage_seconds": stage_seconds, "processing_seconds": processing_seconds,
        "processing_peak_rss_mib": processing_peak_mib, "verification_seconds": verify_seconds,
        "layer_bytes": {layer: sum(i["bytes"] for i in manifests[layer]["files"]) for layer in LAYERS},
        "verified_file_counts": {layer: len(manifests[layer]["files"]) for layer in LAYERS},
        "raw_archives": [{k: item.get(k) for k in ("partition", "status", "bytes", "sha256")}
                         for item in inventory],
    }
    write_json(output / f"{month}-{kind}-metrics.json", result)
    write_json(output / f"{month}-{kind}-gaps.json",
               {"month": month, "kind": kind, "gaps": gaps, "findings": findings,
                "repeated_close_flagged_periods": unchanged_close_runs,
                "tick_diagnostics": tick_details})
    write_json(output / f"{month}-{kind}-manifests.json",
               {"month": month, "kind": kind, "dataset_version": run.version,
                "verified_logical_hashes": logical, "layers": manifests})
    if compare_tick:
        compare(root, output, month)


def compare(root, output, month):
    paths = []
    for kind in ("m1", "tick"):
        manifest = read_json(output / f"{month}-{kind}-manifests.json")
        paths.append([str(root / file["path"]) for file in manifest["layers"]["processed"]["files"]
                      if file["timeframe"] == 1])
    with duckdb.connect(config={"threads": "1"}) as conn:
        compare_m1_paths(conn, paths[0], paths[1], month, output)


def compare_m1_paths(conn, m1_paths, tick_paths, month, output, tick_frame_filter=False):
    official = conn.read_parquet(m1_paths, hive_partitioning=False)
    tick_data = conn.read_parquet(tick_paths, hive_partitioning=False)
    if tick_frame_filter:
        columns = "make_timestamp(epoch_us(bar_start_utc)) AS bar_start_utc, bid_open, bid_high, bid_low, bid_close"
        official = official.project(columns)
        tick_data = tick_data.filter("timeframe_minutes = 1").project(columns)
    official.create_view("official")
    tick_data.create_view("derived")
    conn.execute("""
        CREATE VIEW pairs AS
        SELECT o.bar_start_utc AS stamp,
            o.bid_open, o.bid_high, o.bid_low, o.bid_close,
            d.bid_open AS bid_open_1, d.bid_high AS bid_high_1,
            d.bid_low AS bid_low_1, d.bid_close AS bid_close_1
        FROM official o JOIN derived d USING (bar_start_utc)
    """)
    official, derived, matched = conn.execute(
        "SELECT (SELECT count(*) FROM official), (SELECT count(*) FROM derived), count(*) FROM pairs"
    ).fetchone()
    differences = {}
    for side in SIDES:
        field = f"bid_{side}"
        mean, mae, absolute, low, high, unequal = conn.execute(f"""
            WITH diff AS (SELECT ("{field}" - "{field}_1")::DOUBLE AS delta FROM pairs)
            SELECT avg(delta), avg(abs(delta)),
                quantile_cont(abs(delta), [0.5, 0.95, 0.99, 1.0]),
                min(delta), max(delta), count(*) FILTER (WHERE delta != 0)
            FROM diff
        """).fetchone()
        differences[side] = {
            "signed_mean": mean, "signed_min": low, "signed_max": high, "mae": mae,
            **dict(zip(("median_absolute", "p95_absolute", "p99_absolute", "max_absolute"),
                       absolute or [None] * 4, strict=True)), "disagreement_count": unequal,
        }
    mismatch = " OR ".join(f'bid_{side} != bid_{side}_1' for side in SIDES)
    disagreement = conn.execute(f"SELECT count(*) FROM pairs WHERE {mismatch}").fetchone()[0]
    returns, correlation, directional, extreme_mismatch = conn.execute("""
        WITH lagged AS (
            SELECT stamp, lag(stamp) OVER w AS prev_stamp,
                bid_close::DOUBLE / lag(bid_close::DOUBLE) OVER w - 1 AS m1_return,
                bid_close_1::DOUBLE / lag(bid_close_1::DOUBLE) OVER w - 1 AS tick_return
            FROM pairs WINDOW w AS (ORDER BY stamp)
        )
        SELECT count(*), corr(m1_return, tick_return),
            avg((sign(m1_return) = sign(tick_return))::INTEGER),
            count(*) FILTER (WHERE
                (abs(m1_return) >= 0.002) != (abs(tick_return) >= 0.002)
                OR (abs(m1_return) >= 0.002 AND sign(m1_return) != sign(tick_return)))
        FROM lagged WHERE stamp - prev_stamp = INTERVAL '1 minute'
    """).fetchone()
    union = official + derived - matched
    write_json(output / f"{month}-{"tick-scan-" if tick_frame_filter else ""}consistency.json", {
        "month": month, "official_m1_minutes": official, "tick_derived_minutes": derived,
        "matched_minutes": matched, "matched_timestamp_ratio": matched / union if union else None,
        "official_only_minutes": official - matched, "tick_only_minutes": derived - matched,
        "absolute_bid_ohlc_stats": differences, "ohlc_disagreement_minutes": disagreement,
        "consecutive_matched_returns": returns, "return_correlation": correlation,
        "directional_agreement": directional, "extreme_movement_disagreement": extreme_mismatch,
        "extreme_movement_absolute_return_cutoff": 0.002,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--month", required=True, choices=M1_PILOTS)
    parser.add_argument("--kind", required=True, choices=("m1", "tick"))
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--reuse", action="store_true", help="verify and audit existing layers")
    args = parser.parse_args()
    if args.kind == "tick" and args.month not in TICK_PILOTS:
        parser.error("tick month was not preselected")
    if args.compare and args.kind != "tick":
        parser.error("comparison is run after both M1 and tick layers exist")
    audit(args.data_root.resolve(), args.output.resolve(), args.kind, args.month, args.compare, not args.reuse)


if __name__ == "__main__":
    main()
