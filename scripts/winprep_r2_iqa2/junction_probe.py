"""Windows-only probe: do the MT5 Python archive and directory checks see NTFS junctions?

Run from the root of a candidate checkout on Windows:  python -m scripts.winprep_r2_iqa2.junction_probe OUT.json
Synthetic bytes only. Creates junctions with ``cmd /c mklink /J`` inside a temporary
directory, so no administrator right is needed. Prints and writes a JSON report and
exits 0 whether or not a junction escapes: the report is the evidence. It exits 2
only if the probe itself could not run (for example, not on Windows).
"""

import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

from scripts import mt5_history_export as mt


def junction(link, target):
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True,
                   capture_output=True, text=True)


def predicates(path):
    return {"Path.is_symlink": path.is_symlink(), "os.path.islink": os.path.islink(path),
            "Path.is_junction": getattr(path, "is_junction", lambda: None)(),
            "resolve_differs": path.resolve() != path.absolute()}


def main(out):
    if os.name != "nt":
        print(json.dumps({"status": "NOT_WINDOWS"}))
        return 2
    report = {"python": sys.version, "platform": platform.platform(), "cases": {}}
    with tempfile.TemporaryDirectory() as scratch:
        base = Path(scratch).resolve()
        outside = base / "outside"
        outside.mkdir()

        # Case 1: raw/interrupted is a junction; archive_partial moves uncommitted staging.
        raw = base / "op1" / "raw"
        raw.mkdir(parents=True)
        junction(raw / "interrupted", outside)
        stage = raw / "20230313T1400Z_20230313T1415Z_m1.csv.part"
        stage.write_bytes(b"uncommitted synthetic staging")
        case = {"predicates": predicates(raw / "interrupted")}
        try:
            mt.archive_partial(stage)
            case["refused"] = False
        except ValueError as error:
            case["refused"] = True
            case["message"] = str(error)
        escaped = [p.name for p in outside.iterdir()]
        case.update(staging_still_in_place=stage.exists(), files_outside_private_tree=escaped,
                    escaped=bool(escaped))
        report["cases"]["interrupted_junction_archive_partial"] = case

        # Case 2: the acquisition 'raw' directory itself is a junction (resume path check).
        root = base / "op2"
        root.mkdir()
        target = base / "outside-raw"
        target.mkdir()
        junction(root / "raw", target)
        case = {"predicates": predicates(root / "raw")}
        directory = root / "raw"
        directory.mkdir(exist_ok=True)
        case["acquire_directory_check_refuses"] = directory.is_symlink()
        report["cases"]["raw_directory_junction"] = case

        # Case 3: control, a real symlink is refused by the same code path (needs privilege).
        try:
            raw3 = base / "op3" / "raw"
            raw3.mkdir(parents=True)
            os.symlink(outside, raw3 / "interrupted", target_is_directory=True)
            stage3 = raw3 / "x.csv.part"
            stage3.write_bytes(b"control")
            try:
                mt.archive_partial(stage3)
                report["cases"]["symlink_control"] = {"refused": False}
            except ValueError as error:
                report["cases"]["symlink_control"] = {"refused": True, "message": str(error)}
        except OSError as error:
            report["cases"]["symlink_control"] = {"skipped": type(error).__name__}
    text = json.dumps(report, indent=2, sort_keys=True)
    print(text)
    Path(out).write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "junction_probe.json"))
