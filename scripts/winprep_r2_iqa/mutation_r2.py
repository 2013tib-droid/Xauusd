"""Independent R2 targeted mutation runner (individual and paired mutants).

Usage: python mutation_r2.py DISPOSABLE_CANDIDATE_WORKTREE PYTHON API_JAR_OR_STUB [ONLY_IDS]

Run only in a disposable worktree of the candidate that contains scripts/winprep_r2_iqa/: every
mutant is written there, tested and reverted. The implementation in the audited checkout is never
touched. Synthetic fixtures and mocked providers only.

Columns: dev = developer Python suites incl. scripts/winprep_r2/test_r2.py, iqa1 = imported R1
independent suite, iqa2 = this audit's Python suite, iqa2-jf = this audit's Java exporter probe plus
Python inventory cross-check, dev-jf = developer/R1 Java probes, ArchivePathProbe, legacy refusal and
the developer cut sweep. KILLED means at least one test or expectation failed.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT, PY, JAR = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
ONLY = set(sys.argv[4].split(",")) if len(sys.argv) > 4 else None
DEV = ["scripts/winprep_iqa/test_adversarial.py", "scripts/windows/test_winprep.py",
       "scripts/test_phase_02b_hdr2.py", "scripts/test_phase_02b_hdr2_r1.py", "scripts/winprep_r2/test_r2.py"]
IQA1 = ["scripts/winprep_r1_iqa/test_independent_r1.py"]
IQA2 = ["scripts/winprep_r2_iqa/test_independent_r2.py"]
MT, INV, WP, VAL = ("scripts/mt5_history_export.py", "scripts/windows/inventory.py",
                    "scripts/windows/winprep.py", "scripts/validate_broker_history.py")
JF = "scripts/JForexHistoryExport.java"

# R1 mutants whose protection is now duplicated by the retained commitment.
M12 = (MT, "            if gap:\n                raise ValueError(\"Snapshot chain is missing an earlier checkpoint\")\n",
       "            pass\n")
M14 = (MT, "    if set((root / \"checkpoints\").glob(\"*.chain\")) != anchors or any(", "    if False and any(")
RETAINED_CALL = (MT, "        raise ValueError(\"Interrupted snapshot publication requires resume\")\n    verify_retained(root, plan)\n",
                 "        raise ValueError(\"Interrupted snapshot publication requires resume\")\n")
MARKER_SET = (MT, "    if committed.keys() - markers.keys() or markers.keys() - (committed.keys() | ({intent[0]} if intent else set())):",
              "    if False:")
ANCHOR_RETAINED = (MT, "        if anchor.is_symlink() or not anchor.is_file() or read_json(anchor) not in permitted:",
                   "        if False:")
INTENT_CONFLICT = (MT, "        if intent and intent != (key, digest):", "        if False:")
RECEIPT_RETAINED = (MT, "        if actual != expected and (not updating or actual != intent[1]):", "        if False:")

MUTANTS = [
    # id, finding, edits[(file, old, new)], python suites, run java suites
    ("M12", "IQA-04 local earlier-gap check (R1)", [M12], True, False),
    ("M14", "IQA-04 local chain-anchor check (R1)", [M14], True, False),
    ("M12+R", "M12 + verify_chain no longer calls verify_retained", [M12, RETAINED_CALL], True, False),
    ("M14+R", "M14 + verify_chain no longer calls verify_retained", [M14, RETAINED_CALL], True, False),
    ("M12+S", "M12 + retained marker-set comparison removed", [M12, MARKER_SET], True, False),
    ("M14+A", "M14 + retained anchor comparison removed", [M14, ANCHOR_RETAINED], True, False),
    ("P04+P05", "both retained receipt and anchor comparisons removed", [RECEIPT_RETAINED, ANCHOR_RETAINED], True, False),
    ("P04+M14", "retained receipt comparison + local anchor check removed", [RECEIPT_RETAINED, M14], True, False),
    ("P01", "NEW-01 verify_chain -> verify_retained call", [RETAINED_CALL], True, False),
    ("P02", "NEW-01 committed vs present receipt set", [MARKER_SET], True, False),
    ("P03", "NEW-02 retained generation/head chain", [(MT, "        if generation != expected or head != plan_digest([generation, key, payload, previous]):", "        if False:")], True, False),
    ("P04", "NEW-02 receipt equals latest committed generation", [RECEIPT_RETAINED], True, False),
    ("P05", "NEW-02 local anchor equals retained digest", [ANCHOR_RETAINED], True, False),
    ("P06", "NEW-01 init refuses retained history without plan", [(MT, "            if db.execute(\"SELECT 1 FROM history UNION ALL SELECT 1 FROM pending\").fetchone():", "            if False:")], True, False),
    ("P07", "NEW-01 commitment scope (root, plan) binding", [(MT, "            if db.execute(\"SELECT scope FROM operation\").fetchall() != [(plan_digest([str(root.absolute()), plan]),)]:", "            if False:")], True, False),
    ("P08", "NEW-01 commitment opened create-on-missing", [(MT, "        mode = \"rwc\" if initialize else \"rw\"", "        mode = \"rwc\"")], True, False),
    ("P09", "NEW-01 recovery validates committed evidence first", [(MT, "    verify_retained(root, plan, recovery=True)\n", "")], True, False),
    ("P10", "Crash recovery: single registered intent", [INTENT_CONFLICT], True, False),
    ("P10+I", "P10 + retained intent digest vs local pending removed", [INTENT_CONFLICT, (MT, "        if pending.is_symlink() or not pending.is_file() or plan_digest(read_json(pending)) != digest:", "        if pending.is_symlink() or not pending.is_file():")], True, False),
    ("P11", "NEW-01 JForex inventory committed record equality", [(INV, "                        or committed.read_bytes() != record\n", "")], False, True),
    ("P12", "NEW-01 JForex inventory committed artifacts present", [(INV, "                if (not all(path.is_file() for path in (marker, seal, file))\n                        or committed", "                if (False\n                        or committed")], False, True),
    ("P13", "NEW-01 JForex inventory scope binding", [(INV, "                or scope.read_bytes() != (str(root) + \"\\n\").encode() + (root / \"request.txt\").read_bytes()):", "                or False):")], False, True),
    ("P14", "NEW-01 JForex inventory unexpected retained records", [(INV, "    if journaled and set(store.iterdir()) - {store / \"scope\", store / \"interrupted\"} != retained:", "    if False:")], False, True),
    ("P15", "NEW-01 JForex inventory seal requires retained intent", [(INV, "            elif seal.exists():\n                raise ValueError(\"Missing retained JForex publication intent.\")", "            elif False:\n                raise ValueError(\"Missing retained JForex publication intent.\")")], False, True),
    ("P16", "NEW-01 launcher: store without export", [(WP, "            if (store.exists() or store.is_symlink()) and (not target.exists() or not args.resume):", "            if False:")], True, True),
    ("P17", "NEW-01 replay routes committed JForex exports to inventory", [(VAL, "    if \"stage\" in request or store.exists() or store.is_symlink():", "    if False:")], True, True),
    ("JR1", "NEW-01 Java committed hour needs its artifacts", [(JF, "                if (unfinished || !regular(marker) || !regular(seal) || !regular(csv)", "                if (false")], False, True),
    ("JR2", "NEW-01 Java unexpected retained records", [(JF, "                if (!name.equals(\"scope\") && !name.equals(\"interrupted\") && !records.contains(name))\n                    throw new IOException(\"RECEIPT_MISMATCH\");", "                if (false) throw new IOException(\"RECEIPT_MISMATCH\");")], False, True),
    ("JR3", "NEW-01 Java seal requires retained intent", [(JF, "                if (!regular(intent) || !checksum(intent).equals(checksum(seal)))\n                    throw new IOException(\"RECEIPT_MISMATCH\");", "")], False, True),
    ("JR4", "NEW-01 Java store required on resume", [(JF, "        checkDirectory(store, Files.exists(plan));", "        checkDirectory(store, false);")], False, True),
    ("JR5", "NEW-01 Java scope missing with existing request", [(JF, "            if (Files.exists(plan)) throw new IOException(\"RECEIPT_MISMATCH\");", "")], False, True),
    ("JR6", "NEW-01 Java fresh run with retained records", [(JF, "                    if (!name.equals(\"scope\") && !name.equals(\"interrupted\"))\n                        throw new IOException(\"RECEIPT_MISMATCH\");", "                    if (false) throw new IOException(\"RECEIPT_MISMATCH\");")], False, True),
    ("JR7", "NEW-01 Java intent published before seal", [(JF, "        publish(intent, row);\n", "")], False, True),
    ("JR8", "NEW-03 archive staging via checked descriptor move", [(JF, "            archiveStaging(temporary, key);", "            Files.move(temporary, directory.resolve(\"interrupted\").resolve(key + \".\" + UUID.randomUUID() + \".incomplete\"));")], False, True),
    ("JR8+O", "JR8 + up-front interrupted/ plain-directory check removed", [(JF, "            archiveStaging(temporary, key);", "            Files.move(temporary, directory.resolve(\"interrupted\").resolve(key + \".\" + UUID.randomUUID() + \".incomplete\"));"), (JF, "            checkDirectory(directory.resolve(\"interrupted\"), false);\n", "")], False, True),
    ("JR9+A", "JR9 + approval bound to the selected (unresolved) root", [(JF, "            if (!root.equals(selectedRoot)) throw new IOException(\"OUTPUT_COLLISION\");", ""), (JF, "            String approvalDigest = verifyApproval(root, start, end);", "            String approvalDigest = verifyApproval(selectedRoot, start, end);")], False, True),
    ("JR9", "NEW-03 selected root must equal its real path", [(JF, "            if (!root.equals(selectedRoot)) throw new IOException(\"OUTPUT_COLLISION\");", "")], False, True),
]


def run(command, cwd=ROOT, timeout=900):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return result.returncode, result.stdout + result.stderr


def pytest(files):
    code, _ = run([PY, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-W", "ignore", *files])
    return "KILLED" if code else "survived"


def java_suites():
    with tempfile.TemporaryDirectory() as scratch:
        scratch = Path(scratch)
        classes = scratch / "c"
        classes.mkdir()
        sources = [ROOT / JF, ROOT / "scripts/winprep_iqa/DesktopProbe.java",
                   ROOT / "scripts/hdr2_r1_qa/JForexHistoryProbe.java",
                   ROOT / "scripts/winprep_r1_iqa/IndependentDesktopProbe.java",
                   ROOT / "scripts/winprep_r2/ArchivePathProbe.java"]
        code, output = run(["javac", "--release", "11", "-cp", JAR, "-d", str(classes), *map(str, sources)])
        if code:
            return "COMPILE-ERR", "COMPILE-ERR"
        cp = JAR + os.pathsep + str(classes)
        dev = 0
        for main in ("DesktopProbe", "JForexHistoryProbe", "IndependentDesktopProbe", "ArchivePathProbe"):
            output = scratch / ("o-" + main)
            output.mkdir()
            code, _ = run(["java", "-cp", cp, main, str(output)])
            dev |= code != 0
        code, _ = run([PY, "scripts/winprep_r2/java_faults.py", JAR, str(ROOT)])
        dev |= code != 0
        code, _ = run([PY, "-m", "scripts.winprep_r2_iqa.run_r2_probes", JAR, str(ROOT)])
        return ("KILLED" if dev else "survived"), ("KILLED" if code else "survived")


def main():
    baseline = [pytest(DEV), pytest(IQA1), pytest(IQA2), *java_suites()]
    print("baseline (unmutated, must all survive):", " ".join(baseline))
    if any(result != "survived" for result in baseline):
        raise SystemExit("Unmutated candidate does not pass every suite; mutation results would be meaningless")
    for mid, finding, edits, python, java in MUTANTS:
        if ONLY and mid not in ONLY:
            continue
        originals = {}
        try:
            for rel, old, new in edits:
                path = ROOT / rel
                originals.setdefault(path, path.read_text(encoding="utf-8"))
                source = path.read_text(encoding="utf-8")
                count = source.count(old)
                if count != 1:
                    raise SystemExit(f"{mid}: pattern occurs {count} times in {rel}")
                path.write_text(source.replace(old, new), encoding="utf-8")
            columns = []
            if python:
                columns += [f"dev={pytest(DEV)}", f"iqa1={pytest(IQA1)}", f"iqa2={pytest(IQA2)}"]
            if java:
                dev, mine = java_suites()
                columns += [f"dev-jf={dev}", f"iqa2-jf={mine}"]
            print(f"{mid:6s} {finding:58s} " + " ".join(columns), flush=True)
        finally:
            for path, source in originals.items():
                path.write_text(source, encoding="utf-8")


if __name__ == "__main__":
    main()
