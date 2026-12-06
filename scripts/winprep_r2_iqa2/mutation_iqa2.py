"""Mutation verification for the HDR2 WINPREP R2 second independent QA pass.

Usage: python mutation_iqa2.py DISPOSABLE_CANDIDATE_WORKTREE PYTHON [ONLY,IDS]
Run only in a disposable detached worktree of 65ab0920 that also contains
scripts/winprep_r2_iqa2/. Each mutant is written, tested and reverted; the script
refuses to start if the worktree has tracked modifications.

Suites (KILLED = at least one failure):
  dev    developer suites, including scripts/winprep_r2/test_r2.py
  r1iqa  imported R1 independent suite (scripts/winprep_r1_iqa/test_independent_r1.py)
  mt5    this QA's MT5 suite;  jf  this QA's JForex suite (real exporter, mocked history)
  named  the two tests the developer handoff names for the M12/M14 paired checks
"""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(sys.argv[1]).resolve()
PY = sys.argv[2]
ONLY = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
MT = "scripts/mt5_history_export.py"
INV = "scripts/windows/inventory.py"
JF = "scripts/JForexHistoryExport.java"
SUITES = {
    "dev": ["scripts/winprep_iqa/test_adversarial.py", "scripts/windows/test_winprep.py",
            "scripts/test_phase_02b_hdr2.py", "scripts/test_phase_02b_hdr2_r1.py", "scripts/winprep_r2/test_r2.py"],
    "r1iqa": ["scripts/winprep_r1_iqa/test_independent_r1.py"],
    "mt5": ["scripts/winprep_r2_iqa2/test_iqa2_mt5.py"],
    "jf": ["scripts/winprep_r2_iqa2/test_iqa2_jforex.py"],
    "named": ["scripts/winprep_r1_iqa/test_independent_r1.py::test_middle_receipt_removed_is_refused_everywhere",
              "scripts/winprep_r1_iqa/test_independent_r1.py::test_chain_anchor_removed_or_extra_receipt_is_refused"],
}

# (id, protection removed, [(file, old, new), ...], suites)
GAP = (MT, "            if gap:\n                raise ValueError(\"Snapshot chain is missing an earlier checkpoint\")\n",
       "            pass\n")
ANCHOR = (MT, "    if set((root / \"checkpoints\").glob(\"*.chain\")) != anchors or any(", "    if False and any(")
RETAINED_CALL = (MT, "    verify_retained(root, plan)\n    return sorted(chain)", "    return sorted(chain)")
RETAINED_SET = (MT, "    if committed.keys() - markers.keys() or markers.keys() - (committed.keys() | ({intent[0]} if intent else set())):",
                "    if False:")
RETAINED_ANCHOR = (MT, "        if anchor.is_symlink() or not anchor.is_file() or read_json(anchor) not in permitted:",
                   "        if False:")
PY_SUITES = ["dev", "r1iqa", "mt5", "named"]
JAVA_SUITES = ["dev", "jf"]
MUTANTS = [
    ("M12", "local earlier-gap check (verify_chain)", [GAP], PY_SUITES),
    ("M14", "local anchor set and value check (verify_chain)", [ANCHOR], PY_SUITES),
    ("R", "verify_retained call inside verify_chain", [RETAINED_CALL], PY_SUITES),
    ("M12+R", "M12 and the verify_retained call (handoff pair)", [GAP, RETAINED_CALL], PY_SUITES),
    ("M14+R", "M14 and the verify_retained call (handoff pair)", [ANCHOR, RETAINED_CALL], PY_SUITES),
    ("M12+S", "M12 and only the retained committed/present set comparison", [GAP, RETAINED_SET], PY_SUITES),
    ("M14+A", "M14 and only the retained anchor comparison", [ANCHOR, RETAINED_ANCHOR], PY_SUITES),
    ("S", "retained committed/present set comparison", [RETAINED_SET], PY_SUITES),
    ("A", "retained anchor comparison", [RETAINED_ANCHOR], PY_SUITES),
    ("P-create", "ledger opened create-on-missing", [(MT, 'mode = "rwc" if initialize else "rw"', 'mode = "rwc"')], PY_SUITES),
    ("P-init", "initialization refuses a ledger with history or intent",
     [(MT, '            if db.execute("SELECT 1 FROM history UNION ALL SELECT 1 FROM pending").fetchone():', "            if False:")], PY_SUITES),
    ("P-scope", "ledger scope binding",
     [(MT, '            if db.execute("SELECT scope FROM operation").fetchall() != [(plan_digest([str(root.absolute()), plan]),)]:', "            if False:")], PY_SUITES),
    ("P-heads", "ledger generation and head chain",
     [(MT, "        if generation != expected or head != plan_digest([generation, key, payload, previous]):", "        if False:")], PY_SUITES),
    ("P-receipt", "receipt equals latest committed generation",
     [(MT, "        if actual != expected and (not updating or actual != intent[1]):", "        if False:")], PY_SUITES),
    ("P-recovery", "recovery re-verifies committed evidence before completing an intent",
     [(MT, '        if recovery:\n            verify_checkpoint(root, key, entry, *known[key], plan.get("evidence", {}), plan_digest(plan))\n', "")], PY_SUITES),
    ("P-intent", "commit_attempt intent conflict",
     [(MT, "        if intent and intent != (key, digest):", "        if False:")], PY_SUITES),
    ("P-intent+V", "commit_attempt intent conflict and the recovery pending-digest check (verify_retained)",
     [(MT, "        if intent and intent != (key, digest):", "        if False:"),
      (MT, "        if pending.is_symlink() or not pending.is_file() or plan_digest(read_json(pending)) != digest:", "        if False:")],
     PY_SUITES),
    ("I-journal", "JForex reader treats a request stage as requiring the store",
     [(INV, '    journaled = "stage" in request or store.exists() or store.is_symlink()', "    journaled = store.exists()")], ["dev", "r1iqa", "jf"]),
    ("I-record", "JForex reader committed record equality",
     [(INV, "                        or committed.read_bytes() != record", "                        or False")], ["dev", "r1iqa", "jf"]),
    ("I-extra", "JForex reader unexpected retained records",
     [(INV, '    if journaled and set(store.iterdir()) - {store / "scope", store / "interrupted"} != retained:', "    if False:")], ["dev", "r1iqa", "jf"]),
    ("J-store", "Java: store required once request.txt exists",
     [(JF, "        checkDirectory(store, Files.exists(plan));", "        checkDirectory(store, false);"),
      (JF, '            if (Files.exists(plan)) throw new IOException("RECEIPT_MISMATCH");\n', "")], JAVA_SUITES),
    ("J-extra", "Java: unexpected retained records",
     [(JF, '                if (!name.equals("scope") && !name.equals("interrupted") && !records.contains(name))\n                    throw new IOException("RECEIPT_MISMATCH");\n', "")], JAVA_SUITES),
    ("J-present", "Java: committed hour must keep receipt, seal and CSV",
     [(JF, "                if (unfinished || !regular(marker) || !regular(seal) || !regular(csv)\n                        || ", "                if (")], JAVA_SUITES),
    ("J-precheck", "Java: up-front plain 'interrupted' check (NEW-03)",
     [(JF, '            checkDirectory(directory.resolve("interrupted"), false);\n', "")], JAVA_SUITES),
    ("J-archive-all", "Java: every archive containment layer (NEW-03 fully reverted)",
     [(JF, '            checkDirectory(directory.resolve("interrupted"), false);\n', ""),
      (JF, '        checkDirectory(archive, false);\n        if (!Files.exists(archive, LinkOption.NOFOLLOW_LINKS)) Files.createDirectory(archive);\n        checkDirectory(archive, true);\n',
       "        if (!Files.exists(archive)) Files.createDirectory(archive);\n"),
      (JF, "                checkDirectory(archive, true);\n                Files.move(source, archive.resolve(name));", "                Files.move(source, archive.resolve(name));"),
      (JF, "        try (DirectoryStream<Path> parent = openDirectory(directory)) {\n            if (parent instanceof SecureDirectoryStream) {",
       "        try (DirectoryStream<Path> parent = openDirectory(directory)) {\n            if (false) {")], JAVA_SUITES),
]


def pytest(targets):
    result = subprocess.run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *targets],
                            cwd=ROOT, capture_output=True, text=True, timeout=1800)
    if result.returncode == 0:
        return "survived", ""
    failed = [line.split(" ")[1] for line in result.stdout.splitlines() if line.startswith(("FAILED", "ERROR"))]
    return "KILLED", (failed[0] if failed else result.stdout.strip().splitlines()[-1])[:160]


def main():
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                           capture_output=True, text=True, check=True).stdout
    if dirty:
        raise SystemExit("worktree has tracked modifications; use a fresh disposable worktree")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    print("worktree HEAD", head)
    baseline = {suite: pytest(SUITES[suite])[0] for suite in SUITES}
    print("baseline (must be all survived)", json.dumps(baseline))
    if any(value != "survived" for value in baseline.values()):
        raise SystemExit("baseline suites must pass before mutation")
    results = []
    for mid, label, edits, suites in MUTANTS:
        if ONLY and mid not in ONLY:
            continue
        originals = {}
        try:
            for rel, old, new in edits:
                path = ROOT / rel
                source = originals.setdefault(rel, path.read_text(encoding="utf-8"))
                current = path.read_text(encoding="utf-8")
                if current.count(old) != 1:
                    raise SystemExit(f"{mid}: pattern count {current.count(old)} in {rel}")
                path.write_text(current.replace(old, new), encoding="utf-8")
            row = {"id": mid, "protection": label}
            for suite in suites:
                row[suite], row[suite + "_first_failure"] = pytest(SUITES[suite])
            results.append(row)
            print(json.dumps(row), flush=True)
        finally:
            for rel, source in originals.items():
                (ROOT / rel).write_text(source, encoding="utf-8")
    clean = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT,
                           capture_output=True, text=True).stdout
    print("restored clean:", not clean)


if __name__ == "__main__":
    main()
