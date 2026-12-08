"""Verify protected source and preserve the independent assertion bodies."""

import ast
from pathlib import Path
from subprocess import check_output


R3 = "0bcc8e0b2422cce642563644fcc24df8ac2c3e3c"
QA = "99f2b6b86503b030a245a0f89fafa3db34a33ce2"
IQA = "tests/realtime/test_phase_05c_r3_iqa_delta.py"
ALLOWED = {
    ".github/workflows/phase-05c-r4.yml",
    "docs/PHASE_05C_WINDOWS_DEPLOYMENT.md",
    "scripts/check_phase_05c_r4_freeze.py",
    "scripts/qualify_phase_05c_r4.py",
    IQA,
    *("tests/realtime/test_phase_05c_" + name + ".py" for name in (
        "r2_delta_iqa", "r2_integrity", "r3_reliability", "r4_hardening", "r_tick_capture",
    )),
    *("reports/PHASE_05C_R4_" + name for name in (
        "REMEDIATION_REPORT.md", "TEST_REPORT.md", "FINDING_RESOLUTION.json",
        "WORKLOAD_QUALIFICATION.md", "PILOT_SAFETY.md",
    )),
    *("xauusd/realtime/market_data/" + name + ".py" for name in (
        "batch", "sdk_worker", "storage_limits", "tick_capture", "tick_journal", "utc_reference",
    )),
}


def git(*args):
    return check_output(["git", *args], text=True).strip()


def assertions(source):
    tree = ast.parse(source)
    return {node.name: [ast.dump(statement) for statement in node.body]
            for node in tree.body if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")}


def main():
    if git("rev-list", "--parents", "-n", "1", QA).split() != [QA, R3]:
        raise SystemExit("Unexpected R3 QA ancestry")
    if git("merge-base", QA, "HEAD") != QA or git("rev-list", "--merges", f"{QA}..HEAD"):
        raise SystemExit("R4 branch has unexpected history")
    paths = set(git("diff", "--no-renames", "--name-only", QA).splitlines())
    if paths - ALLOWED:
        raise SystemExit(f"Protected paths changed: {sorted(paths - ALLOWED)}")
    if assertions(git("show", f"{QA}:{IQA}")) != assertions(Path(IQA).read_text()):
        raise SystemExit("Independent test bodies changed")
    print("Phase 05C-R4 protected paths and independent test bodies verified")


if __name__ == "__main__":
    main()
