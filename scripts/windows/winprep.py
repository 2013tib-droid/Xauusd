"""Owner-operated Windows launchers for the pinned HDR2 R1 exporters."""

import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
import importlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED

from scripts import mt5_history_export as mt5
from scripts.validate_broker_history import validate
from scripts.windows.inventory import inventory

REPO = Path(__file__).resolve().parents[2]
API_HASH = "bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2"
API_VERSION = "2.13.99"
PILOTS = mt5.PILOT_DAYS
APPROVAL = mt5.APPROVALS["Full"]
GIB = 1024**3
EXPORTERS = {"mt5": "mt5_history_export.py", "jforex": "JForexHistoryExport.java"}


def now():
    return datetime.now(UTC).isoformat()


def emit(value):
    print(json.dumps(value, indent=2, ensure_ascii=True), flush=True)


def write_new(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def repository(source):
    paths = ["scripts/windows", "scripts/" + EXPORTERS[source], "scripts/hdr2_evidence.py",
             "scripts/probe_mt5_history.py", "scripts/validate_broker_history.py"]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain", "--", *paths], cwd=REPO):
        raise ValueError("Restore acquisition files to a clean published checkout.")
    return {"repository_sha": commit, "exporter_sha256": mt5.sha256(REPO / paths[1])}


def storage(path, minimum=GIB):
    root = mt5.private_root(Path(path))
    if not root.is_dir():
        raise ValueError("Create the configured private root outside Git before running this command.")
    free = shutil.disk_usage(root).free
    if free < minimum:
        raise ValueError(f"Insufficient disk space: {free // GIB} GiB free, {minimum // GIB} GiB required.")
    with tempfile.TemporaryFile(dir=root) as stream:
        stream.write(b"write test")
    return root, free


def child(root, name):
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", name or "")
            or re.fullmatch(r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]", name, re.I)):
        raise ValueError("Choose a short folder name using ASCII letters, digits, hyphens or underscores.")
    path = root / name
    if path.resolve() != path:
        raise ValueError("Storage redirects and links are unsupported.")
    lock = path / ".capture.lock"
    if lock.resolve() != lock:
        raise ValueError("Linked lock files are unsupported.")
    return path


def terminal(explicit):
    if explicit:
        path = Path(explicit).resolve()
        if path.is_file() and path.name.lower() == "terminal64.exe":
            return path
        raise ValueError("Pass the full XM terminal64.exe path from the Windows shortcut properties.")
    found = set()
    for variable in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(variable)
        if base:
            found.update(p.resolve() for p in Path(base).glob("*/terminal64.exe") if p.is_file())
    if len(found) != 1:
        raise ValueError("MT5 missing or multiple terminals found. Install XM MT5 or specify -Terminal.")
    return found.pop()


def xm_dependencies():
    for name, pin in (("MetaTrader5", "5.0.6231"), ("numpy", "2.5.5")):
        try:
            module = importlib.import_module(name)
        except (ImportError, OSError):
            module = None
        if getattr(module, "__version__", None) != pin:
            raise ValueError(f"Install {name}=={pin} in the selected Python 3.12 x64 environment.")


def jforex_prerequisites(args):
    client = Path(args.jforex or "").resolve()
    jar = Path(args.api_jar or "").resolve()
    if client.suffix.lower() not in {".exe", ".lnk"} or not client.is_file():
        raise ValueError("Install official JForex Desktop and pass its executable or shortcut with -JForex.")
    if not jar.is_file() or mt5.sha256(jar) != API_HASH:
        raise ValueError("Pass the unmodified vendor API 2.13.99 JAR with -ApiJar. Check the SHA-256 in the guide.")
    return {"api_version": API_VERSION, "api_sha256": API_HASH, "desktop_connectivity": "NOT VERIFIED"}


def preflight(args, root, free):
    source = "mt5" if args.provider == "XM" else "jforex"
    if source == "mt5":
        details = {"terminal": str(terminal(args.terminal))}
        xm_dependencies()
    else:
        details = jforex_prerequisites(args)
    if args.check_network:
        host = "www.xm.com" if source == "mt5" else "www.dukascopy.com"
        try:
            with socket.create_connection((host, 443), timeout=5):
                details["public_tcp"] = host + ":443 reachable"
        except OSError:
            raise ValueError("Public TCP 443 check failed. Review the connection or proxy with your administrator.")
    emit({"status": "PREPARATION_OK", **mt5.environment(), "windows_build": platform.version(),
          "powershell": os.environ.get("WINPREP_POWERSHELL"), "python_executable": sys.executable,
          "utc_now": now(), "local_timezone": str(datetime.now().astimezone().tzinfo),
          "free_bytes": free, "writable_root": str(root), **repository(source), **details})
    return 0


def authorization(args):
    if args.stage == "Full":
        if args.authorize_full != APPROVAL:
            raise ValueError("Full acquisition requires explicit -AuthorizeFull ACQUIRE-2020-01-TO-2026-11.")
    elif args.authorize_full:
        raise ValueError("Full authorization applies only to Stage Full.")


def history_approval(args):
    approval = args.authorize_full if args.stage == "Full" else getattr(args, "approve_history", None)
    if approval != mt5.APPROVALS[args.stage] or (args.stage == "Full" and getattr(args, "approve_history", None)):
        raise ValueError("Historical acquisition requires explicit stage approval.")
    return approval


def bounds(day, probe=False):
    if day not in PILOTS:
        raise ValueError("Select one of the development pilot dates.")
    start = datetime.fromisoformat(day + "T14:00:00+00:00")
    return start, start + timedelta(minutes=5 if probe else 60)


def plans(args):
    authorization(args)
    if args.stage == "Full":
        raise ValueError("Mixed history disabled")
    if args.stage == "Dev":
        if args.window or not args.evidence:
            raise ValueError("Dev requires fixed bounds and clock evidence")
        return [(mt5.DEV_START, mt5.DEV_END)]
    return [bounds(day, args.stage == "Probe") for day in ([args.window] if args.window else PILOTS)]


def bind_run(root, name, source, request, resume):
    path = child(root, name + "-operation")
    if not path.exists() or not resume:
        path.mkdir()
    manifest = path / "request.json"
    with mt5.writer_lock(path):
        if manifest.is_symlink():
            raise ValueError("Linked operation records are unsupported.")
        if not manifest.exists():
            if {item.name for item in path.iterdir()} - {".capture.lock", "request.json.part", "interrupted"}:
                raise ValueError("Uninitialized operation contains evidence. Preserve the folder.")
            mt5.archive_partial(path / "request.json.part")
            mt5.atomic_json(manifest, {"schema": 1, "run_id": str(uuid4()), "source": source,
                                          "created_utc": now(), **repository(source), "request": request})
        record = mt5.read_json(manifest)
    if (record["source"], record["request"]) != (source, request) or any(
            record[key] != value for key, value in repository(source).items()):
        raise ValueError("Resume requires the identical operation, exporter and published commit.")
    return path, record


def xm(args, root):
    ranges = plans(args)
    provenance = {}
    if args.stage == "Dev":
        provenance["provenance"] = mt5.dev_provenance(args.mandate_id, args.retention_ref, args.source_zone)
    approval = history_approval(args) if args.symbol else None
    if not args.symbol and (getattr(args, "run", None) or args.stage != "Probe"
                            or getattr(args, "approve_history", None) or getattr(args, "resume", False)):
        raise ValueError("Discovery requires omitting Run, Symbol, Resume and historical approval.")
    xm_dependencies()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9._ -]{1,79}", args.server):
        raise ValueError("Enter the exact XM demo server name shown in MT5.")
    common = {"terminal": str(terminal(args.terminal)), "server": args.server, "symbol": args.symbol}
    status = mt5.call_worker({**common, "action": "preflight"}, 60)
    if status["status"] != "READY":
        emit({"status": status["status"], "action": "Open XM MT5 and connect the authorized demo session."})
        return 2
    meta = status["preflight"]
    if meta["account_environment"] != "demo":
        raise ValueError("Use an authenticated XM demo session.")
    if not args.symbol:
        emit({"status": "SELECT_EXPLICIT_SYMBOL", "candidates": meta["gold_candidates"]})
        return 2
    if not args.run:
        raise ValueError("Specify a fresh -Run name to record historical probe evidence.")
    common["approval"] = approval
    kinds = ["m1", "tick"] if args.ticks else ["m1"]
    required = (250 if args.ticks else 8) * GIB if args.stage == "Dev" else GIB
    storage(root, required)
    identity = mt5.stable_identity(meta)
    evidence = mt5.load_evidence(mt5.private_root(Path(args.evidence)), identity) if args.evidence else {}
    targets = [(child(root, f"{args.run}-{start:%Y%m%d}"), start, end) for start, end in ranges]
    request = {**provenance, "stage": args.stage, "terminal": common["terminal"], "kinds": kinds, "identity": identity,
               "ranges": [[start.isoformat(), end.isoformat()] for _, start, end in targets],
               "evidence_plan_sha256": mt5.plan_digest(evidence)}
    operation, _ = bind_run(root, args.run, "mt5", request, args.resume)
    result = 0
    with mt5.writer_lock(operation):
        if args.resume:
            finished = set()
            for path in operation.glob("*.result.json"):
                if mt5.redirected(path):
                    raise ValueError("Linked operation results are unsupported.")
                finished.add(mt5.read_json(path)["window"])
            for target, start, _ in targets:
                if start.isoformat() in finished and (
                        not (target / "plan.json").is_file() or not mt5.commitment_path(target).is_file()):
                    raise ValueError("Missing records for a finished MT5 window with retained committed evidence "
                                     f"expected at {target.name}. Manual review required.")
        for target, start, end in targets:
            if not args.resume or not target.exists():
                target.mkdir()
            plan = {**provenance, "schema": mt5.SCHEMA, "action": "acquire", "start": start.isoformat(),
                    "end": end.isoformat(), "stage": args.stage, "chunk_minutes": 60 if args.ticks else 360,
                    "destination": str(target), "terminal": common["terminal"],
                    "kinds": kinds, "identity": identity, "evidence": evidence}

            def checked_worker(message, timeout):
                # Stop before the next SDK request if the disk reserve is exhausted.
                if shutil.disk_usage(root).free < GIB:
                    return {"status": "LOCAL_IO_FAILURE"}
                return mt5.call_worker(message, timeout)

            with mt5.writer_lock(target):
                event = operation / (str(uuid4()) + ".json")
                started = now()
                write_new(event, {"window": start.isoformat(), "started_utc": started, "event": "STARTED"})
                summary = mt5.acquire(target, plan, common, 60, 2, args.resume,
                                      meta, runner=checked_worker)
                code = mt5.outcome(summary["statuses"])[1]
                write_new(event.with_suffix(".result.json"), {"window": start.isoformat(),
                          "finished_utc": now(), "event": summary["outcome"], "exit_code": code})
            emit({"window": start.isoformat(), **summary})
            result = 2 if 2 in (result, code) else max(result, code)
            if code == 2:
                break
    return result


def jforex(args, root):
    ranges = plans(args)
    approval = history_approval(args)
    api = jforex_prerequisites(args)
    build = getattr(args, "client_build", None)
    if not build or not re.fullmatch(r"[0-9]{1,5}(\.[0-9]{1,5}){1,3}", build):
        raise ValueError("Pass the exact numeric JForex About build with -ClientBuild.")
    if args.stage == "Full":
        storage(root, 250 * GIB)
        ranges = list(mt5.windows({"action": "acquire", "start": mt5.TARGET_START.isoformat(),
                                   "end": mt5.TARGET_END.isoformat(), "chunk_minutes": 31 * 1440}))
    windows = [{"folder": child(root, f"{args.run}-{start:%Y%m%d}").name,
                "start_utc": start.isoformat(), "end_exclusive_utc": end.isoformat()}
               for start, end in ranges]
    request = {"stage": args.stage, "windows": windows, "root": str(root), "client_build": build}
    if not args.resume and any(child(root, window["folder"]).exists() for window in windows):
        raise ValueError("Use a fresh run name. An intended desktop folder already exists.")
    operation, record = bind_run(root, args.run, "jforex", request, args.resume)
    with mt5.writer_lock(operation):
        config = operation / "desktop-plan.json"
        settings = desktop_settings(operation, record)
        if config.exists() and mt5.read_json(config) != settings:
            raise ValueError("Desktop settings differ from the approved operation.")
        for window in settings:
            target = child(root, window["folder"])
            store = target.with_name(target.name + ".jforex-commitment")
            if (store.exists() or store.is_symlink()) and (not target.exists() or not args.resume):
                raise ValueError("Retained desktop commitment has no matching export. Preserve both paths.")
            path = Path(window["approval_file"])
            expected = desktop_approval(record, window, approval)
            if path.exists():
                if path.is_symlink() or path.read_bytes() != expected:
                    raise ValueError("Desktop approval differs from the approved operation.")
            elif target.exists():
                raise ValueError("Desktop approval is missing for an existing export.")
            else:
                staging = path.with_name(path.name + ".part")
                mt5.archive_partial(staging)
                with staging.open("xb") as stream:
                    stream.write(expected)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.link(staging, path)
                staging.unlink()
            if target.exists() and (target / "request.txt").exists():
                with mt5.writer_lock(target):
                    request_fields = desktop_request(target, record, window)
                    if request_fields["approval_sha256"] != mt5.sha256(path):
                        raise ValueError("Desktop request differs from its original approval.")
                    # Java validates and completes journaled interruptions before requesting history.
                    inventory(target, "jforex", audit=False, recovery=True)
            elif target.exists() and any(item.suffix in {".csv", ".receipt", ".sealed"} for item in target.iterdir()):
                raise ValueError("Orphan desktop evidence. Preserve the folder.")
        if not config.exists():
            mt5.archive_partial(config.with_name(config.name + ".part"))
            mt5.atomic_json(config, settings)
    emit({**api, "run_id": record["run_id"], "environment": "DEMO", "instrument": "XAU/USD",
          "settings_file": str(config), "windows": settings})
    return 0


def desktop_settings(operation, record):
    request = record["request"]
    return [{**window, "session_id": record["run_id"], "stage": request["stage"],
             "client_build": request["client_build"],
             "approval_file": str(operation / (window["folder"] + ".approval"))}
            for window in request["windows"]]


def desktop_approval(record, window, approval):
    fields = {
        "schema": 1, "source": "JForex", "symbol": "XAU/USD", "environment": "DEMO",
        "stage": window["stage"], "approval": approval,
        "root": record["request"]["root"], "folder": window["folder"],
        "start_epoch_ms": mt5.epoch_ms(datetime.fromisoformat(window["start_utc"])),
        "end_epoch_ms": mt5.epoch_ms(datetime.fromisoformat(window["end_exclusive_utc"])),
        "chunk_ms": 3600000, "session_id": window["session_id"],
        "client_build": window["client_build"], "api_version": API_VERSION,
    }
    if any("\n" in str(value) or "\r" in str(value) for value in fields.values()):
        raise ValueError("Desktop approval fields must be single-line values.")
    return "".join(f"{key}={value}\n" for key, value in fields.items()).encode("utf-8")


def desktop_request(input_path, record, window):
    from scripts.windows.inventory import properties
    request = properties(input_path / "request.txt")
    session = properties(input_path / "session.txt")
    if (record["request"]["root"] != str(input_path.parent)
            or request["stage"] != window["stage"] or request["session_id"] != window["session_id"]
            or session["client_build"] != window["client_build"] or session["api_version"] != API_VERSION
            or datetime.fromisoformat(request["start"]) != datetime.fromisoformat(window["start_utc"])
            or datetime.fromisoformat(request["end_exclusive"]) != datetime.fromisoformat(window["end_exclusive_utc"])):
        raise ValueError("Desktop receipt does not match the authorized window and session.")
    return request


def safe_identity(input_path, source):
    if source == "jforex":
        from scripts.windows.inventory import properties
        session = properties(input_path / "session.txt")
        result = {"provider": "Dukascopy/JForex", "instrument": "XAU/USD", "environment": "DEMO"}
        for key in ("client_build", "api_version"):
            if not re.fullmatch(r"[0-9]{1,5}(\.[0-9]{1,5}){1,3}", session[key]):
                raise ValueError("Invalid desktop version metadata.")
            result[key] = session[key]
        if result["api_version"] != API_VERSION:
            raise ValueError("The desktop API does not match the pinned version.")
        return result
    identity = mt5.read_json(input_path / "plan.json")["identity"]
    result = {"provider": "XM/MT5", "environment": "demo"}
    for field, pattern in (("server", r"[A-Za-z][A-Za-z0-9._ -]{1,79}"),
                           ("symbol", r"[A-Za-z][A-Za-z0-9._#-]{1,31}"),
                           ("sdk_version", r"[0-9]+\.[0-9]+\.[0-9]+")):
        value = identity[field]
        if not re.fullmatch(pattern, value):
            raise ValueError("Unsupported broker metadata format. Review privately.")
        result[field] = value
    if identity["account_environment"] != "demo" or identity["currency_base"] != "XAU" or identity["currency_profit"] != "USD":
        raise ValueError("Unexpected MT5 feed identity.")
    result["terminal_build"] = int(identity["terminal_build"])
    return result


def operation_provenance(root, input_path, source):
    if not re.fullmatch(r".+-[0-9]{8}", input_path.name):
        raise ValueError("Use the exact acquisition folder generated by the launcher.")
    operation = child(root, input_path.name[:-9] + "-operation")
    record = mt5.read_json(operation / "request.json")
    identity = repository(source)
    if record["source"] != source or any(record[key] != value for key, value in identity.items()):
        raise ValueError("Operation provenance does not match this checkout.")
    result = {**identity, "run_id": str(uuid4()), "operation_id": str(record["run_id"])}
    if not re.fullmatch(r"[a-f0-9-]{36}", result["operation_id"]):
        raise ValueError("Invalid operation UUID.")
    if source == "jforex":
        config = desktop_settings(operation, record)
        if mt5.read_json(operation / "desktop-plan.json") != config:
            raise ValueError("Desktop settings differ from the approved operation.")
        window = next((entry for entry in config if entry["folder"] == input_path.name), None)
        if window is None:
            raise ValueError("Desktop folder is outside the approved operation.")
        request = desktop_request(input_path, record, window)
        approval_file = Path(window["approval_file"])
        if (approval_file.is_symlink() or approval_file.read_bytes() !=
                desktop_approval(record, window, mt5.APPROVALS[window["stage"]])
                or request["approval_sha256"] != mt5.sha256(approval_file)):
            raise ValueError("Desktop approval provenance mismatch.")
        result["acquisition_times"] = "UNVERIFIED_DESKTOP"
    else:
        plan = mt5.read_json(input_path / "plan.json")
        saved = record["request"]
        if (plan["stage"] != saved["stage"] or plan["terminal"] != saved["terminal"]
                or plan["destination"] != str(input_path) or plan["identity"] != saved["identity"] or plan["kinds"] != saved["kinds"]
                or [plan["start"], plan["end"]] not in saved["ranges"]
                or mt5.plan_digest(plan["evidence"]) != saved["evidence_plan_sha256"]):
            raise ValueError("MT5 capture plan differs from the authorized operation.")
        events = []
        event_names = {"STARTED", "COMPLETE", "CAPTURE_FAILED", "EVIDENCE_REQUIRED", "UNCLASSIFIED_MISSING_DATA"}
        for path in sorted(operation.glob("*.json")):
            if not re.fullmatch(r"[a-f0-9-]{36}(?:\.result)?\.json", path.name):
                continue
            event = mt5.read_json(path)
            if event["window"] == plan["start"] and event["event"] in event_names:
                timestamp = event.get("started_utc") or event["finished_utc"]
                events.append({"event": event["event"], "utc": datetime.fromisoformat(timestamp).isoformat()})
        result["execution_events"] = sorted(events, key=lambda event: event["utc"])
    return result


def review(args, root, review_path):
    input_path = child(root, args.input)
    if not input_path.is_dir():
        raise ValueError("The acquisition directory does not exist.")
    with mt5.writer_lock(input_path):
        windows, files = inventory(input_path, args.source)
        provenance = operation_provenance(root, input_path, args.source)
        identity = safe_identity(input_path, args.source)
    # The existing replay takes its own MT5 lock. JForex must be stopped in the desktop.
    report = validate(SimpleNamespace(source=args.source, input=input_path, output=review_path / "replay",
                                      cutoff=None, reference=None))
    with mt5.writer_lock(input_path):
        if (windows, files) != inventory(input_path, args.source):
            raise ValueError("Acquisition changed during replay. Stop the exporter and retry.")
    flags = {"timestamp_regressions", "invalid_prices", "invalid_ohlc", "crossed_quotes",
             "out_of_window_rows", "candidate_price_jumps_over_5pct"}
    anomalies = any(any(row.get("diagnostics", {}).get(flag, 0) for flag in flags)
                    or (row["kind"] == "m1" and row.get("diagnostics", {}).get("distinct_rows_same_timestamp", 0))
                    for row in windows)
    good = report["diagnostic_checks_ok"] and not anomalies
    counts = dict(Counter(row["coverage_status"] for row in windows))
    manifest = {"schema": 1, "raw_schema": 2, **provenance, **identity, "windows": windows,
                "validation_status": "DIAGNOSTIC_PASS" if good else "REVIEW_REQUIRED",
                "provider_qualification": "NOT_EVALUATED", "provider_confirmed_limitations": [],
                "known_limitations": ["No missing ratio or market closure inferred from empty data.",
                    "Returned observations alone do not verify completeness.",
                    "Source epochs are not verified UTC unless independently mapped.",
                    "JForex excluded rows are counted by the R1 exporter and cannot be reconstructed."]}
    write_new(review_path / "manifest.json", manifest)
    no_response = {"EMPTY_UNCLASSIFIED", "SDK_NO_HISTORY"}
    coverage = {"requested_chunks": len(windows),
                "chunks_with_owned_observations": sum(row.get("owned_rows", 0) > 0 for row in windows),
                "attempted_chunks_with_no_history": sum(counts.get(state, 0) for state in no_response),
                "unattempted_chunks": counts.get("UNATTEMPTED", 0),
                "independently_evidenced_chunks": counts.get("OBSERVED", 0) if args.source == "mt5" else 0,
                "dated_closure_chunks": counts.get("CALENDAR_CLOSED", 0)}
    write_new(review_path / "coverage.json", {**coverage, "window_counts": counts, "missing_ratio": None,
              "provider_confirmed_limitations": []})
    write_new(review_path / "raw-inventory.json", files)
    write_new(review_path / "execution-log.json", provenance.get("execution_events", []))
    # Replay contains derived prices and free-form fields. Export only generated diagnostic counters.
    summary = {key: {name: value for name, value in report[key].items() if type(value) is int}
               for key in ("ticks", "chart_m1")}
    write_new(review_path / "validation.json", {**summary, "replay_checks_ok": report["diagnostic_checks_ok"],
              "diagnostic_checks_ok": good, "provider_qualification": "NOT_EVALUATED"})
    emit({"validation": manifest["validation_status"], "window_counts": counts, "raw_files": len(files)})
    return 0 if good else 4


def evidence(args, root):
    destination = child(root, args.destination)
    if destination.exists():
        raise ValueError("Choose a fresh destination for validation or packaging.")
    destination.mkdir()
    if args.command == "validate":
        return review(args, root, destination)
    with tempfile.TemporaryDirectory(dir=destination) as scratch:
        review_path = Path(scratch)
        code = review(args, root, review_path)
        package = destination / "evidence.zip"
        with ZipFile(package, "x", compression=ZIP_DEFLATED) as archive:
            checksums = []
            for path in sorted(review_path.glob("*.json")):
                archive.write(path, path.name)
                checksums.append(f"{mt5.sha256(path)}  {path.name}\n")
            archive.writestr("SHA256SUMS", "".join(checksums))
        (destination / "evidence.zip.sha256").write_text(mt5.sha256(package) + "  evidence.zip\n",
                                                         encoding="ascii")
    return code


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    for name in ("preflight", "probe", "acquire", "jforex", "validate", "package"):
        command = commands.add_parser(name)
        command.add_argument("--root", required=True)
        if name in ("probe", "acquire", "jforex"):
            command.add_argument("--run", required=name != "probe")
            command.add_argument("--resume", action="store_true")
            command.add_argument("--window", choices=PILOTS)
            command.add_argument("--authorize-full")
            command.add_argument("--approve-history")
            choices = {"probe": ("Probe",), "acquire": ("Pilot", "Dev", "Full"),
                       "jforex": ("Pilot", "Probe", "Full")}[name]
            command.add_argument("--stage", choices=choices, default=choices[0])
        if name in ("preflight", "probe", "acquire"):
            command.add_argument("--terminal")
        if name in ("probe", "acquire"):
            command.add_argument("--server", required=True)
            command.add_argument("--symbol")
            command.add_argument("--ticks", action="store_true" if name == "acquire" else "store_false",
                                 default=False, help=argparse.SUPPRESS if name == "probe" else None)
            command.add_argument("--evidence")
            if name == "acquire":
                command.add_argument("--mandate-id")
                command.add_argument("--retention-ref")
                command.add_argument("--source-zone")
        if name == "jforex":
            command.add_argument("--client-build")
        if name in ("preflight", "jforex"):
            command.add_argument("--jforex")
            command.add_argument("--api-jar")
        if name == "preflight":
            command.add_argument("--provider", choices=("XM", "JForex"), default="XM")
            command.add_argument("--check-network", action="store_true")
        if name in ("validate", "package"):
            command.add_argument("--source", required=True, choices=tuple(EXPORTERS))
            command.add_argument("--input", required=True)
            command.add_argument("--destination", required=True)
    return cli


def main():
    args = parser().parse_args()
    try:
        if (sys.platform != "win32" or sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8
                or platform.machine().upper() not in {"AMD64", "X86_64"}):
            raise ValueError("Use Windows x64 and Python 3.12 x64.")
        root, free = storage(args.root)
        if args.command == "preflight":
            return preflight(args, root, free)
        if args.command in {"probe", "acquire"}:
            return xm(args, root)
        if args.command == "jforex":
            return jforex(args, root)
        return evidence(args, root)
    except KeyboardInterrupt:
        emit({"status": "INTERRUPTED", "action": "Keep raw files and rerun the identical plan with -Resume."})
        return 130
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        # Only publish controlled messages. Generic exception strings can include private paths or JSON values.
        if type(error) is ValueError and error.args and error.__traceback__.tb_next:
            trace = error.__traceback__
            while trace.tb_next:
                trace = trace.tb_next
            if Path(trace.tb_frame.f_code.co_filename).parent == Path(__file__).parent:
                print(str(error), file=sys.stderr)
                return 2
        print("Operation failed. Check paths, prerequisites, receipts, locks and available disk space locally.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
