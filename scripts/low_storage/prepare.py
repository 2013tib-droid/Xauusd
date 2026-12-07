"""Prepare a single explicitly authorized UTC day for the local HDR2 desktop."""
import argparse
from datetime import UTC, date, datetime, timedelta
import os
from pathlib import Path
import platform
import re
import struct
import sys

from scripts import mt5_history_export as mt5
from scripts.windows import winprep
from .storage import Admission, durable

TOKEN = "ACQUIRE-BOUNDED-UTC-DAY"
CONTROL_BYTES = 1024 * 1024


def prepare(args, system):
    if args.authorize_full != winprep.APPROVAL or args.approve_day != TOKEN:
        raise ValueError("Bounded mode requires explicit full-history and day authorization")
    root = mt5.private_root(Path(args.root))
    cache = mt5.private_root(Path(args.cache))
    if (not root.is_dir() or not cache.is_dir() or root.is_relative_to(cache)
            or cache.is_relative_to(root)):
        raise ValueError("Use distinct private sandbox and dedicated JForex cache roots")
    if not re.fullmatch(r"[0-9]{1,5}(\.[0-9]{1,5}){1,3}", args.client_build):
        raise ValueError("Exact numeric JForex build required")
    daily_peak = 24 * (args.hour_bytes + 65536) + CONTROL_BYTES
    if (args.hour_bytes < 40 or daily_peak > args.staging_bytes
            or args.cache_bytes <= 0):
        raise ValueError("Budget must cover a complete day and custody overhead")
    start = datetime.combine(args.day, datetime.min.time(), UTC)
    end = start + timedelta(days=1)
    if not mt5.TARGET_START <= start < end <= mt5.TARGET_END:
        raise ValueError("Day outside the approved historical target")
    folder = f"{args.run}-{start:%Y%m%d}"
    target = winprep.child(root, folder)
    store = target.with_name(target.name + ".jforex-commitment")
    operation = winprep.child(root, args.run + "-operation")
    existing = (target, store, operation)
    if (any(path.resolve() != path for path in existing)
            or not args.resume and any(path.exists() for path in existing)
            or args.resume and (not operation.exists() or store.exists() and not target.exists())):
        raise ValueError("Unexpected existing custody state")
    stage_used = tree_bytes(root)
    cache_used = tree_bytes(cache)
    admission = Admission(system, root, cache, args.staging_bytes, args.cache_bytes)
    prior_day_bytes = sum(tree_bytes(path) for path in existing if path.exists())
    admission.check(max(CONTROL_BYTES, daily_peak - prior_day_bytes), max(0, args.cache_bytes - cache_used),
                    stage_used=stage_used, cache_used=cache_used)
    api = winprep.jforex_prerequisites(args)
    if winprep.subprocess.check_output(["git", "status", "--porcelain", "--", "scripts/low_storage"],
                                      cwd=winprep.REPO):
        raise ValueError("Use a clean published bounded implementation")
    budget = {"system_path": str(system), "cache_path": str(cache), "staging_bytes": args.staging_bytes,
              "cache_bytes": args.cache_bytes, "hour_bytes": args.hour_bytes}
    request = {"stage": "Bounded", "windows": [{"folder": folder, "start_utc": start.isoformat(),
               "end_exclusive_utc": end.isoformat()}], "root": str(root), "client_build": args.client_build,
               "budget": budget}
    operation, record = winprep.bind_run(root, args.run, "jforex", request, args.resume)
    settings = {**winprep.desktop_settings(operation, record)[0], **budget}
    approval = Path(settings["approval_file"])
    expected = approval_bytes(record, settings)
    with mt5.writer_lock(operation):
        if approval.is_symlink() or approval.exists() and approval.read_bytes() != expected:
            raise ValueError("Bounded approval scope changed")
        if not approval.exists():
            if target.exists():
                raise ValueError("Missing original approval")
            durable(approval, expected)
    return {**api, **settings, "approval_sha256": mt5.sha256(approval), "environment": "DEMO"}


def approval_bytes(record, settings):
    expected = winprep.desktop_approval(record, settings, TOKEN)
    for key in ("system_path", "cache_path", "staging_bytes", "cache_bytes", "hour_bytes"):
        value = str(settings[key])
        if "\n" in value or "\r" in value:
            raise ValueError("Unsafe approval field")
        expected += f"{key}={value}\n".encode()
    return expected


def tree_bytes(root):
    size = 0
    for path in root.rglob("*"):
        if path.resolve(strict=True) != path:
            raise ValueError("Linked storage path")
        if path.is_file():
            size += path.stat().st_size
        elif not path.is_dir():
            raise ValueError("Unknown storage artifact")
    return size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "cache", "run", "client-build", "jforex", "api-jar", "authorize-full", "approve-day"):
        parser.add_argument("--" + name, required=True)
    for name in ("staging-bytes", "cache-bytes", "hour-bytes"):
        parser.add_argument("--" + name, type=int, required=True)
    parser.add_argument("--day", type=date.fromisoformat, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if (sys.platform != "win32" or sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8
            or platform.machine().upper() not in {"AMD64", "X86_64"}):
        parser.error("Use Windows x64 with Python 3.12 x64")
    try:
        system = Path(os.environ["SystemRoot"]).resolve(strict=True)
        winprep.emit(prepare(args, system))
    except (OSError, ValueError, KeyError):
        parser.exit(2, "Bounded preparation refused. Preserve custody and inspect private configuration.\n")


if __name__ == "__main__":
    main()
