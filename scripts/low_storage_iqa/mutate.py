"""Targeted mutation testing of low-storage safety controls.

    python scripts/low_storage_iqa/mutate.py <candidate checkout> <output json> [--jobs N]

Each mutant is applied to a private copy of the candidate. A mutant is KILLED when the suite fails.
Both this independent suite and the implementer's own test file are run against every mutant.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
SM, PA, DR, AR, RP, JV = ("scripts/low_storage/storage.py", "scripts/low_storage/partition.py",
                          "scripts/low_storage/drive.py", "scripts/low_storage/archive.py",
                          "scripts/low_storage/replay.py", "scripts/JForexHistoryExport.java")

MUTANTS = [
    ("S1", "A", SM, "required[device] = required.get(device, 0) + claim", "required[device] = claim",
     "no per-volume aggregation"),
    ("S2", "A", SM, "free[device] = min(free.get(device, available), available)",
     "free[device] = max(free.get(device, available), available)", "alias uses max free"),
    ("S3", "A", SM, "for path, claim in ((self.system, WINDOWS_RESERVE),", "for path, claim in ((self.system, 0),",
     "drop Windows reserve"),
    ("S4", "A", SM, 'if device is None or device == "":', "if False:", "accept unknown volume identity"),
    ("S5", "A", SM, "if (stage_growth + stage_used > integer(self.staging_budget)",
     "if (stage_growth > integer(self.staging_budget)", "ignore existing staging"),
    ("S6", "A", SM, "if integer(available) - integer(pending) < CLOUD_RESERVE:",
     "if integer(available) - integer(pending) < 0:", "drop 50 GB cloud floor"),
    ("S7", "A", SM, "if type(value) is not int or value < 0:", "if value is None:", "accept non-integer bytes"),
    ("J1", "A", JV, "if (Math.addExact(staged, stagingGrowth) > stagingBytes || cacheUsed > cacheBytes) {",
     "if (false) {", "Java budget check removed"),
    ("J2", "A", JV, "if (csvBytes > bounded.hourBytes) throw", "if (false) throw", "Java hourly byte cap removed"),
    ("J3", "A", JV, '            expected += "system_path=" + systemPath', '            expected += ""; if (false) expected += "system_path=" + systemPath',
     "approval not bound to budgets"),
    ("J4", "A", JV, "if (windows == null || !Paths.get(windows).toRealPath().equals(Paths.get(systemPath).toRealPath())) {",
     "if (false) {", "SystemRoot binding removed"),
    ("J5", "A", JV, "|| cache.startsWith(directory.getParent()) || directory.getParent().startsWith(cache)) {",
     ") {", "cache/staging overlap allowed"),
    ("P1", "B", PA, "            if actual != expected:", "            if False:", "no Parquet/raw comparison"),
    ("P2", "B", PA, 'if len(windows) != 24 or any(w["coverage_status"] not in {"OBSERVED", "EMPTY_UNCLASSIFIED"} for w in windows):',
     "if len(windows) != 24:", "anomalous hours accepted"),
    ("P3", "B", PA, "        self.admission.check(len(data), stage_used=self.staged + current)\n", "",
     "no admission during Parquet write"),
    ("P4", "B", PA, "        if manifest_path.is_symlink() or manifest_path.read_bytes() != canonical(expected):",
     "        if manifest_path.is_symlink():", "existing manifest not compared"),
    ("P5", "B", PA, "    if list(custody(roots)) != artifacts:", "    if False:", "custody re-check removed"),
    ("D1", "D", PA, "                        or (previous is not None and stamp < previous)):", "                        ):",
     "replay ordering check removed"),
    ("D2", "D", PA, "                        or index != (ordinal + 1 if hour == owner else 0)", "",
     "source ordinal check removed"),
    ("D3", "D", PA, '            if count != manifest["rows"]:', "            if False:", "row count check removed"),
    ("D4", "D", PA, '        if (manifest["start_ms"], manifest["end_ms"]) != (day, day + DAY_MS):', "        if False:",
     "day identity check removed"),
    ("D5", "D", PA, "if not bid.is_finite() or not ask.is_finite() or bid <= 0 or ask < bid:",
     "if not bid.is_finite() or not ask.is_finite():", "crossed quotes accepted"),
    ("D6", "D", RP, "                if len(rows) == max_rows_15m:", "                if len(rows) > max_rows_15m:",
     "row bound off by one"),
    ("D7", "D", RP, "    if current is not None:\n        raise", "    if False:\n        raise", "trailing coverage ignored"),
    ("D8", "D", RP, "    if drive_sha(encoded) != args.partition_catalog_sha256:", "    if False:",
     "catalog digest not checked"),
    ("C1", "C", DR, '        if verified.hexdigest() != record["sha256"]:', "        if False:", "readback hash ignored"),
    ("C2", "C", DR, '                or (record.get("version") and record["version"] != info["version"])):', "                ):",
     "version pin ignored"),
    ("C3", "C", DR, '        if data.get("nextPageToken") or len(data["files"]) > 1:', "        if False:",
     "duplicate keys accepted"),
    ("C4", "C", DR, '        if (permissions.get("nextPageToken") or len(entries) != 1', "        if (False and len(entries) != 1",
     "owner-only check disabled"),
    ("C5", "C", DR, '            if (response.headers.get("content-range") != f"bytes {offset}-{end}/{size}"',
     "            if (False", "range check removed"),
    ("C6", "C", DR, '        if partial.stat().st_size != record["bytes"] or digest(partial) != record["sha256"]:',
     "        if False:", "download digest ignored"),
    ("C7", "C", DR, '        if result.status == 401:\n            raise AuthorizationExpired',
     '        if result.status == 401:\n            raise Retryable', "expired auth retried"),
    ("C8", "C", DR, '        if reasons & {"storageQuotaExceeded", "dailyLimitExceeded", "quotaExceeded"}:',
     "        if False:", "quota treated as generic"),
    ("C9", "C", AR, "\n        self.retry(lambda: self.drive.readback(record))\n", "\n", "publication without readback"),
    ("C10", "C", AR, '        if canonical(receipt.get("restored")) != canonical(expected):',
     "        if False:", "backup restore not verified"),
    ("C11", "C", AR, '                or receipt["account_id"].casefold() == primary.casefold()',
     "", "same account allowed despite a signed restore"),
    ("C12", "C", AR, '        raise PermissionError("This archive workflow never deletes source artifacts")',
     "        return True", "deletion authorized"),
    ("C13", "C", AR, '        if unique is not None and unique["id"] != record["id"]:', "        if False:",
     "post-upload uniqueness ignored"),
    ("C14", "C", AR, '"backup_verified": provenance is not None', '"backup_verified": True',
     "backup claimed without restore"),
    ("C15", "C", AR, "            cloud_admit(self.drive.usage(), size)\n", "", "cloud reserve skipped"),
    ("C16", "C", AR, '        if (record["bytes"], record["sha256"], record["id"]) != (size, sha, file_id):',
     "        if False:", "journal identity conflict ignored"),
    ("C17", "C", AR, "        if path.stat().st_size != size or digest(path) != sha:\n            raise RemoteError(\"Local artifact digest mismatch\")",
     "        if False:\n            raise RemoteError(\"Local artifact digest mismatch\")", "local digest before upload ignored"),
]


def apply(root, path, old, new):
    target = root / path
    text = target.read_text()
    if text.count(old) != 1:
        raise SystemExit(f"mutant anchor not unique in {path}: {old[:60]!r}")
    target.write_text(text.replace(old, new))


def pytest(root, tests, extra=()):
    env = {**os.environ, "LSIQA_CANDIDATE": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
    start = time.time()
    done = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-rf", "-p", "no:cacheprovider", *extra, *tests],
                          cwd=root, env=env, capture_output=True, text=True, timeout=1800)
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    failed = [line.split("::", 1)[-1][:120] for line in lines if line.startswith("FAILED")]
    return {"passed": done.returncode == 0, "killed": done.returncode == 1 and bool(failed),
            "summary": (lines[-1:] or [""])[0][:160],
            "first_failure": failed[0] if failed else None, "seconds": round(time.time() - start, 1)}


def run_one(candidate, mutant):
    ident, track, path, old, new, label = mutant
    with tempfile.TemporaryDirectory(prefix=f"mut-{ident}-") as work:
        root = Path(work) / "c"
        shutil.copytree(candidate, root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        if old:
            apply(root, path, old, new)
        independent = pytest(root, [str(HERE)], ["-k", "not sweep and not local_write_crash"])
        implementer = pytest(root, ["scripts/low_storage/test_low_storage.py"])
        if path.endswith(".java"):
            probe = subprocess.run([sys.executable, "-m", "scripts.low_storage.check_exporter"], cwd=root,
                                   capture_output=True, text=True)
            implementer = {**implementer, "killed": implementer["killed"] or probe.returncode != 0,
                           "summary": implementer["summary"] + f" | check_exporter rc={probe.returncode}"}
    return {"id": ident, "track": track, "file": path, "mutation": label,
            "independent": independent, "implementer": implementer}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    for mutant in MUTANTS:                     # validate anchors up front
        text = (args.candidate / mutant[2]).read_text()
        assert text.count(mutant[3]) == 1, mutant[0]
    selected = [m for m in MUTANTS if not args.only or m[0] in args.only]
    control = run_one(args.candidate.resolve(), ("CONTROL", "-", SM, "", "", "unmutated copy"))
    if not control["independent"]["passed"] or not control["implementer"]["passed"]:
        raise SystemExit(f"control run failed; mutation results would be meaningless: {control}")
    with ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda m: run_one(args.candidate.resolve(), m), selected))
    for r in results:
        print(r["id"], "IND", "KILLED" if r["independent"]["killed"] else "SURVIVED",
              "IMPL", "KILLED" if r["implementer"]["killed"] else "SURVIVED", "-", r["mutation"])
    args.output.write_text(json.dumps({"control": control, "mutants": results}, indent=2) + "\n")


if __name__ == "__main__":
    main()
