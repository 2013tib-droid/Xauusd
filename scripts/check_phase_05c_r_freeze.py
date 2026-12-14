"""Protect the exact Phase 05C candidate and all inherited research and execution code."""

from subprocess import check_output, run

BASE = "d6931bd0c1e76dccd4144f8946eb75631354a684"
ADDITIONS = {
    ".github/workflows/phase-05c-r.yml",
    "scripts/check_phase_05c_r_freeze.py",
    "reports/PHASE_05C_R_REPORT.md",
    "reports/PHASE_05C_R_TEST_REPORT.md",
    "reports/PHASE_05C_R_TICK_COMPLETENESS_REPORT.md",
    "tests/realtime/test_phase_05c_r_tick_capture.py",
    "xauusd/realtime/market_data/batch.py",
    "xauusd/realtime/market_data/tick_capture.py",
    "xauusd/realtime/market_data/tick_journal.py",
}
DOCS = {
    "docs/PHASE_05C_ARCHITECTURE.md",
    "docs/PHASE_05C_WINDOWS_DEPLOYMENT.md",
}


def main():
    run(["git", "merge-base", "--is-ancestor", BASE, "HEAD"], check=True)
    if check_output(["git", "rev-list", "--merges", f"{BASE}..HEAD"]).strip():
        raise SystemExit("Phase 05C-R must preserve linear history from the supplied candidate")
    fields = check_output(["git", "diff", "--no-renames", "--name-status", "-z", BASE, "--"])
    fields = fields.decode().split("\0")
    violations = [f"{status} {path}" for status, path in zip(fields[::2], fields[1::2])
                  if not (status == "A" and path in ADDITIONS or status == "M" and path in DOCS)]
    if violations:
        raise SystemExit("Protected baseline or unapproved path changed\n" + "\n".join(violations))
    print(f"Protected Phase 05C baseline verified at {BASE}")


if __name__ == "__main__":
    main()
