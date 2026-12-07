"""Sanitized receipt projection and diagnostics in the original source coordinates."""

from collections import Counter
import csv
from datetime import datetime
import math
import re

from scripts import mt5_history_export as mt5

HASH = re.compile(r"[0-9a-f]{64}")
MT_STATES = (mt5.FINAL | mt5.EMPTY | mt5.RETRYABLE | set(mt5.SDK_ERRORS.values()) |
             set("CLOCK_UNVERIFIED STABLE_COVERAGE_UNKNOWN UNEXPECTED_OUT_OF_WINDOW_ROWS "
                 "UNATTEMPTED FEED_IDENTITY_CHANGED SESSION_CHANGED UNEXPECTED_BROKER_OR_SERVER "
                 "UNSUPPORTED_PLATFORM MT5_UNAVAILABLE LOCAL_IO_FAILURE INVALID_SYMBOL "
                 "SYMBOL_NOT_VISIBLE UNEXPECTED_INSTRUMENT UNSUPPORTED_ACCOUNT_MODE "
                 "UNEXPECTED_SDK_SCHEMA WORKER_FAILURE WORKER_PROTOCOL_FAILURE".split()))
JF_RAW = {"OBSERVED", "EMPTY_UNCLASSIFIED", "UNEXPECTED_OUT_OF_WINDOW_ROWS"}
JF_STATES = JF_RAW | {"IN_PROGRESS", "HISTORY_API_ERROR", "UNATTEMPTED"}


def numeric(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid numeric receipt field.")
    return value


def fingerprint(path, digest, size=None):
    if (not HASH.fullmatch(digest) or path.resolve() != path or not path.is_file()
            or (size is not None and path.stat().st_size != numeric(size))
            or mt5.sha256(path) != digest):
        raise ValueError("Raw checksum, file path or size mismatch.")


def observed(path, epoch_field, kind, lower, upper, inclusive):
    """Audit source epochs. Candidate gaps and jumps are diagnostics only."""
    stats = Counter()
    stamps = set()
    current_rows = set()
    previous = previous_price = first = last = None
    fields = ("open", "high", "low", "close") if kind == "m1" else ("bid", "ask")
    with path.open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        if not {epoch_field, *fields}.issubset(rows.fieldnames or ()):
            raise ValueError("Raw CSV columns do not match the product.")
        for row in rows:
            stamp = int(row[epoch_field])
            stat = tuple(row.values())
            stats["returned_rows"] += 1
            if previous is not None and stamp < previous:
                stats["timestamp_regressions"] += 1
            if stamp != previous:
                current_rows.clear()
            if stat in current_rows:
                stats["duplicate_rows"] += 1
            elif current_rows:
                stats["distinct_rows_same_timestamp"] += 1
            current_rows.add(stat)
            previous = stamp
            if inclusive and stamp == upper:
                stats["inclusive_upper_bound_rows"] += 1
                continue
            if not lower <= stamp < upper:
                stats["out_of_window_rows"] += 1
                continue
            stats["owned_rows"] += 1
            first = stamp if first is None else min(first, stamp)
            last = stamp if last is None else max(last, stamp)
            stamps.add(stamp // 60_000)
            values = [float(row[field]) for field in fields]
            if any(not math.isfinite(value) or value <= 0 for value in values):
                stats["invalid_prices"] += 1
                continue
            if kind == "m1":
                opened, high, low, closed = values
                if not low <= min(opened, closed) <= max(opened, closed) <= high:
                    stats["invalid_ohlc"] += 1
                price = closed
            else:
                bid, ask = values
                if bid > ask:
                    stats["crossed_quotes"] += 1
                price = bid
            if previous_price is not None and abs(price / previous_price - 1) > 0.05:
                stats["candidate_price_jumps_over_5pct"] += 1
            previous_price = price
    stats["minutes_without_observations"] = (upper - lower) // 60_000 - len(stamps)
    return dict(stats), first, last


def receipt_projection(root, audit):
    if (root / "plan.json").resolve() != root / "plan.json":
        raise ValueError("Linked manifests are unsupported.")
    plan = mt5.read_json(root / "plan.json")
    if (plan["schema"] != mt5.SCHEMA or plan["action"] != "acquire"
            or not plan["kinds"] or set(plan["kinds"]) - {"m1", "tick"}
            or len(set(plan["kinds"])) != len(plan["kinds"]) or not 1 <= plan["chunk_minutes"] <= 1440
            or not mt5.TARGET_START <= datetime.fromisoformat(plan["start"])
            < datetime.fromisoformat(plan["end"]) <= mt5.TARGET_END):
        raise ValueError("Invalid MT5 acquisition plan.")
    raw, checkpoints = root / "raw", root / "checkpoints"
    if any(path.resolve() != path for path in (raw, checkpoints)):
        raise ValueError("Linked acquisition directories are unsupported.")
    if any(path.resolve() != path for directory in (root, raw, checkpoints)
           for path in directory.glob("*.part")):
        raise ValueError("Linked staging files are unsupported.")
    digest = mt5.plan_digest(plan)
    expected = set()
    for key, kind, start, end in mt5.jobs(plan):
        marker = checkpoints / (key + ".json")
        expected.add(marker)
        item = {"start_utc": start.isoformat(), "end_exclusive_utc": end.isoformat(), "kind": kind,
                "coverage_status": "UNATTEMPTED"}
        if marker.exists():
            if marker.resolve() != marker:
                raise ValueError("Linked receipts are unsupported.")
            entry = mt5.read_json(marker)
            mt5.verify_checkpoint(root, key, entry, kind, start, end, plan["evidence"], digest)
            state = entry["status"]
            if state not in MT_STATES:
                raise ValueError("Unknown MT5 receipt status.")
            attempts = Counter()
            sdk_codes = Counter()
            for attempt in entry["attempts"]:
                status = attempt["read_status"]
                if status not in MT_STATES | {"HISTORY_UNKNOWN"}:
                    raise ValueError("Unknown MT5 attempt status.")
                attempts[status] += 1
                if "sdk_code" in attempt:
                    code = attempt["sdk_code"]
                    if type(code) is not int or not -100_000 <= code <= 100_000:
                        raise ValueError("Invalid SDK status code.")
                    sdk_codes[str(code)] += 1
            item.update(coverage_status=state, attempts=dict(attempts), sdk_codes=dict(sdk_codes))
            if "file" in entry:
                file = raw / entry["file"]
                fingerprint(file, entry["sha256"], entry["bytes"])
                first, last = entry["first_source_epoch_ms"], entry["last_source_epoch_ms"]
                for value in (first, last):
                    if value is not None:
                        numeric(value)
                item.update(file="raw/" + file.name, sha256=entry["sha256"], bytes=entry["bytes"],
                            returned_rows=numeric(entry["returned_rows"]), owned_rows=numeric(entry["row_count"]),
                            first_source_epoch_ms=first, last_source_epoch_ms=last)
                if audit:
                    stats, actual_first, actual_last = observed(file, "source_epoch_ms", kind,
                        numeric(entry["source_window_start_ms"]), numeric(entry["source_window_end_ms"]), True)
                    if (stats.get("returned_rows", 0), stats.get("owned_rows", 0), actual_first, actual_last) != (
                            item["returned_rows"], item["owned_rows"], first, last):
                        raise ValueError("MT5 receipt does not match raw rows.")
                    item["diagnostics"] = stats
        yield item
    if set(checkpoints.glob("*.json")) - expected:
        raise ValueError("Unexpected MT5 receipt.")


def properties(path):
    if path.resolve() != path:
        raise ValueError("Linked manifests are unsupported.")
    lines = [line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines()]
    values = dict(lines)
    if len(values) != len(lines):
        raise ValueError("Duplicate manifest key.")
    return values


def jforex_projection(root, audit, recovery=False):
    session_path = root / "session.txt"
    session = properties(session_path)
    request = properties(root / "request.txt")
    start, end = (datetime.fromisoformat(request[key]) for key in ("start", "end_exclusive"))
    if (request["schema"], request["symbol"], request["source"], request["chunk_ms"],
            session["schema"], session["source"], session["instrument"], session["environment"]) != (
            "2", "XAU/USD", "JForex", "3600000", "2", "Dukascopy/JForex", "XAU/USD", "DEMO"):
        raise ValueError("Invalid JForex schema, instrument or environment.")
    if (session["session_id"] != request["session_id"] or
            not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", session["session_id"])
            or not mt5.TARGET_START <= start < end <= mt5.TARGET_END
            or any(point.utcoffset().total_seconds() or mt5.epoch_ms(point) % 60_000 for point in (start, end))):
        raise ValueError("Invalid JForex session or UTC boundaries.")
    fingerprint(session_path, request["session_sha256"])
    if any(path.resolve() != path for path in root.glob("*.part")):
        raise ValueError("Linked staging files are unsupported.")
    lo, hi = mt5.epoch_ms(start), mt5.epoch_ms(end)
    expected, files, seals = set(), set(), set()
    unfinished = False
    store = root.with_name(root.name + ".jforex-commitment")
    journaled = "stage" in request or store.exists() or store.is_symlink()
    retained = set()
    if journaled:
        scope = store / "scope"
        if (scope.resolve() != scope or not scope.is_file()
                or scope.read_bytes() != (str(root) + "\n").encode() + (root / "request.txt").read_bytes()):
            raise ValueError("Missing or inconsistent JForex commitment scope.")
        generation, head = 0, mt5.sha256(scope)
    for lower in range(lo, hi, 3_600_000):
        upper = min(lower + 3_600_000, hi)
        stem = f"{lower:013d}_{upper:013d}"
        marker, file = root / (stem + ".receipt"), root / (stem + ".csv")
        expected.add(marker)
        seal = marker.with_suffix(".sealed")
        if journaled:
            intent = store / (stem + ".prepared")
            committed = store / (stem + ".committed")
            for record in (intent, committed):
                if record.resolve() != record:
                    raise ValueError("Linked JForex commitment record.")
                if record.exists():
                    retained.add(record)
            if committed.exists():
                generation += 1
                if not intent.is_file():
                    raise ValueError("Missing JForex publication intent.")
                record = f"{generation} {stem} {head} {mt5.sha256(intent)}\n".encode()
                if (not all(path.is_file() for path in (marker, seal, file))
                        or committed.read_bytes() != record
                        or intent.read_bytes() != marker.read_bytes() or intent.read_bytes() != seal.read_bytes()):
                    raise ValueError("JForex receipt differs from retained commitment.")
                head = mt5.sha256(committed)
            elif intent.exists():
                if not recovery or not marker.is_file():
                    raise ValueError("Interrupted JForex commitment requires desktop recovery.")
                prepared = intent.read_text(encoding="utf-8").strip().split(",")
                if (len(prepared) != 11 or tuple(map(int, prepared[:2])) != (lower, upper)
                        or prepared[7] not in JF_RAW):
                    raise ValueError("Invalid JForex publication intent.")
                fingerprint(file if file.exists() else file.with_suffix(".csv.part"), prepared[6], int(prepared[5]))
                if seal.exists() and seal.read_bytes() != intent.read_bytes():
                    raise ValueError("JForex seal differs from retained intent.")
            elif seal.exists():
                raise ValueError("Missing retained JForex publication intent.")
        if journaled and unfinished and (marker.exists() or seal.exists() or file.exists()):
            raise ValueError("Missing earlier JForex receipt.")
        item = {"start_utc": mt5.utc_iso(lower), "end_exclusive_utc": mt5.utc_iso(upper),
                "kind": "tick", "coverage_status": "UNATTEMPTED"}
        if marker.exists():
            if marker.resolve() != marker:
                raise ValueError("Linked receipts are unsupported.")
            begin, stop, count, first, last, size, digest, state, errors, excluded, interruptions = (
                marker.read_text(encoding="utf-8").strip().split(","))
            if (int(begin), int(stop)) != (lower, upper) or state not in JF_STATES - {"UNATTEMPTED"}:
                raise ValueError("JForex receipt does not match requested window.")
            item.update(coverage_status=state, api_errors=numeric(int(errors)),
                        excluded_rows=numeric(int(excluded)), prior_interruptions=numeric(int(interruptions)))
            if journaled:
                if seal.exists():
                    if seal.is_symlink():
                        raise ValueError("Linked JForex seal.")
                    seals.add(seal)
                    if state in JF_RAW:
                        if marker.read_bytes() != seal.read_bytes():
                            raise ValueError("JForex receipt fingerprint commitment mismatch.")
                    elif recovery and state == "IN_PROGRESS":
                        committed = seal.read_text(encoding="utf-8").strip().split(",")
                        if len(committed) != 11 or tuple(map(int, committed[:2])) != (lower, upper) or committed[7] not in JF_RAW:
                            raise ValueError("Invalid interrupted JForex seal.")
                        payload = file if file.exists() else file.with_suffix(".csv.part")
                        fingerprint(payload, committed[6], int(committed[5]))
                        if file.exists():
                            files.add(file)
                    else:
                        raise ValueError("Interrupted JForex evidence requires desktop recovery.")
                elif state in JF_RAW:
                    raise ValueError("Missing JForex receipt fingerprint commitment.")
            if state in JF_RAW:
                files.add(file)
                fingerprint(file, digest, int(size))
                first, last = (numeric(int(value)) if value else None for value in (first, last))
                item.update(file=file.name, sha256=digest, bytes=int(size), owned_rows=numeric(int(count)),
                            first_source_epoch_ms=first, last_source_epoch_ms=last)
                if audit:
                    stats, actual_first, actual_last = observed(file, "epoch_ms", "tick", lower, upper, False)
                    if (stats.get("owned_rows", 0), actual_first, actual_last) != (int(count), first, last):
                        raise ValueError("JForex receipt does not match raw rows.")
                    item["diagnostics"] = stats
        unfinished |= item["coverage_status"] not in JF_RAW or (journaled and not committed.exists())
        yield item
    if journaled and set(store.iterdir()) - {store / "scope", store / "interrupted"} != retained:
        raise ValueError("Unexpected JForex commitment records.")
    if (set(root.glob("*.receipt")) - expected or set(root.glob("*.csv")) != files
            or (journaled and set(root.glob("*.sealed")) != seals)):
        raise ValueError("Unexpected JForex receipt or orphan raw CSV. Preserve the folder and use a new run.")


def inventory(root, source, audit=True, recovery=False):
    if source == "jforex":
        windows = list(jforex_projection(root, audit, recovery))
        files = [{key: row[key] for key in ("file", "sha256", "bytes")} for row in windows if "file" in row]
    else:
        windows = list(receipt_projection(root, audit))
        files = [{"file": "raw/" + file.name, "sha256": mt5.sha256(file), "bytes": file.stat().st_size}
                 for file in mt5.verify_chain(root, mt5.read_json(root / "plan.json"))]
    return windows, files
