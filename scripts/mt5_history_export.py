"""Read-only XM MT5 capture through a locally authenticated Windows terminal."""

import argparse
from contextlib import contextmanager
import csv
from datetime import UTC, datetime, timedelta
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import time

from scripts.probe_mt5_history import SPEC, TARGET_END, TARGET_START, timestamp

SCHEMA = 1
PROBE_DAYS = (
    "2020-01-02", "2020-01-15", "2020-01-30",
    "2020-03-02", "2020-03-09", "2020-03-30",
    "2023-03-01", "2023-03-13", "2023-03-27",
    "2025-03-03", "2025-03-10", "2025-03-31",
    "2026-11-02", "2026-11-16", "2026-11-30",
)
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
FIELDS = {
    "tick": {"time", "time_msc", "bid", "ask", "last", "volume", "flags", "volume_real"},
    "m1": {"time", "open", "high", "low", "close", "tick_volume", "spread", "real_volume"},
}
SUCCESS = {"OBSERVED"}
SDK_ERRORS = {
    -4: "SDK_NO_HISTORY", -5: "SDK_VERSION_MISMATCH", -6: "AUTH_FAILURE",
    -7: "UNSUPPORTED", -8: "SDK_PERMISSION_FAILURE", -10003: "IPC_CONNECT_FAILURE",
    -10005: "SDK_TIMEOUT",
}
RETRYABLE = {"TIMEOUT", "SDK_TIMEOUT", "IPC_CONNECT_FAILURE", "DISCONNECTED",
             "SDK_FAILURE", "SDK_EXCEPTION", "EMPTY_UNCLASSIFIED", "SDK_NO_HISTORY"}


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
        "timestamp_basis": "SDK UTC epoch; verify XM clock and DST independently",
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
    if (symbol.currency_base.upper(), symbol.currency_profit.upper()) != ("XAU", "USD"):
        # Some XM catalog entries use GOLD in place of the ISO XAU currency code.
        if symbol.currency_profit.upper() != "USD" or not (
            symbol.currency_base.upper() == "GOLD" or "gold" in symbol.name.lower()
        ):
            raise CaptureError("UNEXPECTED_INSTRUMENT")
    meta["symbol"] = symbol.name
    meta["symbol_spec"] = {field: getattr(symbol, field, None) for field in SPEC}
    meta["chart_price_basis_reported"] = {0: "bid", 1: "last"}.get(symbol.chart_mode, "unknown")
    return meta, account.login


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_rows(rows, kind, start, end, stage):
    if len(rows) == 0:
        return {"status": "EMPTY_UNCLASSIFIED", "row_count": 0}
    fields = rows.dtype.names
    if not fields or not FIELDS[kind].issubset(fields):
        raise CaptureError("UNEXPECTED_SDK_SCHEMA")
    lower, upper = epoch_ms(start), epoch_ms(end)
    count = excluded = 0
    first = last = None
    with stage.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow((*fields, "timestamp_utc"))
        for row in rows:
            value = int(row["time_msc"]) if kind == "tick" else 1000 * int(row["time"])
            if not lower <= value < upper:
                excluded += 1
                continue
            writer.writerow((*tuple(row), utc_iso(value)))
            count += 1
            first = value if first is None else min(first, value)
            last = value if last is None else max(last, value)
        stream.flush()
        os.fsync(stream.fileno())
    if not count:
        return {"status": "OUTSIDE_WINDOW", "row_count": 0, "returned_rows": excluded}
    return {"status": "OBSERVED", "row_count": count, "returned_rows": count + excluded,
            "excluded_boundary_rows": excluded, "first_epoch_ms": first, "last_epoch_ms": last,
            "first_utc": utc_iso(first), "last_utc": utc_iso(last),
            "bytes": stage.stat().st_size, "sha256": sha256(stage), "fields": list(fields)}


def worker(request):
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
        start, end = (datetime.fromisoformat(request[key]) for key in ("start", "end"))
        kind = request["kind"]
        if kind == "tick":
            rows = mt5.copy_ticks_range(request["symbol"], start, end, mt5.COPY_TICKS_ALL)
        else:
            rows = mt5.copy_rates_range(request["symbol"], mt5.TIMEFRAME_M1, start, end)
        if rows is None:
            raise sdk_error(mt5)
        account, terminal = mt5.account_info(), mt5.terminal_info()
        if not terminal or not terminal.connected:
            raise CaptureError("DISCONNECTED")
        if not account or (account.login, account.server) != (login, request["server"]):
            raise CaptureError("SESSION_CHANGED")
        return save_rows(rows, kind, start, end, Path(request["stage"]))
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
    stage = path.with_suffix(".json.part")
    with stage.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stage, path)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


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
    with (root / ".capture.lock").open("a+b") as stream:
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
                                            "symbol", "chart_price_basis_reported")} | {
        field: meta["symbol_spec"][field]
        for field in ("currency_base", "currency_profit", "digits", "point", "trade_contract_size")
    }


def windows(plan):
    if plan["action"] == "probe":
        for day in PROBE_DAYS:
            start = datetime.fromisoformat(day + "T14:00:00+00:00")
            yield start, start + timedelta(hours=1)
        return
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


def verify_checkpoint(root, key, entry, kind, start, end):
    if any(entry.get(field) != value for field, value in
           {"kind": kind, "start": start.isoformat(), "end": end.isoformat()}.items()):
        raise ValueError(f"Checkpoint window mismatch for {key}")
    if entry["status"] in SUCCESS:
        path = raw_path(root, key)
        if (entry.get("file") != path.name or not path.is_file()
                or entry.get("bytes") != path.stat().st_size or sha256(path) != entry.get("sha256")):
            raise ValueError(f"Checkpoint fingerprint mismatch for {key}")


def acquire(root, plan, common, timeout, attempts, resume, preflight_meta, runner=call_worker):
    manifest = root / "plan.json"
    if manifest.exists():
        if not resume:
            raise ValueError("Output already initialized. Use --resume or a new directory.")
        if read_json(manifest) != plan:
            raise ValueError("Resume plan or feed identity differs from the original")
    else:
        if resume:
            raise ValueError("Resume requires an existing plan")
        atomic_json(root / "preflight.json", preflight_meta)
        atomic_json(manifest, plan)
    for folder in ("raw", "checkpoints"):
        (root / folder).mkdir(exist_ok=True)
    (root / "acquisition_summary.json").unlink(missing_ok=True)
    results = {}
    totals = {kind: {"rows": 0, "bytes": 0, "first_utc": None, "last_utc": None}
              for kind in plan["kinds"]}
    monthly = {}
    aborted = False
    for key, kind, start, end in jobs(plan):
        month = monthly.setdefault(start.strftime("%Y-%m"), {})
        coverage = month.setdefault(kind, {"rows": 0, "first_utc": None, "last_utc": None,
                                           "statuses": {}, "missing_ratio": None})
        statuses = coverage["statuses"]
        marker = checkpoint(root, key)
        path = raw_path(root, key)
        stage = path.with_suffix(".csv.part")
        previous = read_json(marker) if marker.exists() else None
        if previous:
            verify_checkpoint(root, key, previous, kind, start, end)
        if previous and previous["status"] in SUCCESS:
            entry = previous
        else:
            if aborted:
                results["UNATTEMPTED"] = results.get("UNATTEMPTED", 0) + 1
                statuses["UNATTEMPTED"] = statuses.get("UNATTEMPTED", 0) + 1
                continue
            if path.exists():
                # A crash can leave a fully written file ahead of its checkpoint.
                path.unlink()
            history = previous["attempts"] if previous else []
            initial_attempts = len(history)
            while True:
                stage.unlink(missing_ok=True)
                response = runner({
                    **common, "action": "capture", "kind": kind, "stage": str(stage),
                    "start": start.isoformat(), "end": end.isoformat(), "identity": plan["identity"],
                }, timeout)
                status = response["status"]
                history.append({key: response[key] for key in ("status", "sdk_code") if key in response})
                entry = {**response, "attempts": history, "kind": kind,
                         "start": start.isoformat(), "end": end.isoformat(), "missing_ratio": None}
                if status in SUCCESS:
                    os.replace(stage, path)
                    entry["file"] = path.name
                stage.unlink(missing_ok=True)
                atomic_json(marker, entry)
                new_attempts = len(history) - initial_attempts
                if status not in RETRYABLE or new_attempts >= attempts:
                    break
                time.sleep(min(2 ** (new_attempts - 1), 4))
            if status in {"DISCONNECTED", "FEED_IDENTITY_CHANGED", "SESSION_CHANGED", "AUTH_FAILURE",
                          "UNEXPECTED_BROKER_OR_SERVER", "UNSUPPORTED_PLATFORM", "MT5_UNAVAILABLE",
                          "LOCAL_IO_FAILURE", "SDK_PERMISSION_FAILURE", "INVALID_SYMBOL",
                          "SYMBOL_NOT_VISIBLE", "UNEXPECTED_INSTRUMENT", "UNSUPPORTED_ACCOUNT_MODE",
                          "SDK_VERSION_MISMATCH", "UNSUPPORTED", "UNEXPECTED_SDK_SCHEMA"}:
                aborted = True
        status = entry["status"]
        results[status] = results.get(status, 0) + 1
        statuses[status] = statuses.get(status, 0) + 1
        if status in SUCCESS:
            total = totals[kind]
            total["rows"] += entry["row_count"]
            total["bytes"] += entry["bytes"]
            total["first_utc"] = total["first_utc"] or entry["first_utc"]
            total["last_utc"] = entry["last_utc"]
            coverage["rows"] += entry["row_count"]
            coverage["first_utc"] = coverage["first_utc"] or entry["first_utc"]
            coverage["last_utc"] = entry["last_utc"]
    summary = {"statuses": results, "products": totals, "monthly_observations": monthly, "missing_ratio": None,
               "coverage_verified": False}
    atomic_json(root / "acquisition_summary.json", summary)
    return summary


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    for action in ("preflight", "probe", "acquire"):
        command = commands.add_parser(action)
        command.add_argument("--terminal", required=True, type=Path)
        command.add_argument("--server", required=True)
        command.add_argument("--symbol", required=action != "preflight")
        command.add_argument("--timeout", type=int, default=60, metavar="SECONDS")
        if action != "preflight":
            command.add_argument("--output", required=True, type=Path)
            command.add_argument("--kind", nargs="+", choices=("tick", "m1"), default=["tick", "m1"])
            command.add_argument("--attempts", type=int, default=3)
            command.add_argument("--resume", action="store_true")
        if action == "acquire":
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
        if args.action != "preflight":
            if not 1 <= args.attempts <= 6 or len(set(args.kind)) != len(args.kind):
                cli.error("Set --attempts to 1–6 and choose each product at most once")
            plan = {"schema": SCHEMA, "action": args.action, "kinds": sorted(args.kind)}
            if args.action == "acquire":
                if not TARGET_START <= args.start < args.end <= TARGET_END:
                    cli.error("Use a nonempty range within the full phase target")
                if not 60 <= args.chunk_minutes <= 1440 and args.end - args.start > timedelta(hours=1):
                    cli.error("Use 60–1440 minute chunks for ranges longer than one hour")
                if not 1 <= args.chunk_minutes <= 1440:
                    cli.error("Use 1–1440 minute chunks")
                plan.update(start=args.start.isoformat(), end=args.end.isoformat(),
                            chunk_minutes=args.chunk_minutes)
            root = private_root(args.output)
        status = call_worker({**common, "action": "preflight"}, args.timeout)
        print(json.dumps(status, indent=2))
        if args.action == "preflight" or status["status"] != "READY":
            return 0 if status["status"] == "READY" else 2
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with writer_lock(root):
            plan["identity"] = stable_identity(status["preflight"])
            summary = acquire(root, plan, common, args.timeout, args.attempts, args.resume,
                              status["preflight"])
        print(json.dumps(summary, indent=2))
        return 0 if set(summary["statuses"]) == SUCCESS else 2
    except (OSError, ValueError, KeyError) as error:
        cli.exit(2, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
