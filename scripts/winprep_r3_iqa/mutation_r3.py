"""Targeted mutation run for the R3 safeguards (disposable copies only).

    python scripts/winprep_r3_iqa/mutation_r3.py <candidate-checkout> <work-dir> [--jobs N] [--only ID,...]

For each mutant, the candidate checkout (with this QA directory overlaid) is copied into
``<work-dir>/<ID>``, exactly one source edit is applied (the original text must occur exactly
once), and two suites run separately:

* CAND: every candidate-authored test (``tests scripts`` without this directory and without the
  earlier R2 QA directory, which is not part of the candidate tree);
* IQA3: this audit's independent suite (``scripts/winprep_r3_iqa``).

A mutant is KILLED by a suite when that suite fails. The candidate checkout is never modified.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

EXPORTER = "scripts/mt5_history_export.py"
LAUNCHER = "scripts/windows/winprep.py"

MUTANTS = {
    "NULL": ("control: semantically null edit", EXPORTER,
             "def verify_extension(key, entry, previous):\n",
             "def verify_extension(key, entry, previous):\n    pass\n"),
    # NEW-06: finalized windows
    "X1": ("verify_extension: drop FINAL reopen refusal", EXPORTER,
           '    if previous and previous["status"] in FINAL:\n        raise ValueError(f"Snapshot publication reopens a final window: {key}")\n', ""),
    "X2": ("verify_extension: drop exactly-one-appended-attempt rule", EXPORTER,
           "    elif (len(attempts) != len(history) + 1 or attempts[:-1] != history\n          or (not history",
           "    elif ((not history"),
    "X3": ("verify_extension: drop first-attempt history_sync=UNKNOWN rule", EXPORTER,
           '\n          or (not history and entry.get("history_sync") != "UNKNOWN")):', "):"),
    "X4": ("verify_extension: closures may carry attempts", EXPORTER,
           '        if previous or attempts:\n            raise ValueError(f"Closure has acquisition attempts for {key}")\n',
           "        pass\n"),
    # NEW-08: retained ledger checks
    "L1": ("committed_receipts: drop plan-order rule for first publications", EXPORTER,
           "        if prior is None and key != next(next_window, None):\n", "        if False:\n"),
    "L2": ("committed_receipts: drop committed window identity check", EXPORTER,
           "                known[key][0], known[key][1].isoformat(), known[key][2].isoformat()):\n            raise ValueError(\"Committed checkpoint window mismatch\")",
           "                known[key][0], known[key][1].isoformat(), known[key][2].isoformat()) and False:\n            raise ValueError(\"Committed checkpoint window mismatch\")"),
    "L3": ("committed_receipts: drop plan fingerprint check", EXPORTER,
           '        if entry.get("plan_sha256") != plan_hash:\n            raise ValueError("Committed checkpoint plan fingerprint mismatch")\n', ""),
    "L4": ("committed_receipts: drop verify_extension over ledger history", EXPORTER,
           "        verify_extension(key, entry, prior)\n        latest[key] = entry\n", "        latest[key] = entry\n"),
    "I1": ("verify_retained: drop intent plan-order check", EXPORTER,
           "        if key not in committed and key != next((key for key in known if key not in committed), None):\n",
           "        if False:\n"),
    "I2": ("verify_retained: drop intent digest check", EXPORTER,
           "        if plan_digest(entry) != digest:\n            raise ValueError(\"Registered snapshot publication fingerprint mismatch\")\n", ""),
    "I3": ("verify_retained: drop verify_extension for the intent", EXPORTER,
           "        verify_extension(key, entry, committed.get(key))\n    markers", "    markers"),
    "I4": ("verify_retained: drop uncommitted-marker digest check", EXPORTER,
           "    if intent and intent[0] in markers and intent[0] not in committed:\n", "    if False:\n"),
    "I5": ("verify_retained: intent read only from published .pending (no .pending.part fallback)", EXPORTER,
           "        intent_path = pending if pending.exists() or pending.is_symlink() else prepared\n",
           "        intent_path = pending\n"),
    "R1": ("recover_attempts: unregistered pending silently deleted instead of refused", EXPORTER,
           "            if read_json(pending) != committed.get(pending.stem):\n", "            if False:\n"),
    "R2": ("recover_attempts: unregistered pending committed (R2 behaviour restored)", EXPORTER,
           "            if read_json(pending) != committed.get(pending.stem):\n                raise ValueError(\"Unregistered snapshot publication. Preserve evidence for manual review.\")\n            pending.unlink()\n",
           "            if read_json(pending) != committed.get(pending.stem):\n                with commitment(root, plan) as db, db:\n                    db.execute(\"INSERT INTO pending VALUES (1, ?, ?)\", (pending.stem, plan_digest(read_json(pending))))\n                intent = (pending.stem, plan_digest(read_json(pending)))\n                continue\n            pending.unlink()\n"),
    "R3": ("recover_attempts: drop pending/intent window conflict check", EXPORTER,
           "        elif pending.stem != intent[0]:\n", "        elif False:\n"),
    "R4": ("recover_attempts: drop multiple-pending refusal", EXPORTER,
           "    if len(pendings) > 1:\n", "    if False:\n"),
    "R5": ("recover_attempts: drop verify_checkpoint before committing the intent", EXPORTER,
           "        verify_checkpoint(root, key, entry, *known[key], plan.get(\"evidence\", {}), plan_digest(plan), stage=stage)\n        if not pending.exists():",
           "        if not pending.exists():"),
    "C1": ("commit_attempt: accept publication without retained intent", EXPORTER,
           "        if intent != (key, digest):\n", "        if intent and intent != (key, digest):\n"),
    "P1": ("publish_attempt: publish .pending before registration (R2 ordering)", EXPORTER,
           "    with commitment(root, plan) as db, db:\n        db.execute(\"INSERT INTO pending VALUES (1, ?, ?)\", (key, plan_digest(entry)))\n    os.replace(prepared, pending)\n",
           "    os.replace(prepared, pending)\n    with commitment(root, plan) as db, db:\n        db.execute(\"INSERT INTO pending VALUES (1, ?, ?)\", (key, plan_digest(entry)))\n"),
    "V1": ("verify_checkpoint: stability rule for OBSERVED only (R2)", EXPORTER,
           '    if entry["status"] in {"OBSERVED", "STABLE_COVERAGE_UNKNOWN"}:\n',
           '    if entry["status"] == "OBSERVED":\n'),
    "V2": ("verify_checkpoint: drop last-attempt consistency", EXPORTER,
           '    if entry["status"] != "CALENDAR_CLOSED" and (\n            not attempts or',
           '    if False and (\n            not attempts or'),
    "V3": ("verify_checkpoint: accept any staged bytes during recovery", EXPORTER,
           "            if redirected(stage) or not stage.is_file() or stage.stat().st_size != entry[\"bytes\"] or sha256(stage) != digest:\n",
           "            if False:\n"),
    # NEW-07: archive and path redirection
    "A1": ("redirected(): drop resolve() comparison", EXPORTER,
           "    return path.is_symlink() or path.is_junction() or path.resolve() != path.absolute()\n",
           "    return path.is_symlink() or path.is_junction()\n"),
    "A2": ("redirected(): drop is_junction()", EXPORTER,
           "    return path.is_symlink() or path.is_junction() or path.resolve() != path.absolute()\n",
           "    return path.is_symlink() or path.resolve() != path.absolute()\n"),
    "A3": ("redirected(): is_symlink() only (R2 semantics)", EXPORTER,
           "    return path.is_symlink() or path.is_junction() or path.resolve() != path.absolute()\n",
           "    return path.is_symlink()\n"),
    "A4": ("archive_partial: drop staging-directory and file checks", EXPORTER,
           "    if redirected(path.parent) or redirected(path):\n", "    if path.is_symlink():\n"),
    "A5": ("archive_partial: archive directory checked with is_symlink() only", EXPORTER,
           "        if redirected(archive):\n", "        if archive.is_symlink():\n"),
    "A6": ("acquire: raw/checkpoints checked with is_symlink() only", EXPORTER,
           "        if redirected(directory):\n            raise ValueError(\"Linked acquisition directories are unsupported\")\n",
           "        if directory.is_symlink():\n            raise ValueError(\"Linked acquisition directories are unsupported\")\n"),
    "A7": ("acquire: drop root/plan redirection check", EXPORTER,
           "    if any(redirected(path) for path in (root, manifest, intent)):\n",
           "    if any(path.is_symlink() for path in (manifest, intent)):\n"),
    "A8": ("acquire: create raw/checkpoints before checking them (R2 order)", EXPORTER,
           "        if redirected(directory):\n            raise ValueError(\"Linked acquisition directories are unsupported\")\n        directory.mkdir(exist_ok=True)\n",
           "        directory.mkdir(exist_ok=True)\n        if directory.is_symlink():\n            raise ValueError(\"Linked acquisition directories are unsupported\")\n"),
    "A9": ("verify_chain: is_symlink() only for raw/checkpoints/plan", EXPORTER,
           '    if any(redirected(path) for path in (root / "raw", root / "checkpoints", root / "plan.json")):\n',
           '    if any(path.is_symlink() for path in (root / "raw", root / "checkpoints", root / "plan.json")):\n'),
    # R2 audit M12: local earlier-gap check in verify_chain (must stay killed)
    "G1": ("verify_chain: drop local earlier-gap check (R2 audit M12)", EXPORTER,
           '            if gap:\n                raise ValueError("Snapshot chain is missing an earlier checkpoint")\n',
           "            pass\n"),
    # NEW-06 launcher
    "W1": ("launcher: drop finished-window record check", LAUNCHER,
           "        if args.resume:\n            finished = set()\n", "        if False:\n            finished = set()\n"),
    "W2": ("launcher: finished check only looks at plan.json", LAUNCHER,
           "not (target / \"plan.json\").is_file() or not mt5.commitment_path(target).is_file()):",
           "not (target / \"plan.json\").is_file()):"),
    "W3": ("launcher: finished check only looks at the ledger", LAUNCHER,
           "not (target / \"plan.json\").is_file() or not mt5.commitment_path(target).is_file()):",
           "not mt5.commitment_path(target).is_file()):"),
}

SUITES = {
    "CAND": ["tests", "scripts", "--ignore=scripts/winprep_r3_iqa", "--ignore=scripts/winprep_r2_iqa"],
    "IQA3": ["scripts/winprep_r3_iqa"],
}


def run_suite(directory, args, env):
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *args],
                            cwd=directory, env=env, capture_output=True, text=True, timeout=3600)
    first = next((line for line in result.stdout.splitlines() if line.startswith("FAILED")), "")
    tail = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else result.stderr[-200:]
    return {"killed": result.returncode != 0, "first_failure": first[7:150], "summary": tail[-120:]}


def mutate(identifier, source, work, env):
    """Apply one mutant, or several joined with ``+`` (paired removal of layered safeguards)."""
    parts = identifier.split("+")
    description = " AND ".join(MUTANTS[part][0] for part in parts)
    target = work / identifier
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
    files = []
    for part in parts:
        _, relative, old, new = MUTANTS[part]
        path = target / relative
        text = path.read_text()
        if text.count(old) != 1:
            return {"id": identifier, "description": description, "error": f"{part} anchor occurs {text.count(old)} times"}
        path.write_text(text.replace(old, new))
        files.append(relative)
    record = {"id": identifier, "description": description, "file": ",".join(sorted(set(files)))}
    for name, args in SUITES.items():
        record[name] = run_suite(target, args, env)
    shutil.rmtree(target)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    chosen = args.only.split(",") if args.only else list(MUTANTS)
    with ThreadPoolExecutor(args.jobs) as pool:
        records = list(pool.map(lambda m: mutate(m, args.source.resolve(), args.work.resolve(), env), chosen))
    for record in records:
        print(json.dumps(record, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
