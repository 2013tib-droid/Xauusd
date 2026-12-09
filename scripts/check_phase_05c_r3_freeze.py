"""Verify that Phase 05C-R3 preserves the pinned QA tree outside its allowlist."""

from subprocess import check_output, run


QA = "08032f4661668533a8dcc00a877355e0a8dc6dee"
R2 = "657f78d873df91be4016ef9df338a4176475be8e"
ALLOWED = {
    ".github/workflows/phase-05c-r3.yml",
    "docs/PHASE_05C_ARCHITECTURE.md",
    "docs/PHASE_05C_WINDOWS_DEPLOYMENT.md",
    "scripts/check_phase_05c_r3_freeze.py",
    "scripts/qualify_phase_05c_r3.py",
    "tests/realtime/test_phase_05c_r3_reliability.py",
    "xauusd/realtime/market_data/sdk_worker.py",
    "xauusd/realtime/market_data/tick_capture.py",
    "xauusd/realtime/market_data/tick_journal.py",
} | {"reports/PHASE_05C_R3_" + name for name in (
    "REMEDIATION_REPORT.md", "TEST_REPORT.md", "FINDING_RESOLUTION.json",
    "WORKLOAD_QUALIFICATION.md", "CLOCK_TRUST_MODEL.md", "WORKER_CONTAINMENT.md",
    "WORKLOAD_EVIDENCE.json",
)}


def main():
    if check_output(["git", "rev-list", "--parents", "-n", "1", QA]).decode().split() != [QA, R2]:
        raise SystemExit("Unexpected independent QA ancestry")
    run(["git", "merge-base", "--is-ancestor", QA, "HEAD"], check=True)
    if check_output(["git", "rev-list", "--merges", f"{QA}..HEAD"]).strip():
        raise SystemExit("R3 remediation contains a merge")
    changed = set(check_output(["git", "diff", "--no-renames", "--name-only", "-z", QA])
                  .decode().rstrip("\0").split("\0"))
    if changed - ALLOWED:
        raise SystemExit(f"Protected paths changed: {sorted(changed - ALLOWED)}")
    print("Phase 05C-R3 protected paths and independent assertions verified")


if __name__ == "__main__":
    main()
