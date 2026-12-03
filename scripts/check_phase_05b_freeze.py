"""Protect both approved commits and restrict Phase 05B to additive dashboard work."""

import re
from subprocess import check_output, run

RESEARCH = "4d0b52b1ef15fcc23638f6d2339f77d75a3d2120"
REALTIME = "16fe479b3c2d280f906d64a4cee2e32996ab92f6"
DELIVERABLES = {
    ".github/workflows/phase-05b.yml",
    "scripts/check_phase_05b_freeze.py",
    "docs/PHASE_05B_UI_UX_SPEC.md",
    "docs/PHASE_05B_ARCHITECTURE.md",
    "reports/PHASE_05B_TEST_REPORT.md",
    "reports/PHASE_05B_QA_HANDOFF.md",
}
WEB_SOURCE = re.compile(
    r"web/quantlab/(?:\.gitignore|[^/]+\.(?:css|html|json|mjs|py)|"
    r"src/[^/]+\.ts|tests/[^/]+\.(?:mjs|py))\Z"
)
SCREENSHOT = re.compile(r"reports/phase_05b/screenshots/[a-z-]+\.png\Z")


def main():
    for ancestor, descendant in [(RESEARCH, REALTIME), (REALTIME, "HEAD")]:
        run(["git", "merge-base", "--is-ancestor", ancestor, descendant], check=True)
    fields = check_output(["git", "diff", "--no-renames", "--name-status", "-z", REALTIME, "--"]).decode().split("\0")
    changes = list(zip(fields[::2], fields[1::2]))
    violations = [f"{state} {path}" for state, path in changes
                  if state != "A" or not (path in DELIVERABLES or WEB_SOURCE.fullmatch(path) or SCREENSHOT.fullmatch(path))]
    if violations:
        raise SystemExit("Protected Phase 05B paths changed:\n" + "\n".join(violations))
    print(f"Both approved baselines verified · {len(changes)} scoped additions")


if __name__ == "__main__":
    main()
