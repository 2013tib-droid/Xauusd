import csv
from collections import Counter, defaultdict
from itertools import pairwise
from math import floor, isfinite
from statistics import median

import duckdb

from .calendar import ACTIVE, CLOSURES
from .ingest import GOOD
from .schema import DAY, MINUTE, floor as align, intervals, utc
from .storage import atomic, read_table, write_json


def percentile(values, q):
    if not values:
        return None
    values = sorted(values)
    index = (len(values) - 1) * q
    low = floor(index)
    return values[low] + (values[min(low + 1, len(values) - 1)] - values[low]) * (index - low)


def robust_outliers(series, multiplier, absolute_floor):
    if not series:
        return []
    center = median(value for _, value in series)
    mad = median(abs(value - center) for _, value in series)
    threshold = max(absolute_floor, multiplier * 1.4826 * mad)
    return [time for time, value in series if abs(value - center) > threshold]


def diagnostics(candles, settings):
    samples = defaultdict(list)
    findings = []
    stale_start = None
    for previous, current in pairwise(candles):
        stamp = current["bar_start_utc"]
        if stamp - previous["bar_start_utc"] != MINUTE:
            stale_start = None
            continue
        delta = float(current["bid_close"] / previous["bid_close"] - 1)
        samples["extreme_return"].append((stamp, delta))
        if current["bid_close"] == previous["bid_close"]:
            stale_start = stale_start or previous["bar_start_utc"]
            if stamp - stale_start >= MINUTE * settings["stale_minutes"]:
                findings.append((stamp, "repeated_unchanged_close"))
        else:
            stale_start = None
    for candle in candles:
        stamp = candle["bar_start_utc"]
        samples["abnormal_range"].append((stamp, float(candle["bid_high"] - candle["bid_low"])))
        if candle["spread_max"] is not None:
            samples["extreme_spread"].append((stamp, float(candle["spread_max"])))
            samples["abnormal_quote_frequency"].append((stamp, candle["tick_count"]))
    floors = {"extreme_return": "return_floor", "abnormal_range": "range_floor",
              "extreme_spread": "spread_floor", "abnormal_quote_frequency": "frequency_floor"}
    for metric, entries in samples.items():
        findings.extend((stamp, metric) for stamp in robust_outliers(
            entries, settings["mad_multiplier"], settings[floors[metric]],
        ))
    return sorted(findings)


def tick_diagnostics(run):
    if run.store.kind != "tick":
        return [], []
    settings = run.config["diagnostics"]
    previous, stale_start, stale_reported = None, None, False
    stale, gaps = [], []
    for entry in run.load("validated")["files"]:
        for batch in read_table(run.store.root, entry).to_batches(max_chunksize=8192):
            for row in batch.select(["timestamp_utc", "bid", "ask"]).to_pylist():
                stamp = row["timestamp_utc"]
                if previous:
                    old = previous["timestamp_utc"]
                    seconds = (stamp - old).total_seconds()
                    if seconds >= settings["tick_gap_seconds"]:
                        calendar = {run.calendar.state(t) for t in intervals(
                            align(old, 1), align(stamp, 1) + MINUTE, MINUTE,
                        )}
                        if not calendar <= CLOSURES:
                            gaps.append({"start": old, "end": stamp, "seconds": seconds,
                                         "schedule": "active" if calendar <= ACTIVE else "mixed_or_unknown"})
                        stale_start, stale_reported = None, False
                    elif row["bid"] == previous["bid"] and row["ask"] == previous["ask"]:
                        stale_start = stale_start or old
                        if not stale_reported and stamp - stale_start >= settings["stale_minutes"] * MINUTE:
                            stale.append({"start": stale_start, "detected_at": stamp})
                            stale_reported = True
                    else:
                        stale_start, stale_reported = None, False
                previous = row
    return stale, gaps


def compare(left_paths, right_paths, divergence):
    # Input is M1 from two distinct provider manifests. Compare completed UTC
    # intervals on bid close, with consecutive aligned-minute returns only.
    def scan(connection, name, paths):
        connection.read_parquet([str(path) for path in paths], hive_partitioning=False).create_view(name + "_raw")
        connection.execute(f"CREATE VIEW {name} AS SELECT * FROM {name}_raw "
                           "WHERE NOT list_contains(quality_flags, 'partial_cutoff') "
                           "AND NOT list_contains(quality_flags, 'unexpected_closed_session_activity')")

    with duckdb.connect() as conn:
        scan(conn, "left_feed", left_paths)
        scan(conn, "right_feed", right_paths)
        counts = conn.execute("select (select count(*) from left_feed), "
                              "(select count(*) from right_feed)").fetchone()
        result = conn.execute("""
            WITH pairs AS (
                SELECT a.bar_start_utc AS stamp, a.bid_close::DOUBLE AS a, b.bid_close::DOUBLE AS b,
                       lag(a.bid_close::DOUBLE) OVER w AS pa, lag(b.bid_close::DOUBLE) OVER w AS pb,
                       lag(a.bar_start_utc) OVER w AS prev
                FROM left_feed a JOIN right_feed b USING (bar_start_utc)
                WINDOW w AS (ORDER BY a.bar_start_utc)
            )
            SELECT count(*), median(abs(a-b)), quantile_cont(abs(a-b), 0.95),
                   quantile_cont(abs(a-b), 0.99),
                   corr(CASE WHEN stamp-prev=INTERVAL '1 minute' THEN a/pa-1 END,
                        CASE WHEN stamp-prev=INTERVAL '1 minute' THEN b/pb-1 END)
            FROM pairs
        """).fetchone()
        periods = conn.execute("""
            SELECT a.bar_start_utc, abs(a.bid_close-b.bid_close) AS difference
            FROM left_feed a JOIN right_feed b USING (bar_start_utc)
            WHERE abs(a.bid_close-b.bid_close) > ? ORDER BY 1
        """, [divergence]).fetchall()
        spread = {}
        for feed in ("left_feed", "right_feed"):
            spread[feed] = conn.execute(
                f"SELECT quantile_cont(spread_close::DOUBLE, [0.5, 0.95, 0.99]) FROM {feed}"
            ).fetchone()[0]
    return {"price_basis": "bid_close", "matched": result[0],
            "matched_timestamp_ratio": result[0] / (sum(counts) - result[0]) if sum(counts) else None,
            "median_absolute_price_difference": result[1], "p95_absolute_price_difference": result[2],
            "p99_absolute_price_difference": result[3], "return_correlation": result[4] if result[4] is not None and isfinite(result[4]) else None,
            "spread_close_percentiles": spread, "unexpected_divergence_minutes": periods}


def coverage_row(counter):
    expected = counter["expected_active_minutes"]
    missing = counter["missing_m1"]
    return {**dict(counter), "expected_active_minutes": expected,
            "observed_m1": counter["observed_m1"], "missing_m1": missing,
            "calendar_unverified_minutes": counter["calendar_unverified_minutes"],
            "missing_ratio": missing / expected if expected else None}


def summarize(run, reference=None):
    manifest = run.load("processed")
    normalized = run.load("normalized")
    validated = run.load("validated")
    monthly = defaultdict(Counter)
    entries = {utc(e["day"]): e for e in manifest["files"] if e["timeframe"] == 1}
    raw = run.inventory
    start = align(run.start, 1)
    raw_index = 0
    findings, spread, gaps = [], [], []
    first, last, gap_start, gap_kind = None, None, None, None

    def close_gap(end):
        if gap_start is not None:
            gaps.append({"start": gap_start, "end": end,
                         "minutes": int((end - gap_start) // MINUTE), "status": gap_kind})

    for day in intervals(align(start, 1440), run.end, DAY):
        candles = read_table(run.store.root, entries[day]).to_pylist() if day in entries else []
        observed = {c["bar_start_utc"]: c for c in candles if "partial_cutoff" not in c["quality_flags"]}
        findings.extend(diagnostics(list(observed.values()), run.config["diagnostics"]))
        for timestamp in intervals(max(day, start), min(day + DAY, run.end), MINUTE):
            counters = monthly[timestamp.strftime("%Y-%m")]
            state = run.calendar.state(timestamp)
            if timestamp < run.start or timestamp + MINUTE > run.end:
                counters["partial_m1"] += 1
                close_gap(timestamp)
                gap_start, gap_kind = None, None
                continue
            row = observed.get(timestamp)
            counters["expected_active_minutes"] += state in ACTIVE
            counters["calendar_unverified_minutes"] += state == "unknown_schedule"
            counters["scheduled_closure_minutes"] += state in CLOSURES
            counters["observed_m1"] += row is not None
            counters["observed_active_m1"] += row is not None and state in ACTIVE
            counters["missing_m1"] += row is None and state in ACTIVE
            counters["unexpected_closed_activity_minutes"] += row is not None and state in CLOSURES
            if row:
                first = timestamp if first is None else first
                last = timestamp + MINUTE
                if row["spread_close"] is not None:
                    spread.append(float(row["spread_close"]))
            while raw_index < len(raw) and timestamp >= utc(raw[raw_index]["end"]):
                raw_index += 1
            kind = None
            if row is None and state in ACTIVE | {"unknown_schedule"}:
                if raw_index == len(raw) or raw[raw_index]["status"] not in GOOD:
                    kind = "missing_raw_partition"
                elif state == "unexpected_outage":
                    kind = "confirmed_outage"
                elif state in ACTIVE:
                    kind = "no_quote_or_unconfirmed_loss"
                else:
                    kind = "unknown_schedule"
            if kind != gap_kind:
                close_gap(timestamp)
                gap_start, gap_kind = (timestamp if kind else None), kind
    close_gap(run.end.replace(second=0, microsecond=0) if run.end != align(run.end, 1)
              else run.end)
    gaps = [gap for gap in gaps if gap["minutes"] > 0]

    annual, total = defaultdict(Counter), Counter()
    for month, values in monthly.items():
        annual[month[:4]].update(values)
        total.update(values)
    failures = [p for p in raw if p["status"] not in GOOD]
    invalid = normalized["counts"].get("invalid", 0) + validated["counts"].get("quarantine", 0)
    discarded = normalized["counts"].get("discarded_on_partition_error", 0)
    failed_months = [month for month, counts in monthly.items()
                     if counts["missing_m1"] > run.config["max_missing_ratio"] * counts["expected_active_minutes"]]
    qualified = run.config["providers"][run.store.provider]["full_ingestion_qualified"]
    rejected = bool(invalid or failures or failed_months or total["unexpected_closed_activity_minutes"])
    accepted = (qualified and not rejected and not total["calendar_unverified_minutes"]
                and not total["partial_m1"] and bool(first))
    verdict = "ACCEPTED" if accepted else "REJECTED" if rejected and qualified else "NOT VERIFIED"
    cross = None
    if reference:
        if (reference["provider"] == manifest["provider"] or reference["instrument"] != manifest["instrument"]
                or reference["layer"] != "processed"):
            raise ValueError("comparison requires a distinct provider for the same instrument")
        left = [run.store.root / e["path"] for e in entries.values()]
        right = [run.store.root / e["path"] for e in reference["files"] if e["timeframe"] == 1]
        for e in reference["files"]:
            if e["timeframe"] == 1:
                read_table(run.store.root, e)
        if left and right:
            cross = compare(left, right, run.config["diagnostics"]["divergence_usd"])
    stale, tick_gaps = tick_diagnostics(run)
    return {
        "provider": run.store.provider, "instrument": run.store.instrument, "kind": run.store.kind,
        "dataset_version": run.version, "requested_coverage": [run.start, run.end],
        "actual_coverage": [first, last], "calendar_confidence": (
            "calendar_unverified" if total["calendar_unverified_minutes"] else "verified_intervals"),
        **coverage_row(total),
        "duplicate_count": validated["counts"].get("duplicates", 0),
        "conflicting_duplicate_count": validated["counts"].get("conflicts", 0),
        "invalid_record_count": invalid,
        "quarantine_count": invalid, "discarded_records_on_partition_error": discarded,
        "outlier_count": len(findings),
        "retrospective_diagnostics": findings, "stale_quote_periods": stale, "tick_gap_intervals": tick_gaps,
        "spread_available": bool(spread), "spread_percentile_basis": "M1 close",
        "spread_percentiles": {str(q): percentile(spread, q) for q in (0.5, 0.95, 0.99)},
        "maximum_unexpected_gap_minutes": max((gap["minutes"] for gap in gaps
                                               if gap["status"] != "unknown_schedule"), default=0),
        "gaps_to_investigate": [gap for gap in gaps if gap["minutes"] >= run.config["investigate_gap_minutes"]],
        "monthly": {period: coverage_row(counts) for period, counts in sorted(monthly.items())},
        "annual": {period: coverage_row(counts) for period, counts in sorted(annual.items())},
        "failed_months": failed_months, "download_failures": failures,
        "raw_bytes": sum(e.get("bytes", 0) for e in raw),
        "processed_bytes": sum(e["bytes"] for e in manifest["files"]),
        "checksums": {"raw_manifest_sha256": manifest["raw_manifest_sha256"],
                      "processed_logical_sha256": manifest["logical_sha256"],
                      "files": manifest["files"]},
        "reproducibility": "run verify and compare logical hash against an independent replay",
        "cross_provider": cross, "acceptance_verdict": verdict,
        "known_limitations": ["Coverage measures verified active schedule only.",
                              "An empty active minute does not establish a source outage.",
                              "Anomaly flags are retrospective and use UTC-day median/MAD."],
    }


def write_reports(folder, report):
    write_json(folder / "quality.json", report)
    fields = ["period", "expected_active_minutes", "observed_m1", "missing_m1",
              "missing_ratio", "calendar_unverified_minutes"]
    with atomic(folder / "coverage.csv") as temp, temp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows({"period": key, **row} for key, row in report["monthly"].items())
    lines = ["# Kualitas data historis", "", f"Provider {report['provider']}.",
             f"Dataset `{report['dataset_version']}`.", f"Verdict **{report['acceptance_verdict']}**.",
             f"Kalender {report['calendar_confidence']}.",
             f"Observed M1 {report['observed_m1']}.",
             f"Expected active minutes terverifikasi {report['expected_active_minutes']}.",
             f"Menit tanpa jadwal terverifikasi {report['calendar_unverified_minutes']}.",
             f"Invalid atau dikarantina {report['invalid_record_count']}.",
             f"Partisi gagal {len(report['download_failures'])}.", "",
             "Lihat [JSON](quality.json) dan [cakupan bulanan](coverage.csv)."]
    with atomic(folder / "quality.md") as temp:
        temp.write_text("\n".join(lines) + "\n", encoding="utf-8")
