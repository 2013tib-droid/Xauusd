"""Private diagnostic replay for HDR2 exports. This module cannot publish accepted data."""

from collections import Counter
from contextlib import ExitStack
import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from itertools import groupby
import math
import os

from scripts.hdr2_evidence import clock_for
from scripts.mt5_history_export import (
    FIELDS, SCHEMA, atomic_json, checkpoint, epoch_ms, jobs, plan_digest, private_root, read_json,
    sha256, utc_iso, verify_chain, verify_checkpoint, writer_lock,
)

MINUTE = 60_000
SIDES = ("bid", "ask")
OHLC = ("open", "high", "low", "close")
BARS = ("start_utc", "available_at_utc", *(f"{side}_{field}" for side in SIDES for field in OHLC),
        "observed_ticks", "expected_minutes", "coverage_status")


def verified_csv(path, digest, size, required):
    if path.stat().st_size != size or sha256(path) != digest:
        raise ValueError(f"Raw fingerprint mismatch for {path.name}")
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not required.issubset(reader.fieldnames or ()):
            raise ValueError(f"Unexpected raw schema in {path.name}")
        yield from reader


def mt5_sources(root, kind, stats):
    plan = read_json(root / "plan.json")
    if plan.get("schema") != SCHEMA:
        raise ValueError("Unsupported acquisition plan version")
    verify_chain(root, plan)
    evidence = plan.get("evidence", {})
    plan_hash = plan_digest(plan)
    for key, product, start, end in jobs(plan):
        if product != kind:
            continue
        marker = checkpoint(root, key)
        if not marker.exists():
            stats["unattempted_chunks"] += 1
            continue
        entry = read_json(marker)
        verify_checkpoint(root, key, entry, kind, start, end, evidence, plan_hash)
        mapping = clock_for(evidence, start, end)
        if entry["status"] == "CALENDAR_CLOSED":
            stats["calendar_closed_chunks"] += 1
            continue
        if entry["status"] != "OBSERVED":
            stats["non_observed_chunks"] += 1
        if not mapping:
            stats["unmapped_chunks"] += 1
        stats["unexpected_excluded_rows"] += entry.get("unexpected_excluded_rows", 0)
        stats["attempt_unexpected_excluded_rows"] += sum(
            attempt.get("unexpected_excluded_rows", 0) for attempt in entry["attempts"])
        stats["inclusive_upper_bound_rows"] += entry.get("inclusive_upper_bound_rows", 0)
        stats["excluded_rows"] += entry.get("excluded_rows", 0)
        if not mapping or entry["status"] not in {"OBSERVED", "STABLE_COVERAGE_UNKNOWN"}:
            continue
        if (entry["history_sync"] != "VERIFIED_STABLE" or entry["clock_basis"] != "EVIDENCE_MAPPED"
                or entry.get("clock_evidence") != mapping["evidence"]):
            raise ValueError("Chunk lacks stability or clock evidence")
        yield (root / "raw" / entry["file"], entry["sha256"], entry["bytes"], entry["row_count"],
               entry["first_source_epoch_ms"], entry["last_source_epoch_ms"], epoch_ms(start), epoch_ms(end),
               mapping["source_offset_minutes"] * MINUTE, entry)


def jforex_sources(root, stats):
    request = dict(line.split("=", 1) for line in (root / "request.txt").read_text(
        encoding="utf-8").splitlines())
    store = root.with_name(root.name + ".jforex-commitment")
    if "stage" in request or store.exists() or store.is_symlink():
        from scripts.windows.inventory import inventory
        inventory(root, "jforex", audit=False)
    manifest = root / "session.txt"
    session = dict(line.split("=", 1) for line in manifest.read_text(
        encoding="utf-8").splitlines()) if request.get("schema") == "2" else {}
    if (session.get("schema"), session.get("source"), session.get("instrument"), session.get("session_id")) != (
            "2", "Dukascopy/JForex", "XAU/USD", request.get("session_id")) or session.get("environment") not in {
            "DEMO", "LIVE"}:
        raise ValueError("Missing R1 JForex session provenance")
    if sha256(manifest) != request.get("session_sha256"):
        raise ValueError("JForex session fingerprint mismatch")
    start = epoch_ms(datetime.fromisoformat(request["start"]))
    limit = epoch_ms(datetime.fromisoformat(request["end_exclusive"]))
    span = int(request["chunk_ms"])
    if (request["source"], request["symbol"], span) != ("JForex", "XAU/USD", 3_600_000):
        raise ValueError("Unexpected JForex source or request format")
    if start >= limit or (start % MINUTE or limit % MINUTE):
        raise ValueError("Invalid JForex request bounds")
    expected = set()
    for lower in range(start, limit, span):
        upper = min(lower + span, limit)
        marker = root / f"{lower:013d}_{upper:013d}.receipt"
        expected.add(marker)
        if not marker.is_file():
            stats["unattempted_chunks"] += 1
            continue
        start, end, count, first, last, size, digest, state, errors, excluded, interruptions = (
            marker.read_text(encoding="utf-8").strip().split(","))
        stats["history_api_errors"] += int(errors)
        stats["unexpected_excluded_rows"] += int(excluded)
        stats["interrupted_attempts"] += int(interruptions) + int(state == "IN_PROGRESS")
        start, end, count, size = map(int, (start, end, count, size))
        if (start, end) != (lower, upper):
            raise ValueError("JForex receipt does not match the planned bounds")
        if state != "OBSERVED":
            stats["non_observed_chunks"] += 1
        if state not in {"OBSERVED", "EMPTY_UNCLASSIFIED", "UNEXPECTED_OUT_OF_WINDOW_ROWS"}:
            continue
        yield (marker.with_suffix(".csv"), digest, size, count, int(first) if first else None,
               int(last) if last else None, start, end, 0, None)
    if set(root.glob("*.receipt")) - expected:
        raise ValueError("Unexpected JForex receipts in request directory")


def read_chunk(item, source, kind, cutoff, stats):
    path, digest, size, count, first, last, start, end, offset, entry = item
    required = FIELDS[kind] | {"source_epoch_ms"} if source == "mt5" else {
        "epoch_ms", "bid", "ask", "bid_volume", "ask_volume",
    }
    rows = []
    observed = inclusive = unexpected = returned = 0
    actual_first = actual_last = previous = None
    for sequence, row in enumerate(verified_csv(path, digest, size, required), 1):
        if source == "jforex":
            stamp = int(row["epoch_ms"])
        elif kind == "tick":
            stamp = int(row["time_msc"])
        else:
            stamp = int(row["time"]) * 1000
        returned += 1
        source_stamp = stamp
        if source == "mt5":
            if int(row["time"]) != stamp // 1000 or int(row["source_epoch_ms"]) != stamp:
                stats["invalid_timestamps"] += 1
            stamp -= offset
            if stamp == end:
                inclusive += 1
                continue
            if not start <= stamp < end:
                unexpected += 1
                continue
        observed += 1
        actual_first = source_stamp if actual_first is None else min(actual_first, source_stamp)
        actual_last = source_stamp if actual_last is None else max(actual_last, source_stamp)
        if cutoff is not None and stamp >= cutoff:
            continue
        stats["raw_rows"] += 1
        if not start <= stamp < end or (kind == "m1" and stamp % MINUTE):
            stats["invalid_timestamps"] += 1
            continue
        if previous is not None and stamp < previous:
            stats["timestamp_regressions"] += 1
        previous = stamp
        signature = tuple(row[field] for field in sorted(required))
        try:
            values = tuple(Decimal(row[field]) for field in (SIDES if kind == "tick" else OHLC))
            if not all(value.is_finite() and value > 0 for value in values):
                raise InvalidOperation
            if kind == "tick" and values[1] < values[0]:
                stats["crossed_quotes"] += 1
                continue
            if kind == "m1" and not (values[2] <= min(values[0], values[3])
                                      <= max(values[0], values[3]) <= values[1]):
                raise InvalidOperation
        except (InvalidOperation, TypeError):
            stats["invalid_prices"] += 1
            continue
        sizes = (row["bid_volume"], row["ask_volume"]) if source == "jforex" else ("", "")
        rows.append((stamp, sequence, values, signature, sizes))
    if (observed, actual_first, actual_last) != (count, first, last):
        raise ValueError(f"Raw count or extent mismatch for {path.name}")
    if entry and (returned, inclusive, unexpected) != (
            entry["returned_rows"], entry["inclusive_upper_bound_rows"], entry["unexpected_excluded_rows"]):
        raise ValueError(f"Raw exclusion count mismatch for {path.name}")
    rows.sort(key=lambda row: row[:2])
    return rows


def normalized_rows(items, source, kind, cutoff, stats, writer):
    for item in items:
        path = item[0]
        rows = read_chunk(item, source, kind, cutoff, stats)
        for stamp, same_time in groupby(rows, key=lambda row: row[0]):
            group = list(same_time)
            signatures = {row[3] for row in group}
            stats["repeated_timestamp_rows"] += len(group) - 1
            stats["exact_repeated_rows"] += len(group) - len(signatures)
            stats["distinct_payload_timestamp_groups"] += int(len(signatures) > 1)
            if kind == "m1":
                # OHLC conflicts are unresolved. Distinct metadata on identical OHLC stays visible.
                if len({row[2] for row in group}) > 1:
                    stats["conflicting_m1_groups"] += 1
                    continue
                group = group[:1]
            for _, sequence, prices, _, sizes in group:
                writer.writerow((utc_iso(stamp), path.name, sequence, *prices, *sizes)
                                if kind == "tick" else (utc_iso(stamp), path.name, sequence, *prices))
                yield stamp, prices


def ticks_to_minutes(rows, stats):
    previous_price = previous_minute = previous_tick = None
    unchanged_start = min_spread = max_spread = None
    for minute, group in groupby(rows, key=lambda row: row[0] // MINUTE * MINUTE):
        first = high = low = last = None
        count = 0
        for stamp, pair in group:
            if previous_tick is not None:
                stats["longest_intertick_gap_ms"] = max(
                    stats["longest_intertick_gap_ms"], stamp - previous_tick)
            if pair == previous_price:
                stats["unchanged_pair_ticks"] += 1
                stats["longest_unchanged_pair_ms"] = max(
                    stats["longest_unchanged_pair_ms"], stamp - unchanged_start)
                if previous_tick // MINUTE != minute // MINUTE:
                    stats["unchanged_pair_across_minute_boundary"] += 1
            else:
                unchanged_start = stamp
            previous_price, previous_tick = pair, stamp
            spread = pair[1] - pair[0]
            min_spread = spread if min_spread is None else min(min_spread, spread)
            max_spread = spread if max_spread is None else max(max_spread, spread)
            stats["zero_spread_ticks"] += int(spread == 0)
            first = pair if first is None else first
            high = pair if high is None else tuple(map(max, zip(high, pair)))
            low = pair if low is None else tuple(map(min, zip(low, pair)))
            last = pair
            count += 1
        if previous_minute is not None:
            missing = (minute - previous_minute) // MINUTE - 1
            stats["observed_interior_gap_minutes"] += missing
            stats["unclassified_interior_gaps_ge_5m"] += int(missing >= 5)
        previous_minute = minute
        yield minute, tuple(zip(first, high, low, last)), count
    if min_spread is not None:
        stats["observed_spread_usd_min"] = float(min_spread)
        stats["observed_spread_usd_max"] = float(max_spread)


def write_bars(minutes, writers, cutoff, stats, gap_writer):
    active = {}
    previous = None
    first_minute = last_minute = None
    for minute, candles, count in minutes:
        if cutoff is not None and minute + MINUTE > cutoff:
            break
        first_minute = minute if first_minute is None else first_minute
        last_minute = minute
        if previous is not None:
            prior_minute, prior_close = previous
            if minute > prior_minute + MINUTE:
                gap_writer.writerow((utc_iso(prior_minute + MINUTE), utc_iso(minute),
                                     (minute - prior_minute) // MINUTE - 1, "UNKNOWN"))
            if minute - prior_minute == MINUTE:
                change = abs(candles[0][3] / prior_close - 1)
                stats["largest_abs_adjacent_m1_bid_return"] = max(
                    stats["largest_abs_adjacent_m1_bid_return"], float(change))
                stats["adjacent_m1_bid_returns_ge_1pct"] += int(change >= Decimal("0.01"))
        previous = minute, candles[0][3]
        for frame, writer in writers.items():
            span = frame * MINUTE
            start = minute // span * span
            prior = active.get(frame)
            if prior and prior[0] == start:
                _, previous_candles, previous_count = prior
                candles_for_frame = tuple(
                    (old[0], max(old[1], new[1]), min(old[2], new[2]), new[3])
                    for old, new in zip(previous_candles, candles)
                )
                active[frame] = start, candles_for_frame, previous_count + count
            else:
                if prior:
                    emit_bar(writer, span, cutoff, *prior)
                active[frame] = start, candles, count
    for frame, entry in active.items():
        emit_bar(writers[frame], frame * MINUTE, cutoff, *entry)
    return first_minute, last_minute


def emit_bar(writer, span, cutoff, start, candles, count):
    end = start + span
    if cutoff is None or end <= cutoff:
        writer.writerow((utc_iso(start), utc_iso(end), *(value for side in candles for value in side),
                         count, "", "CALENDAR_UNVERIFIED"))


def comparable(path, key, value_fields):
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            yield row[key], tuple(Decimal(row[field]) for field in value_fields)


def compare(left, right, frame):
    a, b = next(left, None), next(right, None)
    result = {"shared": 0, "left_only": 0, "right_only": 0, "different_ohlc": 0,
              "max_abs_ohlc_difference": None, "max_difference_start_utc": None,
              "adjacent_return_pairs": 0, "adjacent_close_return_correlation": None,
              "feed_independence_verified": False}
    prior = None
    x_sum = y_sum = xx = yy = xy = 0.0
    while a is not None or b is not None:
        if a is None or (b is not None and b[0] < a[0]):
            result["right_only"] += 1
            b = next(right, None)
            prior = None
        elif b is None or a[0] < b[0]:
            result["left_only"] += 1
            a = next(left, None)
            prior = None
        else:
            result["shared"] += 1
            delta = float(max(abs(x - y) for x, y in zip(a[1], b[1])))
            result["different_ohlc"] += int(delta != 0)
            if result["max_abs_ohlc_difference"] is None or delta > result["max_abs_ohlc_difference"]:
                result["max_abs_ohlc_difference"] = delta
                result["max_difference_start_utc"] = a[0]
            if prior and epoch_ms(datetime.fromisoformat(a[0])) - prior[0] == frame * MINUTE:
                x, y = float(a[1][-1] / prior[1] - 1), float(b[1][-1] / prior[2] - 1)
                x_sum += x
                y_sum += y
                xx += x * x
                yy += y * y
                xy += x * y
                result["adjacent_return_pairs"] += 1
            prior = epoch_ms(datetime.fromisoformat(a[0])), a[1][-1], b[1][-1]
            a, b = next(left, None), next(right, None)
    union = result["shared"] + result["left_only"] + result["right_only"]
    result["jaccard"] = result["shared"] / union if union else None
    n = result["adjacent_return_pairs"]
    x_var, y_var = n * xx - x_sum * x_sum, n * yy - y_sum * y_sum
    if n > 1 and x_var > 0 and y_var > 0:
        result["adjacent_close_return_correlation"] = max(-1, min(1, (n * xy - x_sum * y_sum)
                                                                 / math.sqrt(x_var * y_var)))
    return result


def run_replay(args, root, out):
    cutoff = epoch_ms(args.cutoff) if args.cutoff else None
    if args.source == "mt5":
        plan = read_json(root / "plan.json")
        if plan.get("schema") != SCHEMA:
            raise ValueError("Unsupported MT5 acquisition schema; preserve legacy exports separately")
        end = plan.get("end")
    else:
        request = dict(line.split("=", 1) for line in (root / "request.txt").read_text(
            encoding="utf-8").splitlines())
        end = request["end_exclusive"]
    if end:
        request_end = epoch_ms(datetime.fromisoformat(end))
        cutoff = min(cutoff, request_end) if cutoff is not None else request_end
    tick_stats, chart_stats = Counter(), Counter()
    (out / "normalized").mkdir(exist_ok=True)
    (out / "derived").mkdir(exist_ok=True)
    files = {}

    def new_writer(stack, name, header):
        final = out / name
        stage = final.with_suffix(".csv.part")
        files[final] = stage
        writer = csv.writer(stack.enter_context(stage.open("w", encoding="utf-8", newline="")),
                            lineterminator="\n")
        writer.writerow(header)
        return writer

    with ExitStack() as stack:
        if args.source == "mt5":
            tick_inputs = mt5_sources(root, "tick", tick_stats)
            chart_inputs = mt5_sources(root, "m1", chart_stats)
        else:
            tick_inputs = jforex_sources(root, tick_stats)
            chart_inputs = ()
        norm = new_writer(stack, "normalized/ticks.csv",
                          ("timestamp_utc", "source_file", "source_row", *SIDES, "bid_size", "ask_size"))
        chart = new_writer(stack, "normalized/chart_m1.csv",
                           ("timestamp_utc", "source_file", "source_row", *OHLC))
        writers = {frame: new_writer(stack, f"derived/m{frame}.csv", BARS) for frame in (1, 5, 15)}
        gap_writer = new_writer(stack, "derived/interior_gaps.csv",
                                ("start_utc", "end_exclusive_utc", "minutes", "calendar_state"))
        ticks = normalized_rows(tick_inputs, args.source, "tick", cutoff, tick_stats, norm)
        first, last = write_bars(ticks_to_minutes(ticks, tick_stats), writers, cutoff, tick_stats, gap_writer)
        for _ in normalized_rows(chart_inputs, args.source, "m1", cutoff, chart_stats, chart):
            pass
    for final, stage in files.items():
        os.replace(stage, final)
    tick_basis = tuple(f"bid_{side}" for side in OHLC)
    mt5_meta = read_json(root / "preflight.json") if args.source == "mt5" else {}
    chart_basis = mt5_meta.get("chart_price_basis_reported", "unknown")
    chart_comparison = None
    if chart_basis == "bid" and tick_stats["raw_rows"] and chart_stats["raw_rows"]:
        chart_comparison = compare(comparable(out / "derived/m1.csv", "start_utc", tick_basis),
                                   comparable(out / "normalized/chart_m1.csv", "timestamp_utc", OHLC), 1)
    cross = {}
    if args.reference:
        reference = private_root(args.reference)
        reference_summary = read_json(reference / "diagnostic_summary.json")
        if reference_summary.get("schema") != SCHEMA:
            raise ValueError("Use R1 replay output as a UTC comparison reference")
        for frame in (5, 15):
            relative = f"derived/m{frame}.csv"
            if sha256(reference / relative) != reference_summary["fingerprints"].get(relative):
                raise ValueError("Reference fingerprint mismatch")
            cross[f"M{frame}"] = compare(comparable(out / relative, "start_utc", tick_basis),
                                        comparable(reference / relative, "start_utc", tick_basis), frame)
    serious = ("timestamp_regressions", "invalid_timestamps", "invalid_prices", "crossed_quotes",
               "conflicting_m1_groups", "non_observed_chunks", "unattempted_chunks",
               "unmapped_chunks", "unexpected_excluded_rows", "attempt_unexpected_excluded_rows",
               "history_api_errors", "interrupted_attempts")
    fingerprints = {str(path.relative_to(out)): sha256(path) for path in files}
    return {"schema": SCHEMA, "source": args.source, "qualification": "DIAGNOSTIC_ONLY", "calendar_verified": False,
            "missing_ratio": None, "phase_04_authorized": False, "cutoff_utc": args.cutoff.isoformat() if args.cutoff else None,
            "first_derived_minute_utc": utc_iso(first) if first is not None else None,
            "last_derived_minute_utc": utc_iso(last) if last is not None else None,
            "ticks": dict(tick_stats), "chart_m1": dict(chart_stats), "chart_price_basis": chart_basis,
            "chart_vs_tick_bid_m1": chart_comparison, "cross_source": cross,
            "fingerprints": fingerprints, "diagnostic_checks_ok": bool(tick_stats["raw_rows"]
                or chart_stats["raw_rows"]) and not any(
                stats[key] for stats in (tick_stats, chart_stats) for key in serious)}


def validate(args):
    root, out = private_root(args.input), private_root(args.output)
    if not root.is_dir() or root == out or root in out.parents or out in root.parents:
        raise ValueError("Use an existing input and a separate private output directory")
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    with ExitStack() as stack:
        # Stop the external JForex strategy before replay.
        if args.source == "mt5":
            stack.enter_context(writer_lock(root))
        stack.enter_context(writer_lock(out))
        (out / "diagnostic_summary.json").unlink(missing_ok=True)
        result = run_replay(args, root, out)
        atomic_json(out / "diagnostic_summary.json", result)
    return result
