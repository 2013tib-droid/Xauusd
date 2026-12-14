"""Verify the pinned QA lineage, protected tree and original test assertions."""

from subprocess import check_output, run
from pathlib import Path

CANDIDATE = "74648128f17e15bd7afa704b7f4a94dda088f5ed"
QA = "fbe4252777305d3a1022fd9d36fb57ead9a6a0b6"
TEST = "tests/realtime/test_phase_05c_r_independent_qa.py"
MODIFY = {
    TEST,
    "docs/PHASE_05C_ARCHITECTURE.md",
    "docs/PHASE_05C_WINDOWS_DEPLOYMENT.md",
    "xauusd/realtime/market_data/batch.py",
    "xauusd/realtime/market_data/tick_capture.py",
    "xauusd/realtime/market_data/tick_journal.py",
}
ADD = {
    ".github/workflows/phase-05c-r2.yml",
    "scripts/check_phase_05c_r2_freeze.py",
    "tests/realtime/test_phase_05c_r2_integrity.py",
    "reports/PHASE_05C_R2_REMEDIATION_REPORT.md",
    "reports/PHASE_05C_R2_TEST_REPORT.md",
    "reports/PHASE_05C_R2_FINDING_RESOLUTION.json",
    "reports/PHASE_05C_R2_COVERAGE_MODEL.md",
    "reports/PHASE_05C_R2_REPLAY_DURABILITY_REPORT.md",
}


def main():
    if check_output(["git", "rev-list", "--parents", "-n", "1", QA]).decode().split() != [QA, CANDIDATE]:
        raise SystemExit("Independent QA parent differs from pinned candidate")
    run(["git", "merge-base", "--is-ancestor", QA, "HEAD"], check=True)
    if check_output(["git", "rev-list", "--merges", f"{QA}..HEAD"]).strip():
        raise SystemExit("Remediation history contains a merge")
    diff = check_output(["git", "diff", "--no-renames", "--name-status", "-z", QA, "--"]).decode().split("\0")
    violations = [(status, path) for status, path in zip(diff[::2], diff[1::2])
                  if not (status == "M" and path in MODIFY or status == "A" and path in ADD)]
    if violations:
        raise SystemExit(f"Protected baseline or QA evidence changed: {violations}")
    independent = check_output(["git", "show", f"{QA}:{TEST}"]).splitlines(keepends=True)
    promoted = b"".join(line for line in independent
                        if not line.startswith(b'@pytest.mark.xfail(strict=True, reason="IQA-0'))
    if Path(TEST).read_bytes() != promoted:
        raise SystemExit("Independent assertions changed beyond removing the three strict xfails")
    print("Phase 05C-R2 protected tree, QA provenance and original assertions verified")


if __name__ == "__main__":
    main()
