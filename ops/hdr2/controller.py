"""Windows owner launcher backend. Exporters run from verified source copies."""

import hashlib
import importlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile

DEPENDENCY = "6580f4f3ad62387a3e374de90dff59af8e34e5e7"
SOURCES = {
    "mt5_history_export.py": "eada2baf04e206172e9a21dd529f6739994da214cb953403e3df38d54b17ca62",
    "probe_mt5_history.py": "9ea800441367fd232541e6d9eb41d3252ee2f01564087ce21d49efe0f8fc2407",
    "validate_broker_history.py": "e505c223ceee1c625be5558a6a5da0eeae28a8d36aff96ec0eb89208eb7d947e",
}
PINS = {"MetaTrader5": "5.0.6231", "numpy": "2.5.5"}
START = "2026-11-30T14:00:00Z"
END = "2026-11-30T15:00:00Z"
CAPTURES = {"pilot": "acquire", "probes": "probe"}
OPERATIONS = ("runtime", "prepare", "preflight", "pilot", "probes", "validate", "status", "evidence")
STATUSES = frozenset("""
    OBSERVED EMPTY_UNCLASSIFIED SDK_NO_HISTORY TIMEOUT SDK_TIMEOUT IPC_CONNECT_FAILURE
    DISCONNECTED SDK_FAILURE SDK_EXCEPTION OUTSIDE_WINDOW FEED_IDENTITY_CHANGED SESSION_CHANGED
    AUTH_FAILURE UNEXPECTED_BROKER_OR_SERVER UNSUPPORTED_PLATFORM MT5_UNAVAILABLE LOCAL_IO_FAILURE
    SDK_PERMISSION_FAILURE INVALID_SYMBOL SYMBOL_NOT_VISIBLE UNEXPECTED_INSTRUMENT
    UNSUPPORTED_ACCOUNT_MODE SDK_VERSION_MISMATCH UNSUPPORTED UNEXPECTED_SDK_SCHEMA
    WORKER_FAILURE WORKER_PROTOCOL_FAILURE
""".split())
DIAGNOSTIC_FILES = ("normalized/ticks.csv", "normalized/chart_m1.csv", "derived/m1.csv",
                    "derived/m5.csv", "derived/m15.csv", "derived/interior_gaps.csv")
DIAGNOSTIC_COUNTS = ("raw_rows", "timestamp_regressions", "invalid_timestamps", "invalid_prices",
                     "crossed_quotes", "conflicting_m1_groups", "non_observed_chunks",
                     "unattempted_chunks")


class Blocked(Exception):
    pass


def clean_env():
    return {key: value for key, value in os.environ.items() if not key.upper().startswith("PYTHON")}


def verified_sources(repo):
    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True).stdout

    try:
        git("merge-base", "--is-ancestor", DEPENDENCY, "HEAD")
        candidate = git("rev-parse", "HEAD").decode().strip()
        if git("status", "--porcelain", "--untracked-files=no", "--", "ops/hdr2"):
            raise Blocked("LAUNCHER_MODIFIED")
        sources = {}
        for name, digest in SOURCES.items():
            content = (repo / "scripts" / name).read_bytes().replace(b"\r\n", b"\n")
            if hashlib.sha256(content).hexdigest() != digest:
                raise Blocked("DEPENDENCY_MISMATCH")
            sources[name] = content
        if not re.fullmatch("[a-f0-9]{40}", candidate):
            raise Blocked("DEPENDENCY_MISMATCH")
        return candidate, sources
    except (OSError, subprocess.CalledProcessError) as error:
        raise Blocked("GIT_OR_DEPENDENCY_UNAVAILABLE") from error


def runtime(require_packages):
    if (sys.platform != "win32" or platform.machine().upper() not in {"AMD64", "X86_64"}
            or sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8):
        raise Blocked("WINDOWS_X64_PYTHON_312_REQUIRED")
    if not require_packages:
        return
    if sys.prefix == sys.base_prefix:
        raise Blocked("ISOLATED_VENV_REQUIRED")
    for name, pin in PINS.items():
        try:
            if metadata.version(name) != pin:
                raise Blocked("DEPENDENCY_VERSION_MISMATCH")
            if importlib.import_module(name).__version__ != pin:
                raise Blocked("DEPENDENCY_VERSION_MISMATCH")
        except (metadata.PackageNotFoundError, ImportError, OSError) as error:
            raise Blocked("DEPENDENCY_UNAVAILABLE") from error


def configuration(config):
    if not isinstance(config, dict) or set(config) != {"terminal", "server", "symbol"}:
        raise Blocked("INVALID_CONFIGURATION")
    terminal, server, symbol = (config[key] for key in ("terminal", "server", "symbol"))
    if (not isinstance(terminal, str) or not Path(terminal).is_absolute()
            or Path(terminal).name.lower() != "terminal64.exe" or not Path(terminal).is_file()
            or not isinstance(server, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", server)
            or not isinstance(symbol, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+#-]{0,63}", symbol)):
        raise Blocked("INVALID_CONFIGURATION")
    return ["--terminal", terminal, "--server", server, "--symbol", symbol]


def command(operation, root, common=()):
    if operation == "validate":
        return ["validate", "--input", str(root / "pilot"), "--output", str(root / "diagnostics")]
    if operation == "preflight":
        return ["preflight", *common]
    if operation not in CAPTURES:
        raise Blocked("OPERATION_NOT_AVAILABLE")
    output = root / operation
    args = [CAPTURES[operation], *common, "--output", str(output)]
    if operation == "pilot":
        args += ["--start", START, "--end", END]
    if (output / "plan.json").exists():
        args += ["--resume"]
    return args


def invoke(stage, args):
    result = subprocess.run([sys.executable, "-X", "utf8", "-m", "scripts.mt5_history_export", *args],
                            cwd=stage, env=clean_env(), capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    # The exporter prints preflight metadata and sometimes local paths. Keep them out of the console.
    try:
        preflight, _ = json.JSONDecoder().raw_decode(result.stdout.lstrip())
        status = preflight["status"]
        if status in STATUSES:
            raise Blocked(status)
        if status == "READY" and result.returncode == 0:
            return True
    except (ValueError, KeyError, TypeError):
        pass
    return result.returncode == 0 and args[0] != "preflight"


def read_capture(exporter, directory, action):
    result = {"status": "NOT VERIFIED", "receipts": [], "monthly": {}, "products": {}}
    if not (directory / "plan.json").is_file():
        return result
    with exporter.writer_lock(directory):
        plan = exporter.read_json(directory / "plan.json")
        if (plan["action"] != action or plan["schema"] != exporter.SCHEMA or plan["kinds"] != ["m1", "tick"]
                or (action == "acquire" and (plan["start"], plan["end"], plan["chunk_minutes"]) !=
                    (START.replace("Z", "+00:00"), END.replace("Z", "+00:00"), 360))):
            raise Blocked("CAPTURE_PLAN_MISMATCH")
        observed = 0
        expected = 0
        for key, kind, start, end in exporter.jobs(plan):
            expected += 1
            marker = exporter.checkpoint(directory, key)
            entry = exporter.read_json(marker) if marker.is_file() else None
            receipt = {"window": key, "status": "UNATTEMPTED"}
            if entry is not None:
                exporter.verify_checkpoint(directory, key, entry, kind, start, end)
                status = entry["status"]
                if status not in STATUSES:
                    raise Blocked("INVALID_RECEIPT")
                receipt["status"] = status
                if status == "OBSERVED":
                    rows, size = (entry[field] for field in ("row_count", "bytes"))
                    first, last = (entry[field] for field in ("first_epoch_ms", "last_epoch_ms"))
                    if (any(type(value) is not int for value in (rows, size, first, last))
                            or rows <= 0 or size <= 0
                            or not exporter.epoch_ms(start) <= first <= last < exporter.epoch_ms(end)):
                        raise Blocked("INVALID_RECEIPT")
                    receipt.update(rows=rows, bytes=size, first_utc=exporter.utc_iso(first),
                                   last_utc=exporter.utc_iso(last), sha256=entry["sha256"])
                    observed += 1
                    month = result["monthly"].setdefault(start.strftime("%Y-%m"), {})
                    for group in (result["products"], month):
                        total = group.setdefault(kind, {"rows": 0, "bytes": 0, "first_utc": receipt["first_utc"]})
                        total["rows"] += rows
                        total["bytes"] += size
                        total["last_utc"] = receipt["last_utc"]
            result["receipts"].append(receipt)
        summary = directory / "acquisition_summary.json"
        if summary.is_file():
            counts = {}
            for receipt in result["receipts"]:
                status = receipt["status"]
                counts[status] = counts.get(status, 0) + 1
            if exporter.read_json(summary)["statuses"] != counts:
                raise Blocked("ACQUISITION_SUMMARY_MISMATCH")
            result["status"] = "OBSERVED" if expected and observed == expected else "INCOMPLETE"
        else:
            result["status"] = "INTERRUPTED_OR_IN_PROGRESS"
        return result


def diagnostic(exporter, root, pilot):
    directory = root / "diagnostics"
    summary = directory / "diagnostic_summary.json"
    if pilot["status"] != "OBSERVED" or not summary.is_file():
        return {"status": "NOT VERIFIED"}
    with exporter.writer_lock(directory):
        result = exporter.read_json(summary)
        binding = root / "validation_receipt.json"
        if (not binding.is_file() or exporter.read_json(binding) !=
                {"capture": pilot, "summary_sha256": exporter.sha256(summary)}):
            return {"status": "NOT VERIFIED"}
        if (result["source"] != "mt5" or result["qualification"] != "DIAGNOSTIC_ONLY"
                or result["diagnostic_checks_ok"] is not True):
            return {"status": "FAILED"}
        fingerprints = {}
        for name in DIAGNOSTIC_FILES:
            digest = exporter.sha256(directory / name)
            if digest != result["fingerprints"].get(str(Path(name))):
                raise Blocked("DIAGNOSTIC_FINGERPRINT_MISMATCH")
            fingerprints[name] = digest
        counts = {kind: {field: result[kind][field] for field in DIAGNOSTIC_COUNTS
                         if type(result[kind].get(field)) is int and result[kind][field] >= 0}
                  for kind in ("ticks", "chart_m1")}
        return {"status": "DIAGNOSTIC_ONLY", "counts": counts, "fingerprints": fingerprints}


def evidence(candidate, captures, diagnostics, shell):
    if not re.fullmatch(r"(?:5\.1|7\.\d+)\.\d+(?:\.\d+)?", shell):
        raise Blocked("INVALID_SHELL_VERSION")
    return {
        "candidate_sha": candidate, "dependency_sha": DEPENDENCY, "independent_hdr2_qa": "PENDING",
        "runtime": {"platform": "Windows x64", "powershell": shell, "python": platform.python_version(),
                    "dependencies": PINS},
        "acquisition": captures, "diagnostics": diagnostics,
        "actual_xm_connectivity": "NOT VERIFIED", "historical_acquisition": "NOT VERIFIED",
        "historical_coverage": "NOT VERIFIED", "broker_clock_and_calendar": "NOT VERIFIED",
        "data_rights_and_source_independence": "NOT VERIFIED",
        "provider_qualification": "NO QUALIFIED PROVIDER", "phase_04": "UNAUTHORIZED",
        "sharing": "OWNER REVIEW REQUIRED",
    }


def run(operation, root, shell, config, candidate, stage, exporter):
    root = exporter.private_root(root)
    if shutil.disk_usage(root).free < 2 * 1024**3:
        raise Blocked("INSUFFICIENT_DISK_SPACE")
    with exporter.writer_lock(root):
        if operation in ("preflight", *CAPTURES):
            args = command(operation, root, configuration(config))
            if operation == "pilot":
                (root / "validation_receipt.json").unlink(missing_ok=True)
            ok = invoke(stage, args)
            if operation == "preflight":
                if not ok:
                    raise Blocked("PREFLIGHT_FAILED")
                return {"status": "READY"}
            capture = read_capture(exporter, root / operation, CAPTURES[operation])
            if not ok or capture["status"] != "OBSERVED":
                return {"status": "ACQUISITION_NOT_VERIFIED", "capture": capture}
            return capture
        pilot = read_capture(exporter, root / "pilot", "acquire")
        if operation == "validate":
            binding = root / "validation_receipt.json"
            binding.unlink(missing_ok=True)
            if pilot["status"] != "OBSERVED":
                raise Blocked("PILOT_NOT_OBSERVED")
            previous = root / "diagnostics" / "diagnostic_summary.json"
            if previous.parent.is_dir():
                with exporter.writer_lock(previous.parent):
                    previous.unlink(missing_ok=True)
            ok = invoke(stage, command(operation, root))
            summary = root / "diagnostics" / "diagnostic_summary.json"
            if not summary.is_file():
                raise Blocked("VALIDATION_FAILED")
            if not ok and exporter.read_json(summary).get("diagnostic_checks_ok") is not False:
                raise Blocked("VALIDATION_FAILED")
            if read_capture(exporter, root / "pilot", "acquire") != pilot:
                raise Blocked("PILOT_CHANGED_DURING_VALIDATION")
            exporter.atomic_json(binding, {"capture": pilot, "summary_sha256": exporter.sha256(summary)})
            return diagnostic(exporter, root, pilot)
        captures = {"pilot": pilot, "probes": read_capture(exporter, root / "probes", "probe")}
        diagnostics = diagnostic(exporter, root, pilot)
        if operation == "evidence":
            packet = evidence(candidate, captures, diagnostics, shell)
            exporter.atomic_json(root / "evidence-review.json", packet)
            return {"status": "OWNER REVIEW REQUIRED"}
        if operation == "status":
            return {"acquisition": captures, "diagnostics": diagnostics}
        raise Blocked("OPERATION_NOT_AVAILABLE")


def main():
    try:
        operation, storage, shell = sys.argv[1:]
        if operation not in OPERATIONS:
            raise Blocked("OPERATION_NOT_AVAILABLE")
        runtime(False)
        if operation == "runtime":
            return 0
        repo = Path(__file__).resolve().parents[2]
        candidate, sources = verified_sources(repo)
        if operation == "prepare":
            return 0
        runtime(True)
        config = json.loads(os.environ.pop("XAUUSD_HDR2_OPS_SETTINGS", "null"))
        root = Path(storage)
        with tempfile.TemporaryDirectory(prefix="exporter-", dir=root) as temporary:
            stage = Path(temporary)
            (stage / "scripts").mkdir()
            for name, content in sources.items():
                (stage / "scripts" / name).write_bytes(content)
            sys.path.insert(0, temporary)
            exporter = importlib.import_module("scripts.mt5_history_export")
            result = run(operation, root, shell, config, candidate, stage, exporter)
            print(json.dumps(result, indent=2))
        return 2 if result.get("status") in {"FAILED", "NOT VERIFIED", "ACQUISITION_NOT_VERIFIED"} else 0
    except Blocked as error:
        print(str(error))
        return 2
    except KeyboardInterrupt:
        print("INTERRUPTED")
        return 2
    except (OSError, ValueError, KeyError, TypeError, ImportError):
        print("LOCAL_IO_OR_INTEGRITY_CHECK_FAILED")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
