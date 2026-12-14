"""Convert a sealed bounded desktop day and its original operation evidence."""
import argparse
import os
from pathlib import Path

from scripts import mt5_history_export as mt5
from scripts.windows import winprep
from .partition import convert
from .prepare import approval_bytes
from .storage import Admission, digest, private_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("raw", "operation", "destination", "cache"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("peak-bytes", "staging-bytes", "cache-bytes"):
        parser.add_argument("--" + key, type=int, required=True)
    args = parser.parse_args()
    try:
        raw, operation, dst, cache = map(mt5.private_root, (args.raw, args.operation, args.destination, args.cache))
        op = mt5.read_json(private_file(operation, "request.json"))
        identity = winprep.repository("jforex")
        if (op["source"] != "jforex" or op["request"]["stage"] != "Bounded"
                or any(op[key] != value for key, value in identity.items())
                or operation.parent != raw.parent):
            raise ValueError("Bounded operation provenance differs")
        windows = winprep.desktop_settings(operation, op)
        if len(windows) != 1 or windows[0]["folder"] != raw.name:
            raise ValueError("Bounded window does not match operation")
        window = {**windows[0], **op["request"]["budget"]}
        approval = private_file(operation, Path(window["approval_file"]).name)
        request = winprep.desktop_request(raw, op, window)
        if approval.read_bytes() != approval_bytes(op, window) or digest(approval) != request["approval_sha256"]:
            raise ValueError("Bounded original approval does not match the raw request")
        system = Path(os.environ["SystemRoot"]).resolve(strict=True) if os.name == "nt" else Path("/")
        admission = Admission(system, dst, cache, args.staging_bytes, args.cache_bytes)
        report = convert(raw, dst, admission, args.peak_bytes, (operation,))
        name = f"{report['day']}.json"
        winprep.emit({"path": name, "sha256": digest(dst / name)})
    except (OSError, ValueError, KeyError):
        parser.exit(2, "Conversion refused. Preserve original custody and inspect the private operation.\n")


if __name__ == "__main__":
    main()
