"""Protect the exact Phase 05B UAT candidate and its frozen ancestors."""

from subprocess import check_output, run

BASE = "fc9645aec861b0593cba9b635df312f817e4d5a9"
RESEARCH = "4d0b52b1ef15fcc23638f6d2339f77d75a3d2120"
EXECUTION = "16fe479b3c2d280f906d64a4cee2e32996ab92f6"
DASHBOARD_CHANGES = {
    "web/quantlab/build.mjs", "web/quantlab/dashboard.css", "web/quantlab/index.html",
    "web/quantlab/serve.py", "web/quantlab/src/api.ts", "web/quantlab/src/dashboard.ts",
}
ADDITIONS = {
    ".github/workflows/phase-05c.yml", "scripts/check_phase_05c_freeze.py",
    "docs/PHASE_05C_ARCHITECTURE.md", "docs/PHASE_05C_WINDOWS_DEPLOYMENT.md",
    "reports/PHASE_05C_REPORT.md", "reports/PHASE_05C_TEST_REPORT.md",
    "reports/PHASE_05C_PROVIDER_EVALUATION.md", "tests/realtime/test_phase_05c_market_data.py",
    "web/quantlab/market-data.html", "web/quantlab/src/market-data.ts",
    "web/quantlab/tests/market_data_browser.py",
}
PACKAGE = "xauusd/realtime/market_data/"


def main():
    for older, newer in ((RESEARCH, EXECUTION), (EXECUTION, BASE), (BASE, "HEAD")):
        run(["git", "merge-base", "--is-ancestor", older, newer], check=True)
    if check_output(["git", "rev-list", "--merges", f"{BASE}..HEAD"]).strip():
        raise SystemExit("Phase 05C must branch directly from the UAT candidate without merges")
    fields = check_output(["git", "diff", "--no-renames", "--name-status", "-z", BASE, "--"]).decode().split("\0")
    violations = []
    for status, path in zip(fields[::2], fields[1::2]):
        if status == "M" and path in DASHBOARD_CHANGES:
            continue
        if status == "A" and (path in ADDITIONS or path.startswith(PACKAGE) and path.endswith(".py")):
            continue
        violations.append(f"{status} {path}")
    if violations:
        raise SystemExit("Protected baseline or unapproved path changed:\n" + "\n".join(violations))
    print(f"Protected baseline verified · {BASE}")


if __name__ == "__main__":
    main()
