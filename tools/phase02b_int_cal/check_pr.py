"""Run the pinned standalone verifier against the head of a PR merge."""
import re
import subprocess
import sys

REVIEWED = "e601b10d99e463a6db4b1bab211d193d9c86b60a"
WORKFLOW = b".github/workflows/phase02b-int-cal.yml"
CALENDAR = (b"tools/phase02b_int_cal/", b"tests/phase02b_int_cal/",
            b"schemas/phase02b_int_cal/", b"reports/PHASE_02B_INT_CAL_")


def git(*args):
    return subprocess.check_output(["git", *args])


def verify(base, head, merge):
    for sha in (base, head, merge):
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Expected a full event commit SHA")
    if git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("INT-CAL provenance requires a full-history checkout")
    if git("rev-parse", "HEAD").decode().strip() != merge:
        raise ValueError("Checkout differs from the event merge SHA")
    parents = git("show", "-s", "--format=%P", merge).decode().split()
    if len(parents) != 2 or parents[1] != head:
        raise ValueError("Checkout lacks the exact event merge parents")
    # GitHub may report an older base SHA in the event payload even though it
    # generated the event merge commit against a later tip of the same base.
    # Reject unrelated or rewound bases and diff against the actual merge base.
    subprocess.run(["git", "merge-base", "--is-ancestor", base, parents[0]], check=True)
    ancestor = git("merge-base", parents[0], head).decode().strip()
    paths = git("diff", "--no-renames", "--name-only", "-z", ancestor, head).split(b"\0")
    if not any(path == WORKFLOW or path.startswith(CALENDAR) for path in paths):
        print("INT-CAL provenance is inapplicable to the PR delta")
        return
    pinned = f"{REVIEWED}:tools/phase02b_int_cal/check_candidate.py"
    subprocess.run(["git", "merge-base", "--is-ancestor", REVIEWED, head], check=True)
    subprocess.run([sys.executable, "-c", git("show", pinned).decode(), head], check=True)


if __name__ == "__main__":
    verify(*sys.argv[1:])
