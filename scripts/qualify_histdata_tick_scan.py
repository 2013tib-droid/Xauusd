"""Run a columnar, offline diagnostic audit of complete HistData UTC tick months."""

import argparse
import hashlib
import resource
import shutil
import tempfile
import time
import zipfile
from collections import Counter
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from scripts.qualify_histdata_pilots import TICK_PILOTS, month_bounds
from xauusd.data_pipeline import config, report
from xauusd.data_pipeline.calendar import Calendar
from xauusd.data_pipeline.ingest import GOOD, RawStore, partitions
from xauusd.data_pipeline.schema import FRAMES, MINUTE, intervals
from xauusd.data_pipeline.storage import sha256, write_json


def csv_scan(conn, store, inventory, scratch):
    queries = []
    parameters = []
    for order, raw in enumerate(inventory):
        if raw["status"] not in GOOD:
            continue
        source = store.verify(raw)
        csv_path = scratch / f"{order}.csv"
        with zipfile.ZipFile(source) as archive:
            member, = [item for item in archive.infolist() if item.filename.lower().endswith(".csv")]
            with archive.open(member) as stream, csv_path.open("wb") as output:
                shutil.copyfileobj(stream, output)
        queries.append(f"""
            SELECT {order}::SMALLINT AS archive_order, row_number() OVER () - 1 AS source_sequence,
                   stamp, bid, ask, volume
            FROM read_csv(?, header = false, delim = ',', quote = '', escape = '',
                          parallel = false, auto_detect = false,
                          columns = {{'stamp':'VARCHAR','bid':'VARCHAR','ask':'VARCHAR','volume':'VARCHAR'}})
        """)
        parameters.append(str(csv_path))
    if not queries:
        raise ValueError("no tick archives available")
    conn.execute("CREATE TABLE raw_quotes AS " + " UNION ALL ".join(queries), parameters)


def layer_manifest(path):
    source = pq.ParquetFile(path)
    logical = hashlib.sha256(str(source.schema_arrow).encode())
    for batch in source.iter_batches(batch_size=65536):
        logical.update(batch.serialize())
    return {"filename": path.name, "bytes": path.stat().st_size, "rows": source.metadata.num_rows,
            "sha256": sha256(path), "logical_sha256": logical.hexdigest(),
            "logical_hash_basis": "Arrow schema and IPC batch bytes, 65536 rows per batch"}


def observe_gaps(start, end, stamps, investigate):
    gaps = []
    for stamp in intervals(start, end, MINUTE):
        if stamp in stamps:
            continue
        if gaps and gaps[-1]["end"] == stamp:
            gaps[-1]["end"] += MINUTE
            gaps[-1]["minutes"] += 1
        else:
            gaps.append({"start": stamp, "end": stamp + MINUTE, "minutes": 1,
                         "status": "unknown_schedule", "calendar_conclusion": "UNKNOWN"})
    for gap in gaps:
        gap["investigation_required"] = gap["minutes"] >= investigate
    return gaps


def run_scan(conn, store, inventory, start, end, scratch, cfg):
    started = time.monotonic()
    csv_scan(conn, store, inventory, scratch)
    layers = {key: scratch / f"{key}.parquet" for key in ("normalized", "validated", "processed")}
    conn.execute("""
        CREATE TABLE parsed AS
        SELECT archive_order, source_sequence,
            CASE WHEN regexp_full_match(stamp, '[0-9]{8} [0-9]{9}')
                 THEN try_strptime(stamp, '%Y%m%d %H%M%S%g') + INTERVAL '5 hour' END
                 AS timestamp_utc,
            CASE WHEN regexp_full_match(bid, '[+-]?[0-9]+([.][0-9]{1,8}0*)?')
                 THEN try_cast(bid AS DECIMAL(20,8)) END AS bid,
            CASE WHEN regexp_full_match(ask, '[+-]?[0-9]+([.][0-9]{1,8}0*)?')
                 THEN try_cast(ask AS DECIMAL(20,8)) END AS ask,
            coalesce(try_cast(volume AS DECIMAL(38,18)) = 0, false) AS volume_valid
        FROM raw_quotes
    """)
    conn.execute("DROP TABLE raw_quotes")
    archive_count, outside_count, unlocated = conn.execute("""
        SELECT count(*),
            count(*) FILTER (WHERE timestamp_utc < ? OR timestamp_utc >= ?),
            count(*) FILTER (WHERE timestamp_utc IS NULL)
        FROM parsed
    """, [start.replace(tzinfo=None), end.replace(tzinfo=None)]).fetchone()
    conn.execute("CREATE TABLE window_limits (low TIMESTAMP, high TIMESTAMP)")
    conn.execute("INSERT INTO window_limits VALUES (?, ?)",
                 [start.replace(tzinfo=None), end.replace(tzinfo=None)])
    conn.execute("""
        CREATE VIEW window_rows AS
        SELECT *, lag(timestamp_utc) OVER (
            PARTITION BY archive_order ORDER BY source_sequence
        ) AS previous_timestamp
        FROM parsed CROSS JOIN window_limits
        WHERE timestamp_utc >= low AND timestamp_utc < high
    """)
    invalid_records, disorder, negative, zero, nonpositive = conn.execute("""
        SELECT count(*) FILTER (WHERE bid IS NULL OR ask IS NULL OR NOT volume_valid),
            count(*) FILTER (WHERE timestamp_utc < previous_timestamp),
            count(*) FILTER (WHERE ask < bid AND volume_valid),
            count(*) FILTER (WHERE ask = bid AND volume_valid),
            count(*) FILTER (WHERE (bid <= 0 OR ask <= 0) AND ask >= bid AND volume_valid)
        FROM window_rows
    """).fetchone()
    conn.execute("""
        COPY (
            SELECT timestamp_utc, archive_order, source_sequence, bid, ask, ask - bid AS spread,
                coalesce(timestamp_utc < previous_timestamp, false) AS out_of_order
            FROM window_rows
            WHERE bid IS NOT NULL AND ask IS NOT NULL AND volume_valid
            ORDER BY timestamp_utc, archive_order, source_sequence
        ) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
    """, [str(layers["normalized"])])
    conn.read_parquet(str(layers["normalized"])).create_view("normalized")
    conn.execute("""
        COPY (
            SELECT * FROM normalized WHERE bid > 0 AND ask >= bid
            ORDER BY timestamp_utc, archive_order, source_sequence
        ) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
    """, [str(layers["validated"])])
    conn.read_parquet(str(layers["validated"])).create_view("validated")
    conn.execute("DROP VIEW window_rows")
    conn.execute("DROP TABLE parsed")
    conn.execute("""
        COPY (
            WITH frames (frame) AS (VALUES (1), (5), (15), (60), (240)),
            binned AS (
                SELECT time_bucket(INTERVAL '1 minute' * frame, timestamp_utc) AS bar_start_utc,
                    frame AS timeframe_minutes, struct_pack(t := timestamp_utc, a := archive_order,
                        s := source_sequence) AS quote_order, bid, ask, spread, out_of_order
                FROM validated CROSS JOIN frames
            )
            SELECT bar_start_utc, timeframe_minutes,
                bar_start_utc + INTERVAL '1 minute' * timeframe_minutes AS bar_end_utc,
                bar_start_utc + INTERVAL '1 minute' * timeframe_minutes AS available_at_utc,
                arg_min(bid, quote_order) AS bid_open, max(bid) AS bid_high,
                min(bid) AS bid_low, arg_max(bid, quote_order) AS bid_close,
                arg_min(ask, quote_order) AS ask_open, max(ask) AS ask_high,
                min(ask) AS ask_low, arg_max(ask, quote_order) AS ask_close,
                arg_min(spread, quote_order) AS spread_open, arg_max(spread, quote_order) AS spread_close,
                min(spread) AS spread_min, max(spread) AS spread_max,
                avg(spread) AS spread_mean, median(spread) AS spread_median,
                count(*) AS tick_count, bool_or(out_of_order) AS flagged_order,
                TRUE AS calendar_unverified
            FROM binned GROUP BY bar_start_utc, timeframe_minutes
            ORDER BY timeframe_minutes, bar_start_utc
        ) TO ? (FORMAT PARQUET, COMPRESSION ZSTD)
    """, [str(layers["processed"])])
    transform_seconds = time.monotonic() - started
    transform_peak_mib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    conn.read_parquet(str(layers["processed"])).create_view("bars")
    manifests = {layer: layer_manifest(path) for layer, path in layers.items()}
    same_payload, same_stamp, varied_stamp = conn.execute("""
        WITH grouped AS (
            SELECT timestamp_utc, bid, ask, count(*) AS n FROM normalized GROUP BY ALL
        ), by_stamp AS (
            SELECT sum(n) AS n, count(*) AS different_quotes FROM grouped GROUP BY timestamp_utc
        )
        SELECT sum(n - different_quotes), sum(n - 1),
            count(*) FILTER (WHERE different_quotes > 1) FROM by_stamp
    """).fetchone()
    summaries = conn.execute("""
        WITH history AS (
            SELECT timestamp_utc AS t, archive_order, source_sequence, bid, ask,
                lag(timestamp_utc) OVER w AS prev, lag(bid) OVER w AS prev_bid, lag(ask) OVER w AS prev_ask
            FROM validated WINDOW w AS (ORDER BY timestamp_utc, archive_order, source_sequence)
        ), with_boundaries AS (
            SELECT *, CASE WHEN t-prev >= INTERVAL '60 seconds' OR
                bid IS DISTINCT FROM prev_bid OR ask IS DISTINCT FROM prev_ask THEN t END AS new_run
            FROM history
        ), grouped AS (
            SELECT *, max(new_run) OVER (ORDER BY t, archive_order, source_sequence ROWS UNBOUNDED PRECEDING) AS stale_start
            FROM with_boundaries
        )
        SELECT DISTINCT ON (stale_start) stale_start, t AS detected_at
        FROM grouped WHERE t-stale_start >= INTERVAL '5 minutes' ORDER BY stale_start, t
    """).fetchall()
    tick_gaps = conn.execute("""
        WITH stamps AS (
            SELECT timestamp_utc AS t, lag(timestamp_utc) OVER (ORDER BY timestamp_utc) AS prev
            FROM validated
        )
        SELECT prev, t, epoch(t-prev) FROM stamps
        WHERE t-prev >= INTERVAL '60 seconds' ORDER BY prev
    """).fetchall()
    spreads = conn.execute(
        "SELECT quantile_cont(spread::DOUBLE, [0.5, 0.95, 0.99, 1.0]) FROM validated"
    ).fetchone()[0]
    frequency = conn.execute("""
        SELECT quantile_cont(tick_count::DOUBLE, [0.5, 0.95, 0.99, 1.0])
        FROM bars WHERE timeframe_minutes = 1
    """).fetchone()[0]
    return {
        "archive_count": archive_count, "outside_count": outside_count, "unlocated": unlocated,
        "invalid_records": invalid_records + unlocated + negative + nonpositive,
        "out_of_order": disorder, "negative": negative, "zero": zero,
        "same_payload": same_payload, "same_stamp": same_stamp, "varied_stamp": varied_stamp,
        "stale": summaries, "tick_gaps": tick_gaps, "spreads": spreads, "frequency": frequency,
        "manifests": manifests, "processing_seconds": transform_seconds, "peak_mib": transform_peak_mib,
        "elapsed_seconds": time.monotonic() - started,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--month", choices=TICK_PILOTS, required=True)
    args = parser.parse_args()
    root = args.data_root.resolve()
    month = args.month
    output = args.output.resolve()
    cfg = config.load(config.DEFAULT)
    store = RawStore(root, "histdata", "XAUUSD", "tick", cfg,
                     Calendar("histdata", cfg["calendar"], instrument="XAUUSD"), "monthly")
    start, end = month_bounds(month)
    inventory = list(store.inventory(partitions("histdata", "tick", start, end, "monthly")))
    if any(item["status"] not in GOOD for item in inventory):
        raise SystemExit("complete source partitions required for this diagnostic scan")
    with tempfile.TemporaryDirectory(dir=root, prefix="tick-qualification-") as folder:
        scratch = Path(folder)
        settings = {"threads": "1", "memory_limit": "1200MB", "temp_directory": str(scratch / "spill"),
                    "preserve_insertion_order": "true"}
        with duckdb.connect(str(scratch / "scratch.duckdb"), config=settings) as conn:
            details = run_scan(conn, store, inventory, start, end, scratch, cfg)
        publish(month, output, root, start, end, inventory, cfg, scratch, details)


def publish(month, output, root, start, end, inventory, cfg, scratch, details):
    from datetime import UTC

    from scripts.qualify_histdata_pilots import compare_m1_paths
    from xauusd.data_pipeline.storage import read_json

    m1 = read_json(output / f"{month}-m1-manifests.json")
    paths = [str(root / i["path"]) for i in m1["layers"]["processed"]["files"] if i["timeframe"] == 1]
    labels = ("median", "p95", "p99", "max")
    minute_fields = ("bar_start_utc", "bid_close", "bid_low", "bid_high", "spread_max", "tick_count")
    frame_counts = Counter()
    starts = set()
    findings = []
    daily = []
    with duckdb.connect(config={"threads": "1"}) as conn:
        conn.read_parquet(str(scratch / "processed.parquet")).create_view("p")
        for frame, count, misaligned in conn.execute("""
            SELECT timeframe_minutes, count(*), count(*) FILTER (
                WHERE epoch(bar_start_utc)::BIGINT % (60 * timeframe_minutes) != 0
                OR available_at_utc != bar_end_utc
            ) FROM p GROUP BY timeframe_minutes
        """).fetchall():
            assert misaligned == 0 and frame in FRAMES
            frame_counts[frame] = count
        for row in conn.execute("""
            SELECT bar_start_utc, bid_close, bid_low, bid_high, spread_max, tick_count
            FROM p WHERE timeframe_minutes = 1 ORDER BY bar_start_utc
        """).fetchall():
            stamp = row[0].replace(tzinfo=UTC)
            if daily and daily[-1]["bar_start_utc"].date() != stamp.date():
                findings.extend(report.diagnostics(daily, cfg["diagnostics"]))
                daily.clear()
            daily.append(dict(zip(minute_fields, (stamp, *row[1:]), strict=True)))
            starts.add(stamp)
        findings.extend(report.diagnostics(daily, cfg["diagnostics"]))
        compare_m1_paths(conn, paths, str(scratch / "processed.parquet"), month, output, tick_frame_filter=True)
    gaps = observe_gaps(start, end, starts, cfg["investigate_gap_minutes"])
    flags = Counter(code for _, code in findings)
    report_seconds = details["elapsed_seconds"] - details["processing_seconds"]
    result = {
        "month": month, "kind": "tick", "method": "columnar qualification diagnostic",
        "validation_scope": ("Diagnostic parse and price/spread checks. "
                             "Out-of-order and repeated quotes are kept and flagged for investigation."),
        "requested_utc": [start, end], "actual_first_m1_utc": min(starts, default=None),
        "actual_last_m1_utc": max(starts, default=None),
        "raw_archive_records_scanned": details["archive_count"], "outside_requested_window": details["outside_count"],
        "parsed_record_count": details["manifests"]["normalized"]["rows"],
        "validated_record_count": details["manifests"]["validated"]["rows"],
        "invalid_record_count": details["invalid_records"], "timestamp_unlocated_count": details["unlocated"],
        "duplicate_count": details["same_payload"], "conflicting_duplicate_count": None,
        "same_timestamp_extra_rows": details["same_stamp"],
        "timestamps_with_multiple_bid_ask_pairs": details["varied_stamp"],
        "out_of_order_count": details["out_of_order"], "invalid_ohlc_count": None, "timestamp_misalignment": 0,
        "negative_spread_count": details["negative"], "zero_spread_count": details["zero"],
        "missing_archive_count": sum(item["status"] not in GOOD for item in inventory),
        "observed_m1": len(starts),
        "verified_expected_active_minutes": None, "calendar_unverified_minutes": int((end-start) // MINUTE),
        "missing_active_minutes": None, "monthly_missing_ratio": None, "maximum_unexpected_gap_minutes": None,
        "observed_no_bar_minutes": int((end-start) // MINUTE) - len(starts),
        "largest_observed_no_bar_run_minutes": max((g["minutes"] for g in gaps), default=None),
        "observed_gap_length_histogram": Counter(str(g["minutes"]) for g in gaps),
        "price_anomaly_count": flags["extreme_return"] + flags["abnormal_range"],
        "price_anomaly_distinct_minutes": len({s for s, f in findings if f in ("extreme_return", "abnormal_range")}),
        "diagnostic_counts": flags, "stale_tick_quote_period_count": len(details["stale"]),
        "tick_spread_distribution": dict(zip(labels, details["spreads"], strict=True)),
        "tick_frequency_distribution": dict(zip(labels, details["frequency"], strict=True)),
        "aligned_processed_rows": frame_counts, "acceptance_verdict": "NOT VERIFIED",
        "processing_seconds": round(details["processing_seconds"], 3),
        "processing_peak_rss_mib": round(details["peak_mib"], 3),
        "diagnostics_and_checksums_seconds": round(report_seconds, 3),
        "layer_bytes": {name: item["bytes"] for name, item in details["manifests"].items()},
    }
    write_json(output / f"{month}-tick-scan-metrics.json", result)
    write_json(output / f"{month}-tick-scan-gaps.json", {
        "month": month, "kind": "tick", "gaps": gaps, "findings": findings,
        "stale_tick_quote_periods": [{"start": a.replace(tzinfo=UTC), "detected_at": b.replace(tzinfo=UTC)}
                                     for a, b in details["stale"]],
        "tick_gap_intervals": [{"start": a.replace(tzinfo=UTC), "end": b.replace(tzinfo=UTC), "seconds": length,
                                "schedule": "UNKNOWN"} for a, b, length in details["tick_gaps"]],
    })
    write_json(output / f"{month}-tick-scan-manifests.json", {
        "month": month, "provider": "histdata", "instrument": "XAUUSD", "kind": "tick",
        "method": "columnar qualification diagnostic", "requested_utc": [start, end],
        "raw_inventory": inventory, "layers": details["manifests"], "calendar_version": cfg["calendar_version"],
    })
    print(month, "vectors", result["parsed_record_count"], "rows", result["processing_seconds"], "seconds", flush=True)


if __name__ == "__main__":
    main()
