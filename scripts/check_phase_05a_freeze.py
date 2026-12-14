"""Allow only named Phase 05A additions relative to the approved research baseline."""

from subprocess import check_output, run

BASELINE = "4d0b52b1ef15fcc23638f6d2339f77d75a3d2120"
IQA_BASELINE = "ab2088d19e04b28b1681a8c781c6e58a0d9636ba"
V2_INTEGRATION = {
    ".github/workflows/phase-05a.yml",
    "docs/PHASE_05A_API_SPEC.md",
    "scripts/check_phase_05a_freeze.py",
    "xauusd/realtime/__main__.py",
}
ALLOWED = {
    ".github/workflows/phase-05a.yml",
    "configs/phase_05a.v1.json",
    "configs/phase_05a.v2.json",
    "docs/PHASE_03C_ENGINEERING_FREEZE.md",
    "docs/PHASE_05A_ARCHITECTURE.md",
    "docs/PHASE_05A_MARKET_DATA_SPEC.md",
    "docs/PHASE_05A_SIGNAL_SERVICE_SPEC.md",
    "docs/PHASE_05A_API_SPEC.md",
    "docs/PHASE_05A_LATENCY_V2_SPEC.md",
    "reports/PHASE_05A_TEST_REPORT.md",
    "reports/PHASE_05A_QA_HANDOFF.md",
    "reports/PHASE_05A_IQA_REPORT.md",
    "reports/PHASE_05A_IQA_TEST_REPORT.md",
    "reports/PHASE_05A_IQA_RESOLUTION_REPORT.md",
    "reports/PHASE_05A_IQA_LIMITATIONS.md",
    "reports/PHASE_05A_IQA_R1_REPORT.md",
    "reports/PHASE_05A_IQA_R1_TEST_REPORT.md",
    "reports/PHASE_05A_IQA_R1_RESOLUTION_REPORT.md",
    "reports/phase_05a_iqa/reproduction-original.log",
    "reports/phase_05a_iqa/recovery-metrics.json",
    "requirements-realtime.txt",
    "scripts/check_phase_05a_freeze.py",
}
PYTHON_PREFIXES = ("xauusd/realtime/", "tests/realtime/")
EXAMPLES = {"examples/phase_05a/synthetic-events.v1.json", "examples/phase_05a/api-responses.v1.json"}


def allowed(status, path):
    return status == "A" and (
        path in ALLOWED or path in EXAMPLES or (path.endswith(".py") and path.startswith(PYTHON_PREFIXES))
    )


def changes_since(commit):
    fields = check_output([
        "git", "diff", "--no-renames", "--name-status", "-z", commit, "--",
    ]).decode().split("\x00")
    return list(zip(fields[0::2], fields[1::2]))


def main():
    run(["git", "merge-base", "--is-ancestor", BASELINE, "HEAD"], check=True)
    changes = changes_since(BASELINE)
    violations = [f"{status} {path}" for status, path in changes if not allowed(status, path)]
    if violations:
        raise SystemExit("Protected baseline or unapproved path changed:\n" + "\n".join(violations))
    print(f"Approved baseline protected · {len(changes)} scoped additions")
    if any(path == "configs/phase_05a.v2.json" for _, path in changes):
        run(["git", "merge-base", "--is-ancestor", IQA_BASELINE, "HEAD"], check=True)
        violations = [f"{status} {path}" for status, path in changes_since(IQA_BASELINE)
                      if status != "A" and (status != "M" or path not in V2_INTEGRATION)]
        if violations:
            raise SystemExit("Strict execution v1 baseline changed:\n" + "\n".join(violations))
        print(f"Strict execution v1 protected · baseline {IQA_BASELINE}")


if __name__ == "__main__":
    main()
