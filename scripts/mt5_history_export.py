"""Read-only XM MT5 capture through a locally authenticated Windows terminal."""

import argparse
from contextlib import closing, contextmanager
import csv
from datetime import UTC, datetime, timedelta
import hashlib
import importlib
import json
import os
import re
from uuid import uuid4
from pathlib import Path
import platform
import struct
import subprocess
import sys
import sqlite3
import time

from scripts.hdr2_evidence import clock_for, contains, interval, load_evidence, unique_object
from scripts.probe_mt5_history import SPEC, TARGET_END, TARGET_START, timestamp

SCHEMA = 2
DEV_START = datetime(2020, 1, 1, tzinfo=UTC)
DEV_END = datetime(2023, 1, 1, tzinfo=UTC)
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
FIELDS = {
    "tick": {"time", "time_msc", "bid", "ask", "last", "volume", "flags", "volume_real"},
    "m1": {"time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume"},
}
FINAL = {"OBSERVED", "CALENDAR_CLOSED"}
EMPTY = {"EMPTY_UNCLASSIFIED", "SDK_NO_HISTORY"}
MAX_EMPTY_READS = 2
SDK_ERRORS = {
    -4: "SDK_NO_HISTORY", -5: "SDK_VERSION_MISMATCH", -6: "AUTH_FAILURE",
    -7: "UNSUPPORTED", -8: "SDK_PERMISSION_FAILURE", -10003: "IPC_CONNECT_FAILURE",
    -10005: "SDK_TIMEOUT",
}
RETRYABLE = {"TIMEOUT", "SDK_TIMEOUT", "IPC_CONNECT_FAILURE", "DISCONNECTED",
             "SDK_FAILURE", "SDK_EXCEPTION", "HISTORY_UNSTABLE", "HISTORY_UNKNOWN"} | EMPTY


class CaptureError(Exception):
    def __init__(self, status, code=None):
        self.result = {"status": status}
        if code is not None:
            self.result["sdk_code"] = code
        super().__init__(status)


def sdk_error(mt5):
    code = int(mt5.last_error()[0])
    return CaptureError(SDK_ERRORS.get(code, "SDK_FAILURE"), code)


def environment():
    return {"os": platform.system(), "os_release": platform.release(),
            "python": platform.python_version(), "python_bits": struct.calcsize("P") * 8,
            "architecture": platform.machine()}


def epoch_ms(dt):
    return (dt - EPOCH) // timedelta(milliseconds=1)


def utc_iso(value):
    return (EPOCH + timedelta(milliseconds=value)).isoformat(timespec="milliseconds")


def preflight(mt5, terminal_path, server, symbol_name):
    if not mt5.initialize(terminal_path, timeout=15_000):
        raise sdk_error(mt5)
    terminal = mt5.terminal_info()
    account = mt5.account_info()
    if not terminal or not terminal.connected:
        raise CaptureError("DISCONNECTED")
    if not account:
        raise sdk_error(mt5)
    if account.server != server or "xm" not in (account.company + " " + account.server).lower():
        raise CaptureError("UNEXPECTED_BROKER_OR_SERVER")
    account_mode = {0: "demo", 1: "contest", 2: "live"}.get(account.trade_mode, "unknown")
    if account_mode not in {"demo", "live"}:
        raise CaptureError("UNSUPPORTED_ACCOUNT_MODE")
    meta = {
        **environment(), "provider": "XM/MT5", "sdk_version": mt5.__version__,
        "terminal_version": mt5.version(), "terminal_build": terminal.build,
        "connected": True, "terminal_max_bars": terminal.maxbars,
        "server": account.server, "company": account.company, "account_environment": account_mode,
        "clock_basis": "UNVERIFIED",
        "sessions": None,
    }
    if symbol_name is None:
        symbols = mt5.symbols_get()
        if symbols is None:
            raise sdk_error(mt5)
        meta["gold_candidates"] = [
            item.name for item in symbols if not item.custom and (
                item.currency_base.upper() == "XAU"
                or "gold" in (item.name + " " + item.description).lower()
            )
        ]
        return meta, account.login
    symbol = mt5.symbol_info(symbol_name)
    if not symbol or symbol.custom or symbol.name != symbol_name:
        raise CaptureError("INVALID_SYMBOL")
    if not symbol.visible:
        raise CaptureError("SYMBOL_NOT_VISIBLE")
    # MT5 calculation modes: FOREX, CFD and FOREX_NO_LEVERAGE.
    if ((symbol.currency_base.upper(), symbol.currency_profit.upper()) != ("XAU", "USD")
            or getattr(symbol, "trade_calc_mode", None) not in {0, 2, 5}
            or getattr(symbol, "expiration_time", None) != 0
            or getattr(symbol, "start_time", None) != 0):
        raise CaptureError("UNEXPECTED_INSTRUMENT")
    meta["symbol"] = symbol.name
    meta["symbol_spec"] = {field: getattr(symbol, field, None)
                           for field in (*SPEC, "start_time", "expiration_time")}
    meta["chart_price_basis_reported"] = {0: "bid", 1: "last"}.get(symbol.chart_mode, "unknown")
    return meta, account.login


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_rows(rows, kind, start, end, stage, mapping=None, *, dev=False):
    lower, upper = epoch_ms(start), epoch_ms(end)
    offset = mapping["source_offset_minutes"] * 60_000 if mapping else 0
    result = {"clock_basis": "EVIDENCE_MAPPED" if mapping else "UNVERIFIED",
              "source_window_start_ms": lower + offset, "source_window_end_ms": upper + offset,
              "returned_rows": len(rows), "row_count": 0, "excluded_rows": 0,
              "inclusive_upper_bound_rows": 0, "unexpected_excluded_rows": 0}
    if not len(rows):
        return {**result, "status": "EMPTY_UNCLASSIFIED"}
    fields = rows.dtype.names
    if not fields or not FIELDS[kind].issubset(fields):
        raise CaptureError("UNEXPECTED_SDK_SCHEMA")
    # Validate the entire SDK batch before creating even a partial CSV.
    if dev:
        if not mapping:
            raise CaptureError("CLOCK_UNVERIFIED")
        if not epoch_ms(DEV_START) <= lower < upper <= epoch_ms(DEV_END):
            raise CaptureError("DEV_BOUNDARY_VIOLATION")
        for row in rows:
            seconds = int(row["time"])
            value = int(row["time_msc"]) if kind == "tick" else seconds * 1000
            if (seconds != row["time"] or value // 1000 != seconds
                    or (kind == "tick" and value != row["time_msc"])
                    or not lower <= value - offset < upper):
                raise CaptureError("DEV_BOUNDARY_VIOLATION")
    first = last = None
    with stage.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow((*fields, "source_epoch_ms"))
        for row in rows:
            value = int(row["time_msc"]) if kind == "tick" else 1000 * int(row["time"])
            writer.writerow((*tuple(row), value))
            stamp = value - offset
            if stamp == upper:
                result["inclusive_upper_bound_rows"] += 1
            elif not lower <= stamp < upper:
                result["unexpected_excluded_rows"] += 1
            else:
                result["row_count"] += 1
                first = stamp if first is None else min(first, stamp)
                last = stamp if last is None else max(last, stamp)
        stream.flush()
        os.fsync(stream.fileno())
    result["excluded_rows"] = result["inclusive_upper_bound_rows"] + result["unexpected_excluded_rows"]
    if result["unexpected_excluded_rows"]:
        status = "UNEXPECTED_OUT_OF_WINDOW_ROWS"
    elif not mapping:
        status = "CLOCK_UNVERIFIED"
    elif not result["row_count"]:
        status = "EMPTY_UNCLASSIFIED"
    else:
        status = "HISTORY_UNKNOWN"
    return {**result, "status": status, "first_source_epoch_ms": first + offset if first is not None else None,
            "last_source_epoch_ms": last + offset if last is not None else None,
            "bytes": stage.stat().st_size, "sha256": sha256(stage), "fields": list(fields)}


def clock_sample(mt5, request, meta):
    """A current quote is a diagnostic observation, never a historical mapping."""
    now = datetime.now(UTC)
    session = next((entry for entry in request["evidence"].get("active_sessions", [])
                    if interval(entry)[0] <= now < interval(entry)[1]), None)
    if session is None or any(interval(entry)[0] <= now < interval(entry)[1]
                              for entry in request["evidence"].get("closures", [])):
        return {"status": "ACTIVE_SESSION_UNVERIFIED", "clock_basis": "UNVERIFIED"}
    tick = mt5.symbol_info_tick(request["symbol"])
    after = datetime.now(UTC)
    if not tick or tick.time_msc <= 0 or not interval(session)[0] <= now <= after < interval(session)[1]:
        return {"status": "CLOCK_SAMPLE_UNAVAILABLE", "clock_basis": "UNVERIFIED"}
    stamp = int(tick.time_msc)
    return {"status": "CLOCK_SAMPLE_ONLY", "clock_basis": "UNVERIFIED", "preflight": meta,
            "tick_freshness": "UNVERIFIED",
            "host_utc_before": now.isoformat(), "host_utc_after": after.isoformat(),
            "source_epoch_ms": stamp, "session_evidence": session["evidence"],
            "source_minus_host_ms": [stamp - epoch_ms(after), stamp - epoch_ms(now)]}


APPROVALS = {"Dev": "ACQUIRE-DEV-2020-01-TO-2022-12", "Probe": "ACQUIRE-HISTORICAL-PROBE", "Pilot": "ACQUIRE-BOUNDED-PILOT",
             "Full": "ACQUIRE-2020-01-TO-2026-11"}


PILOT_DAYS = ("2020-01-15", "2020-03-09")


def authorize_history(stage, approval, start, end, allowed_days=PILOT_DAYS):
    if not stage or APPROVALS.get(stage) != approval or stage not in APPROVALS:
        raise ValueError("Historical acquisition requires explicit stage approval")
    if (start.utcoffset() != timedelta(0) or end.utcoffset() != timedelta(0)
            or not DEV_START <= start < end <= DEV_END or stage == "Full"):
        raise ValueError("Only development history is enabled")
    if stage == "Dev":
        permitted = (start, end) == (DEV_START, DEV_END)
    else:
        permitted = (start.strftime("%Y-%m-%d") in allowed_days and start.hour == 14
                     and start.minute == start.second == start.microsecond == 0
                     and end - start == timedelta(minutes=5 if stage == "Probe" else 60))
    if not permitted:
        raise ValueError("Historical range exceeds stage approval")


def dev_provenance(mandate, retention, zone):
    fields = {"mandate_id": mandate, "retention_ref": retention, "source_zone": zone}
    if any(not isinstance(v, str) or not v.strip() or v.upper().strip() in
           {"UNKNOWN", "PENDING", "TBD"} or "<" in v for v in fields.values()):
        raise ValueError("Dev requires owner mandate, retention and source zone references")
    return {**fields, "operator": "owner", "provider": "XM MT5", "partition": "development",
            "tool_sha256": sha256(Path(__file__)), "qualified": False}


def check_dev_plan(plan):
    if plan.get("stage") != "Dev":
        return
    meta = plan["provenance"]
    if (type(plan["chunk_minutes"]) is not int or not 60 <= plan["chunk_minutes"] <= 1440
            or plan["action"] != "acquire" or plan["kinds"] not in (["m1"], ["tick"], ["m1", "tick"])
            or meta != dev_provenance(meta["mandate_id"], meta["retention_ref"], meta["source_zone"])):
        raise ValueError("Invalid Dev plan")


def capture_authorized(request):
    plan = request["approved_plan"]
    start, end = (datetime.fromisoformat(plan[field]) for field in ("start", "end"))
    authorize_history(plan["stage"], request["approval"], start, end)
    check_dev_plan(plan)
    if plan["stage"] == "Dev":
        mapping = request.get("mapping")
        if not mapping or any(type(mapping[k]) is not int or abs(mapping[k]) > 14 * 60
                              for k in ("source_offset_minutes", "request_offset_minutes")):
            raise ValueError("Dev requires clock evidence")
    lower, upper = (datetime.fromisoformat(request[field]) for field in ("start", "end"))
    kind = request["kind"]
    month = lower.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    next_month = (month + timedelta(days=32)).replace(day=1)
    width = timedelta(minutes=plan["chunk_minutes"])
    key = f"{lower:%Y%m%dT%H%MZ}_{upper:%Y%m%dT%H%MZ}_{kind}"
    if (not start <= lower < upper <= end or kind not in plan["kinds"] or kind not in FIELDS
            or lower.utcoffset() != timedelta(0) or upper.utcoffset() != timedelta(0)
            or not timedelta(minutes=1) <= width <= timedelta(days=1)
            or (lower - max(start, month)) % width or upper != min(lower + width, end, next_month)
            or plan["terminal"] != request["terminal"] or plan["identity"] != request["identity"]
            or plan["identity"]["symbol"] != request["symbol"] or plan["identity"]["server"] != request["server"]
            or Path(request["stage"]) != raw_path(Path(plan["destination"]), key).with_suffix(".csv.part")
            or request.get("mapping") != clock_for(plan.get("evidence", {}), lower, upper)):
        raise ValueError("Capture differs from approved plan")


def worker(request):
    if request["action"] == "capture":
        try:
            capture_authorized(request)
        except (ValueError, KeyError, TypeError, AttributeError):
            return {"status": "AUTHORIZATION_REQUIRED"}
    elif request["action"] not in {"preflight", "clock-diagnostic"}:
        return {"status": "AUTHORIZATION_REQUIRED"}
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        return {"status": "UNSUPPORTED_PLATFORM", "environment": environment()}
    try:
        mt5 = importlib.import_module("MetaTrader5")
    except (ImportError, OSError):
        return {"status": "MT5_UNAVAILABLE", "environment": environment()}
    try:
        meta, login = preflight(mt5, request["terminal"], request["server"], request["symbol"])
        if request["action"] == "preflight":
            return {"status": "READY", "preflight": meta}
        if stable_identity(meta) != request["identity"]:
            raise CaptureError("FEED_IDENTITY_CHANGED")
        if request["action"] == "clock-diagnostic":
            return clock_sample(mt5, request, meta)
        if meta["account_environment"] != "demo":
            raise CaptureError("UNSUPPORTED_ACCOUNT_MODE")
        start, end = (datetime.fromisoformat(request[key]) for key in ("start", "end"))
        kind = request["kind"]
        mapping = request.get("mapping")
        request_shift = timedelta(minutes=mapping["request_offset_minutes"]) if mapping else timedelta()
        query_start = epoch_ms(start + request_shift)
        query_end = epoch_ms(end + request_shift)
        dev = request["approved_plan"]["stage"] == "Dev"
        if dev:
            # MT5 uses inclusive endpoints in seconds.
            query_end -= 1000
        if kind == "tick":
            rows = mt5.copy_ticks_range(request["symbol"], query_start // 1000, query_end // 1000,
                                       mt5.COPY_TICKS_ALL)
        else:
            rows = mt5.copy_rates_range(request["symbol"], mt5.TIMEFRAME_M1, query_start // 1000,
                                        query_end // 1000)
        if rows is None:
            raise sdk_error(mt5)
        account, terminal = mt5.account_info(), mt5.terminal_info()
        if not terminal or not terminal.connected:
            raise CaptureError("DISCONNECTED")
        if not account or (account.login, account.server) != (login, request["server"]):
            raise CaptureError("SESSION_CHANGED")
        return {**save_rows(rows, kind, start, end, Path(request["stage"]), mapping, dev=dev),
                "sdk_request_start_epoch_ms": query_start, "sdk_request_end_epoch_ms": query_end}
    except CaptureError as error:
        return error.result
    except OSError:
        return {"status": "LOCAL_IO_FAILURE"}
    except Exception:
        return {"status": "SDK_EXCEPTION"}
    finally:
        try:
            mt5.shutdown()
        except Exception:
            pass


def call_worker(request, timeout):
    # A native SDK call can block. The parent owns published files and can kill this worker.
    try:
        result = subprocess.run(
            [sys.executable, "-m", "scripts.mt5_history_export", "_worker"],
            input=json.dumps(request), capture_output=True, text=True, timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        return {"status": "TIMEOUT"}
    if result.returncode != 0:
        return {"status": "WORKER_FAILURE"}
    try:
        return json.loads(result.stdout)
    except ValueError:
        return {"status": "WORKER_PROTOCOL_FAILURE"}


def atomic_json(path, value):
    stage = path.with_name(path.name + ".part")
    archive_partial(stage)
    with stage.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stage, path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def private_root(path):
    root = path.resolve()
    for parent in (root, *root.parents):
        dot_git = parent / ".git"
        if (dot_git.is_file() or (dot_git / "HEAD").is_file()
                or ((parent / "HEAD").is_file() and (parent / "objects").is_dir())):
            raise ValueError("Use storage outside Git repositories")
    return root


@contextmanager
def writer_lock(root):
    # The kernel releases the lock after interruption; the lock file can remain.
    lock = root / ".capture.lock"
    if lock.is_symlink():
        raise ValueError("Linked capture lock is unsupported")
    with lock.open("a+b") as stream:
        if stream.tell() == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise ValueError("Another acquisition or validation holds the output lock") from error
        yield


def stable_identity(meta):
    return {field: meta[field] for field in ("server", "company", "account_environment",
                                            "symbol", "chart_price_basis_reported", "sdk_version", "terminal_build")} | {
        field: meta["symbol_spec"][field]
        for field in ("currency_base", "currency_profit", "digits", "point", "trade_contract_size",
                      "trade_calc_mode", "start_time", "expiration_time")
    }


def windows(plan):
    if plan["action"] != "acquire":
        raise ValueError("Explicit acquisition window required")
    start = datetime.fromisoformat(plan["start"])
    end = datetime.fromisoformat(plan["end"])
    width = timedelta(minutes=plan["chunk_minutes"])
    if width <= timedelta(0) or start >= end:
        raise ValueError("Invalid capture plan range or chunk size")
    while start < end:
        first = start.replace(day=1, hour=0, minute=0)
        next_month = (first + timedelta(days=32)).replace(day=1)
        stop = min(start + width, end, next_month)
        yield start, stop
        start = stop


def jobs(plan):
    for start, end in windows(plan):
        for kind in plan["kinds"]:
            key = f"{start:%Y%m%dT%H%MZ}_{end:%Y%m%dT%H%MZ}_{kind}"
            yield key, kind, start, end


def checkpoint(root, key):
    return root / "checkpoints" / (key + ".json")


def raw_path(root, key):
    return root / "raw" / (key + ".csv")


def plan_digest(plan):
    payload = json.dumps(plan, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_snapshot(root, key, digest, size):
    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError(f"Invalid snapshot fingerprint for {key}")
    path = root / "raw" / f"{key}.{digest}.csv"
    if path.is_symlink() or not path.is_file() or path.stat().st_size != size or sha256(path) != digest:
        raise ValueError(f"Snapshot fingerprint mismatch for {key}")
    return path


def commitment_path(root):
    return root.with_name(root.name + ".mt5-commitment.sqlite")


@contextmanager
def commitment(root, plan, initialize=False):
    path = commitment_path(root)
    if path.is_symlink() or path.resolve() != path.absolute() or (path.exists() and not path.is_file()):
        raise ValueError("Invalid acquisition commitment path")
    try:
        mode = "rwc" if initialize else "rw"
        with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=" + mode, uri=True)) as db:
            db.execute("PRAGMA synchronous=EXTRA")
            if initialize:
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("CREATE TABLE IF NOT EXISTS operation (scope TEXT NOT NULL)")
                    db.execute("CREATE TABLE IF NOT EXISTS history (generation INTEGER PRIMARY KEY, "
                               "window TEXT NOT NULL, receipt TEXT NOT NULL, head TEXT NOT NULL)")
                    db.execute("CREATE INDEX IF NOT EXISTS history_window ON history(window, generation)")
                    db.execute("CREATE TABLE IF NOT EXISTS pending (slot INTEGER PRIMARY KEY CHECK(slot=1), "
                               "window TEXT NOT NULL, digest TEXT NOT NULL)")
                    if not db.execute("SELECT scope FROM operation").fetchone():
                        db.execute("INSERT INTO operation VALUES (?)", (plan_digest([str(root.absolute()), plan]),))
            if db.execute("SELECT scope FROM operation").fetchall() != [(plan_digest([str(root.absolute()), plan]),)]:
                raise ValueError("Acquisition commitment scope mismatch")
            yield db
    except sqlite3.Error as error:
        raise ValueError("Missing or invalid acquisition commitment. Manual review required.") from error


def verify_extension(key, entry, previous):
    attempts = entry["attempts"]
    if previous and previous["status"] in FINAL:
        raise ValueError(f"Snapshot publication reopens a final window: {key}")
    history = previous["attempts"] if previous else []
    if entry["status"] == "CALENDAR_CLOSED":
        if previous or attempts:
            raise ValueError(f"Closure has acquisition attempts for {key}")
    elif (len(attempts) != len(history) + 1 or attempts[:-1] != history
          or (not history and entry.get("history_sync") != "UNKNOWN")):
        raise ValueError(f"Snapshot publication does not extend acquisition history for {key}")


def committed_receipts(db, known, plan_hash):
    latest = {}
    next_window = iter(known)
    previous, = db.execute("SELECT scope FROM operation").fetchone()
    for expected, (generation, key, payload, head) in enumerate(
            db.execute("SELECT generation, window, receipt, head FROM history ORDER BY generation"), 1):
        if generation != expected or head != plan_digest([generation, key, payload, previous]):
            raise ValueError("Acquisition commitment generation or chain mismatch")
        prior = latest.get(key)
        if prior is None and key != next(next_window, None):
            raise ValueError("Acquisition commitment is missing an earlier checkpoint")
        entry = json.loads(payload, object_pairs_hook=unique_object)
        if (entry.get("kind"), entry.get("start"), entry.get("end")) != (
                known[key][0], known[key][1].isoformat(), known[key][2].isoformat()):
            raise ValueError("Committed checkpoint window mismatch")
        if entry.get("plan_sha256") != plan_hash:
            raise ValueError("Committed checkpoint plan fingerprint mismatch")
        verify_extension(key, entry, prior)
        latest[key] = entry
        previous = head
    return latest


def verify_retained(root, plan, recovery=False):
    known = {key: (kind, start, end) for key, kind, start, end in jobs(plan)}
    with commitment(root, plan) as db:
        committed = committed_receipts(db, known, plan_digest(plan))
        intent = db.execute("SELECT window, digest FROM pending").fetchone()
    if intent and not recovery:
        raise ValueError("Snapshot chain has interrupted commitment publication")
    if intent:
        key, digest = intent
        if key not in committed and key != next((key for key in known if key not in committed), None):
            raise ValueError("Registered snapshot publication is missing an earlier checkpoint")
        pending = checkpoint(root, key).with_suffix(".pending")
        prepared = pending.with_suffix(".pending.part")
        intent_path = pending if pending.exists() or pending.is_symlink() else prepared
        if intent_path.is_symlink() or not intent_path.is_file():
            raise ValueError("Missing registered snapshot publication intent")
        entry = read_json(intent_path)
        if plan_digest(entry) != digest:
            raise ValueError("Registered snapshot publication fingerprint mismatch")
        verify_extension(key, entry, committed.get(key))
    markers = {marker.stem: marker for marker in (root / "checkpoints").glob("*.json")}
    if committed.keys() - markers.keys() or markers.keys() - (committed.keys() | ({intent[0]} if intent else set())):
        raise ValueError("Snapshot chain differs from retained commitment: missing earlier checkpoint or committed tail, or unexpected receipt. Manual review required.")
    for key, entry in committed.items():
        marker = markers[key]
        if marker.is_symlink():
            raise ValueError("Linked checkpoint is unsupported")
        receipt = read_json(marker)
        if recovery:
            verify_checkpoint(root, key, entry, *known[key], plan.get("evidence", {}), plan_digest(plan))
        if (receipt.get("kind"), receipt.get("start"), receipt.get("end")) != (
                known[key][0], known[key][1].isoformat(), known[key][2].isoformat()):
            raise ValueError("Checkpoint window mismatch")
        actual = plan_digest(receipt)
        expected = plan_digest(entry)
        updating = intent and intent[0] == key
        if actual != expected and (not updating or actual != intent[1]):
            raise ValueError("Snapshot chain receipt commitment mismatch")
        anchor = marker.with_suffix(".chain")
        permitted = [{"sha256": expected}]
        if updating:
            permitted.append({"sha256": intent[1]})
        if anchor.is_symlink() or not anchor.is_file() or read_json(anchor) not in permitted:
            raise ValueError("Snapshot chain anchor commitment mismatch")
    if intent and intent[0] in markers and intent[0] not in committed:
        marker = markers[intent[0]]
        if marker.is_symlink() or plan_digest(read_json(marker)) != intent[1]:
            raise ValueError("Snapshot chain receipt commitment mismatch")
    return committed, intent


def sync_directory(path):
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def redirected(path):
    return path.is_symlink() or path.is_junction() or path.resolve() != path.absolute()


def verify_chain(root, plan):
    if any(redirected(path) for path in (root / "raw", root / "checkpoints", root / "plan.json")):
        raise ValueError("Linked acquisition paths are unsupported")
    chain, markers = set(), set()
    gap = False
    plan_hash = plan_digest(plan)
    for key, kind, start, end in jobs(plan):
        marker = checkpoint(root, key)
        if marker.is_symlink():
            raise ValueError("Linked checkpoint is unsupported")
        if marker.is_file():
            if gap:
                raise ValueError("Snapshot chain is missing an earlier checkpoint")
            markers.add(marker)
            entry = read_json(marker)
            verify_checkpoint(root, key, entry, kind, start, end, plan.get("evidence", {}), plan_hash)
            chain.update(root / "raw" / f"{key}.{item['sha256']}.csv"
                         for item in entry["attempts"] if "sha256" in item)
        else:
            gap = True
    if set((root / "checkpoints").glob("*.json")) != markers or set((root / "raw").glob("*.csv")) != chain:
        raise ValueError("Snapshot chain has unexpected receipts or orphan raw evidence")
    anchors = {marker.with_suffix(".chain") for marker in markers}
    if set((root / "checkpoints").glob("*.chain")) != anchors or any(
            read_json(marker.with_suffix(".chain")) != {"sha256": plan_digest(read_json(marker))}
            for marker in markers):
        raise ValueError("Snapshot chain commitment mismatch")
    if list((root / "checkpoints").glob("*.pending")):
        raise ValueError("Interrupted snapshot publication requires resume")
    verify_retained(root, plan)
    return sorted(chain)


def archive_partial(path):
    if redirected(path.parent) or redirected(path):
        raise ValueError("Linked partial file or staging directory is unsupported")
    if path.exists():
        archive = path.parent / "interrupted"
        if redirected(archive):
            raise ValueError("Linked interruption archive is unsupported")
        archive.mkdir(exist_ok=True)
        # An interrupted write without a durable receipt cannot be used as evidence.
        os.replace(path, archive / f"{path.name}.{uuid4()}.incomplete")


def publish_attempt(root, key, entry, plan):
    pending = checkpoint(root, key).with_suffix(".pending")
    prepared = pending.with_suffix(".pending.part")
    # Keep a complete private staging receipt available across the registration boundary.
    atomic_json(prepared, entry)
    sync_directory(prepared.parent)
    sync_directory(root / "raw")
    with commitment(root, plan) as db, db:
        db.execute("INSERT INTO pending VALUES (1, ?, ?)", (key, plan_digest(entry)))
    os.replace(prepared, pending)
    commit_attempt(root, key, entry)


def commit_attempt(root, key, entry):
    marker = checkpoint(root, key)
    stage = raw_path(root, key).with_suffix(".csv.part")
    pending = marker.with_suffix(".pending")
    anchor = marker.with_suffix(".chain")
    if any(path.is_symlink() for path in (marker, pending, anchor, stage)):
        raise ValueError("Linked acquisition evidence is unsupported")
    plan = read_json(root / "plan.json")
    digest = plan_digest(entry)
    sync_directory(pending.parent)
    sync_directory(stage.parent)
    with commitment(root, plan) as db, db:
        intent = db.execute("SELECT window, digest FROM pending").fetchone()
        if intent != (key, digest):
            raise ValueError("Snapshot publication requires matching retained intent")
    if "file" in entry:
        snapshot = root / "raw" / entry["file"]
        if snapshot.exists():
            verify_snapshot(root, key, entry["sha256"], entry["bytes"])
        else:
            if (stage.is_symlink() or not stage.is_file() or stage.stat().st_size != entry["bytes"]
                    or sha256(stage) != entry["sha256"]):
                raise ValueError(f"Interrupted snapshot fingerprint mismatch for {key}")
            os.link(stage, snapshot)
        if stage.is_file():
            if stage.stat().st_size != entry["bytes"] or sha256(stage) != entry["sha256"]:
                raise ValueError(f"Interrupted snapshot fingerprint mismatch for {key}")
            stage.unlink()
    else:
        archive_partial(stage)
    atomic_json(marker, entry)
    atomic_json(anchor, {"sha256": digest})
    sync_directory(stage.parent)
    sync_directory(marker.parent)
    verify_checkpoint(root, key, entry, entry["kind"], datetime.fromisoformat(entry["start"]),
                      datetime.fromisoformat(entry["end"]), plan.get("evidence", {}), plan_digest(plan))
    with commitment(root, plan) as db, db:
        latest = db.execute("SELECT generation, head FROM history ORDER BY generation DESC LIMIT 1").fetchone()
        generation, previous = latest or (0, db.execute("SELECT scope FROM operation").fetchone()[0])
        payload = json.dumps(entry, sort_keys=True, allow_nan=False)
        head = plan_digest([generation + 1, key, payload, previous])
        db.execute("INSERT INTO history VALUES (?, ?, ?, ?)", (generation + 1, key, payload, head))
        db.execute("DELETE FROM pending")
    pending.unlink()


def recover_attempts(root, plan):
    known = {key: (kind, start, end) for key, kind, start, end in jobs(plan)}
    committed, intent = verify_retained(root, plan, recovery=True)
    pendings = list((root / "checkpoints").glob("*.pending"))
    if len(pendings) > 1:
        raise ValueError("Multiple interrupted snapshot publications")
    for pending in pendings:
        if pending.is_symlink() or pending.stem not in known:
            raise ValueError("Invalid interrupted receipt")
        if not intent:
            # A crash after the ledger commit can leave its exact published receipt behind.
            if read_json(pending) != committed.get(pending.stem):
                raise ValueError("Unregistered snapshot publication. Preserve evidence for manual review.")
            pending.unlink()
        elif pending.stem != intent[0]:
            raise ValueError("Interrupted receipt conflicts with retained intent")
    if intent:
        key, _ = intent
        pending = checkpoint(root, key).with_suffix(".pending")
        prepared = pending.with_suffix(".pending.part")
        entry = read_json(pending if pending.exists() else prepared)
        stage = raw_path(root, key).with_suffix(".csv.part")
        verify_checkpoint(root, key, entry, *known[key], plan.get("evidence", {}), plan_digest(plan), stage=stage)
        if not pending.exists():
            os.replace(prepared, pending)
        commit_attempt(root, key, entry)
    for directory in (root, root / "raw", root / "checkpoints"):
        for partial in directory.glob("*.part"):
            archive_partial(partial)


def verify_checkpoint(root, key, entry, kind, start, end, evidence, plan_hash, *, stage=None):
    if any(entry.get(field) != value for field, value in
           {"kind": kind, "start": start.isoformat(), "end": end.isoformat()}.items()):
        raise ValueError(f"Checkpoint window mismatch for {key}")
    if entry.get("plan_sha256") != plan_hash:
        raise ValueError(f"Checkpoint plan fingerprint mismatch for {key}")
    if entry["status"] == "CALENDAR_CLOSED" and not any(
            contains(item, start, end) and item["evidence"] == entry.get("calendar_evidence")
            for item in evidence.get("closures", [])):
        raise ValueError(f"Checkpoint lacks dated closure evidence for {key}")
    if entry["status"] == "OBSERVED":
        expected = evidence.get("coverage", {}).get(key, {})
        if any(entry[field] != expected.get(field) for field in ("row_count", "sha256")):
            raise ValueError(f"Observed checkpoint lacks independent coverage evidence for {key}")
    if entry["status"] in {"OBSERVED", "STABLE_COVERAGE_UNKNOWN"}:
        attempts = entry["attempts"][-2:]
        if len(attempts) != 2 or any(
                item.get("sha256") != entry.get("sha256") or item.get("returned_rows") != entry.get("returned_rows")
                or item.get("read_status") != "HISTORY_UNKNOWN" for item in attempts):
            raise ValueError(f"Checkpoint stability mismatch for {key}")
        if entry.get("history_sync") != "VERIFIED_STABLE" or "file" not in entry:
            raise ValueError(f"Checkpoint stability mismatch for {key}")
    attempts = entry["attempts"]
    if entry["status"] != "CALENDAR_CLOSED" and (
            not attempts or any(attempts[-1].get(field) != entry.get(field)
                                for field in ("status", "history_sync", "sha256", "bytes", "returned_rows"))):
        raise ValueError(f"Checkpoint status or fingerprint differs from the last attempt for {key}")
    earlier = attempts[:-1] if "file" in entry else attempts
    for attempt in earlier:
        if "sha256" in attempt:
            verify_snapshot(root, key, attempt["sha256"], attempt["bytes"])
    if "file" in entry:
        digest = entry["sha256"]
        name = f"{key}.{digest}.csv"
        path = root / "raw" / name
        if entry["file"] != name or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"Checkpoint fingerprint mismatch for {key}")
        if stage is not None and not path.exists() and not path.is_symlink():
            if redirected(stage) or not stage.is_file() or stage.stat().st_size != entry["bytes"] or sha256(stage) != digest:
                raise ValueError(f"Interrupted snapshot fingerprint mismatch for {key}")
        else:
            verify_snapshot(root, key, digest, entry["bytes"])


def outcome(statuses):
    if set(statuses) <= FINAL:
        return "COMPLETE", 0
    if set(statuses) <= FINAL | EMPTY:
        return "UNCLASSIFIED_MISSING_DATA", 3
    if set(statuses) <= FINAL | EMPTY | {"CLOCK_UNVERIFIED", "STABLE_COVERAGE_UNKNOWN"}:
        return "EVIDENCE_REQUIRED", 4
    return "CAPTURE_FAILED", 2


def capture_chunk(root, key, kind, start, end, plan, plan_hash, common, timeout, attempts, previous, runner):
    evidence = plan.get("evidence", {})
    mapping = clock_for(evidence, start, end)
    closure = next((entry for entry in evidence.get("closures", []) if contains(entry, start, end)), None)
    path = raw_path(root, key)
    stage = path.with_suffix(".csv.part")
    history = list(previous["attempts"]) if previous else []
    context = {"kind": kind, "start": start.isoformat(), "end": end.isoformat(),
               "missing_ratio": None, "attempts": history, "plan_sha256": plan_hash}
    if closure:
        entry = {**context, "status": "CALENDAR_CLOSED", "calendar_evidence": closure["evidence"]}
        publish_attempt(root, key, entry, plan)
        return entry

    last_read = None  # Never use reads from interrupted or earlier resume runs as confirmation.
    entry = previous
    for index in range(max(2, attempts)):
        if entry and entry["status"] in EMPTY and sum(item["read_status"] in EMPTY for item in history) >= MAX_EMPTY_READS:
            break
        archive_partial(stage)
        response = runner({**common, "action": "capture", "kind": kind, "stage": str(stage),
                           "start": start.isoformat(), "end": end.isoformat(),
                           "identity": plan["identity"], "mapping": mapping, "approved_plan": plan}, timeout)
        read_status = response["status"]
        if read_status == "DEV_BOUNDARY_VIOLATION":
            raise ValueError("Dev SDK batch outside approved interval")
        signature = (response.get("returned_rows"), response.get("sha256"))
        comparable = read_status in {"CLOCK_UNVERIFIED", "HISTORY_UNKNOWN", "UNEXPECTED_OUT_OF_WINDOW_ROWS"}
        stability = "UNKNOWN"
        if comparable and last_read is not None:
            stability = "VERIFIED_STABLE" if last_read == signature else "UNSTABLE"
        last_read = signature if comparable else None
        status = read_status
        if read_status == "HISTORY_UNKNOWN":
            if stability == "VERIFIED_STABLE":
                expected = evidence.get("coverage", {}).get(key)
                status = ("OBSERVED" if expected and expected["row_count"] == response["row_count"]
                          and expected["sha256"] == response["sha256"] else "STABLE_COVERAGE_UNKNOWN")
            elif stability == "UNSTABLE":
                status = "HISTORY_UNSTABLE"
        history.append({"read_status": read_status, "status": status, "history_sync": stability,
                        **{field: response[field] for field in ("sdk_code", "sha256", "bytes", "returned_rows", "sdk_request_start_epoch_ms",
                           "sdk_request_end_epoch_ms",
                           "excluded_rows", "unexpected_excluded_rows", "inclusive_upper_bound_rows")
                           if field in response}})
        entry = {**response, **context, "status": status, "history_sync": stability,
                 "clock_basis": "EVIDENCE_MAPPED" if mapping else "UNVERIFIED",
                 "clock_evidence": mapping["evidence"] if mapping else None,
                 "coverage_verified": status == "OBSERVED"}
        if stage.is_file() and "sha256" in response:
            entry["file"] = f"{key}.{response['sha256']}.csv"
        publish_attempt(root, key, entry, plan)
        if status not in RETRYABLE and not (status == "CLOCK_UNVERIFIED" and index == 0):
            break
        if index + 1 < max(2, attempts) and status in RETRYABLE - {"HISTORY_UNKNOWN", "HISTORY_UNSTABLE"}:
            time.sleep(min(2 ** index, 4))
    return entry


def acquire(root, plan, common, timeout, attempts, resume, preflight_meta, runner=call_worker):
    manifest = root / "plan.json"
    intent = root / "initialization.json"
    if "stage" not in plan and runner is call_worker:
        raise ValueError("Missing acquisition stage")
    check_dev_plan(plan)
    if "stage" in plan:
        if plan["destination"] != str(root) or plan["terminal"] != common["terminal"]:
            raise ValueError("Acquisition destination or terminal differs from the approved plan")
        authorize_history(plan["stage"], common.get("approval"),
                          datetime.fromisoformat(plan["start"]), datetime.fromisoformat(plan["end"]))
    if plan.get("stage") == "Dev":
        for start, end in windows(plan):
            if any(contains(c, start, end) for c in plan["evidence"].get("closures", [])):
                continue  # A dated closure never calls the SDK.
            if not clock_for(plan["evidence"], start, end):
                raise ValueError("Dev clock evidence incomplete or ambiguous")
    if any(redirected(path) for path in (root, manifest, intent)):
        raise ValueError("Linked acquisition plan is unsupported")
    if manifest.exists():
        if not resume:
            raise ValueError("Output already initialized. Use --resume or a new directory.")
        if read_json(manifest) != plan or read_json(intent) != plan:
            raise ValueError("Resume plan or feed identity differs from the original")
    else:
        allowed = {".capture.lock", "initialization.json", "initialization.json.part",
                   "preflight.json", "preflight.json.part", "plan.json.part", "interrupted"}
        if any(path.name not in allowed or path.is_symlink() for path in root.iterdir()):
            raise ValueError("Uninitialized raw folder contains files. Preserve it and use a fresh run.")
        if intent.exists() and read_json(intent) != plan:
            raise ValueError("Interrupted initialization plan differs from the original")
        if not intent.exists() and (root / "preflight.json").exists():
            raise ValueError("Preflight without initialization intent. Preserve the folder.")
        for partial in root.glob("*.part"):
            archive_partial(partial)
        if not intent.exists():
            atomic_json(intent, plan)
        if not (root / "preflight.json").exists():
            atomic_json(root / "preflight.json", preflight_meta)
        with commitment(root, plan, initialize=True) as db:
            if db.execute("SELECT 1 FROM history UNION ALL SELECT 1 FROM pending").fetchone():
                raise ValueError("Acquisition plan is missing for retained committed or interrupted evidence")
        sync_directory(root.parent)
        atomic_json(manifest, plan)
        sync_directory(root)
    for folder in ("raw", "checkpoints"):
        directory = root / folder
        if redirected(directory):
            raise ValueError("Linked acquisition directories are unsupported")
        directory.mkdir(exist_ok=True)
    sync_directory(root)
    recover_attempts(root, plan)
    verify_chain(root, plan)
    plan_hash = plan_digest(plan)
    evidence = plan.get("evidence", {})
    results = {}
    monthly = {}
    totals = {kind: {"rows": 0, "returned_rows": 0, "excluded_rows": 0,
                     "unexpected_excluded_rows": 0, "inclusive_upper_bound_rows": 0}
              for kind in plan["kinds"]}
    files = []
    aborted = False
    for key, kind, start, end in jobs(plan):
        statuses = monthly.setdefault(start.strftime("%Y-%m"), {}).setdefault(kind, {})
        marker = checkpoint(root, key)
        previous = read_json(marker) if marker.exists() else None
        if previous:
            verify_checkpoint(root, key, previous, kind, start, end, evidence, plan_hash)
        if previous and previous["status"] in FINAL:
            entry = previous
        elif aborted:
            entry = {"status": "UNATTEMPTED"}
        else:
            entry = capture_chunk(root, key, kind, start, end, plan, plan_hash, common, timeout, attempts, previous, runner)
        status = entry["status"]
        if plan.get("stage") == "Dev" and "file" in entry:
            shift = clock_for(evidence, start, end)["source_offset_minutes"] * 60_000
            files.append({**{k: entry[k] for k in ("file", "sha256", "bytes", "row_count", "kind")},
                          "first_utc": utc_iso(entry["first_source_epoch_ms"] - shift),
                          "last_utc": utc_iso(entry["last_source_epoch_ms"] - shift)})
        if status in {"DISCONNECTED", "FEED_IDENTITY_CHANGED", "SESSION_CHANGED", "AUTH_FAILURE", "AUTHORIZATION_REQUIRED",
                      "UNEXPECTED_BROKER_OR_SERVER", "UNSUPPORTED_PLATFORM", "MT5_UNAVAILABLE",
                      "LOCAL_IO_FAILURE", "SDK_PERMISSION_FAILURE", "INVALID_SYMBOL", "SYMBOL_NOT_VISIBLE",
                      "UNEXPECTED_INSTRUMENT", "UNSUPPORTED_ACCOUNT_MODE", "SDK_VERSION_MISMATCH",
                      "UNSUPPORTED", "UNEXPECTED_SDK_SCHEMA"}:
            aborted = True
        results[status] = results.get(status, 0) + 1
        statuses[status] = statuses.get(status, 0) + 1
        totals[kind]["rows"] += entry.get("row_count", 0)
        for counter in totals[kind].keys() - {"rows"}:
            totals[kind][counter] += entry.get(counter, 0)
    state, _ = outcome(results)
    summary = {"schema": SCHEMA, "outcome": state, "statuses": results, "products": totals,
               "evidence_revision": plan.get("evidence", {}).get("revision"),
               "monthly_window_statuses": monthly, "missing_ratio": None,
               "coverage_verified": state == "COMPLETE"}
    if plan.get("stage") == "Dev":
        summary.update(provenance=plan["provenance"], plan_sha256=plan_hash, files=files,
                       window_utc=[plan["start"], plan["end"]], kinds=plan["kinds"],
                       exported_utc=datetime.now(UTC).isoformat(), qualified=False)
    atomic_json(root / "acquisition_summary.json", summary)
    return summary


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    for action in ("preflight", "clock-diagnostic", "probe", "acquire"):
        command = commands.add_parser(action)
        command.add_argument("--terminal", required=True, type=Path)
        command.add_argument("--server", required=True)
        command.add_argument("--symbol", required=action != "preflight")
        command.add_argument("--timeout", type=int, default=60, metavar="SECONDS")
        if action != "preflight":
            command.add_argument("--evidence", type=Path, required=action == "clock-diagnostic")
        if action in {"probe", "acquire"}:
            command.add_argument("--output", required=True, type=Path)
            command.add_argument("--kind", nargs="+", choices=("tick", "m1"), default=["tick", "m1"])
            command.add_argument("--attempts", type=int, default=3)
            command.add_argument("--resume", action="store_true")
            command.add_argument("--stage", choices=APPROVALS, required=True)
            command.add_argument("--approval", required=True)
            command.add_argument("--mandate-id")
            command.add_argument("--retention-ref")
            command.add_argument("--source-zone")
        if action in {"probe", "acquire"}:
            command.add_argument("--start", required=True, type=timestamp)
            command.add_argument("--end", required=True, type=timestamp, help="Exclusive UTC minute")
            command.add_argument("--chunk-minutes", type=int, default=360)
    command = commands.add_parser("validate")
    command.add_argument("--output", required=True, type=Path, help="Private diagnostic output")
    command.add_argument("--source", choices=("mt5", "jforex"), default="mt5")
    command.add_argument("--input", required=True, type=Path)
    command.add_argument("--reference", type=Path, help="Private HDR2 diagnostic directory")
    command.add_argument("--cutoff", type=timestamp, help="Exclusive UTC replay cutoff")
    return cli


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if argv == ["_worker"]:
        print(json.dumps(worker(json.load(sys.stdin)), allow_nan=False))
        return 0
    cli = parser()
    args = cli.parse_args(argv)
    try:
        if args.action == "validate":
            from scripts.validate_broker_history import validate
            result = validate(args)
            print(json.dumps(result, indent=2))
            return 0 if result["diagnostic_checks_ok"] else 2
        if not 1 <= args.timeout <= 900:
            cli.error("--timeout must be 1–900 seconds")
        common = {"terminal": str(args.terminal.resolve()), "server": args.server, "symbol": args.symbol}
        if sys.platform == "win32" and not args.terminal.is_file():
            cli.error("--terminal must point to the XM terminal executable")
        plan = None
        if args.action in {"probe", "acquire"}:
            if not 1 <= args.attempts <= 6 or len(set(args.kind)) != len(args.kind):
                cli.error("Set --attempts to 1–6 and choose each product at most once")
            plan = {"schema": SCHEMA, "action": args.action, "kinds": sorted(args.kind)}
            if args.action in {"acquire", "probe"}:
                if not TARGET_START <= args.start < args.end <= TARGET_END:
                    cli.error("Use a nonempty range within the full phase target")
                if not 60 <= args.chunk_minutes <= 1440 and args.end - args.start > timedelta(hours=1):
                    cli.error("Use 60–1440 minute chunks for ranges longer than one hour")
                if not 1 <= args.chunk_minutes <= 1440:
                    cli.error("Use 1–1440 minute chunks")
                plan.update(start=args.start.isoformat(), end=args.end.isoformat(),
                            chunk_minutes=args.chunk_minutes)
            if args.action == "probe" and args.stage != "Probe":
                raise ValueError("The probe command requires Probe stage")
            authorize_history(args.stage, args.approval, args.start, args.end)
            plan.update(action="acquire", stage=args.stage)
            if args.stage == "Dev":
                if not args.evidence:
                    raise ValueError("Dev requires clock evidence")
                plan["provenance"] = dev_provenance(args.mandate_id, args.retention_ref, args.source_zone)
            common["approval"] = args.approval
            root = private_root(args.output)
            plan.update(destination=str(root), terminal=common["terminal"])
        status = call_worker({**common, "action": "preflight"}, args.timeout)
        print(json.dumps(status, indent=2))
        if args.action == "preflight" or status["status"] != "READY":
            return 0 if status["status"] == "READY" else 2
        identity = stable_identity(status["preflight"])
        evidence = load_evidence(private_root(args.evidence), identity) if args.evidence else {}
        if args.action == "clock-diagnostic":
            sample = call_worker({**common, "action": args.action, "identity": identity,
                                  "evidence": evidence}, args.timeout)
            print(json.dumps(sample, indent=2))
            return 0 if sample["status"] == "CLOCK_SAMPLE_ONLY" else 4
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with writer_lock(root):
            plan.update(identity=identity, evidence=evidence)
            summary = acquire(root, plan, common, args.timeout, args.attempts, args.resume,
                              status["preflight"])
        print(json.dumps(summary, indent=2))
        return outcome(summary["statuses"])[1]
    except (OSError, ValueError, KeyError, TypeError) as error:
        cli.exit(2, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
