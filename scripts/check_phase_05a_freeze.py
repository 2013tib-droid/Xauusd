"""Allow only named Phase 05A additions relative to the approved research baseline."""

from subprocess import check_output, run

BASELINE = "4d0b52b1ef15fcc23638f6d2339f77d75a3d2120"
ALLOWED = {
    ".github/workflows/phase-05a.yml",
    "configs/phase_05a.v1.json",
    "docs/PHASE_03C_ENGINEERING_FREEZE.md",
    "docs/PHASE_05A_ARCHITECTURE.md",
    "docs/PHASE_05A_MARKET_DATA_SPEC.md",
    "docs/PHASE_05A_SIGNAL_SERVICE_SPEC.md",
    "docs/PHASE_05A_API_SPEC.md",
    "reports/PHASE_05A_TEST_REPORT.md",
    "reports/PHASE_05A_QA_HANDOFF.md",
    "reports/PHASE_05A_IQA_REPORT.md",
    "reports/PHASE_05A_IQA_TEST_REPORT.md",
    "reports/PHASE_05A_IQA_RESOLUTION_REPORT.md",
    "reports/PHASE_05A_IQA_LIMITATIONS.md",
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


def main():
    run(["git", "merge-base", "--is-ancestor", BASELINE, "HEAD"], check=True)
    fields = check_output([
        "git", "diff", "--no-renames", "--name-status", "-z", BASELINE, "--",
    ]).decode().split("\x00")
    changes = list(zip(fields[0::2], fields[1::2]))
    violations = [f"{status} {path}" for status, path in changes if not allowed(status, path)]
    if violations:
        raise SystemExit("Protected baseline or unapproved path changed:\n" + "\n".join(violations))
    print(f"Approved baseline protected · {len(changes)} scoped additions")


if __name__ == "__main__":
    main()
