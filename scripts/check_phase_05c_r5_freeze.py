"""Verify R5 ancestry, protected files, and baseline pytest identities."""

from pathlib import Path
from subprocess import check_output
import sys


BASE = "1e0516822102aa7d7aa4e8b513e2d4110bfe97be"
ALLOWED = {
    ".github/workflows/phase-05c-r5.yml",
    "scripts/check_phase_05c_r5_freeze.py",
    "scripts/qualify_phase_05c_r5.py",
    "tests/realtime/test_phase_05c_r5_isolation.py",
    *(f"xauusd/realtime/market_data/{name}.py" for name in ("batch", "sdk_worker", "tick_capture", "tick_journal")),
    *(f"reports/PHASE_05C_R5_{name}" for name in (
        "ARCHITECTURE_DECISION.md", "FINDING_RESOLUTION.json", "PILOT_SAFETY.md",
        "REMEDIATION_REPORT.md", "TEST_REPORT.md", "WORKLOAD_QUALIFICATION.md",
    )),
}


def git(*args):
    return check_output(["git", *args], text=True).strip()


def identities(path):
    ids = [line for line in Path(path).read_text().splitlines()
           if line.startswith(("tests/", "scripts/")) and "::" in line]
    if len(ids) != len(set(ids)):
        raise SystemExit(f"Duplicate test identities in {path}")
    return set(ids)


def main():
    if git("merge-base", BASE, "HEAD") != BASE or git("rev-list", "--merges", f"{BASE}..HEAD"):
        raise SystemExit("R5 must have linear ancestry from pinned R4")
    changed = set(git("diff", "--no-renames", "--name-only", BASE).splitlines())
    if changed - ALLOWED:
        raise SystemExit(f"Protected paths changed: {sorted(changed - ALLOWED)}")
    if len(sys.argv) == 3:
        baseline, candidate = map(identities, sys.argv[1:])
        if len(baseline) != 873 or (missing := baseline - candidate):
            raise SystemExit(f"Expected all 873 R4 test identities. Baseline={len(baseline)}, missing={sorted(baseline - candidate)}")
        print(f"Retained {len(baseline)} R4 test identities and added {len(candidate - baseline)}")
    print("Phase 05C-R5 ancestry and protected paths verified")


if __name__ == "__main__":
    main()
