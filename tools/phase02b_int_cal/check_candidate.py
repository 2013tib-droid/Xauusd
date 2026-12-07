"""Check the standalone calendar candidate against explicit protected Git pins."""
import sys
from subprocess import check_output, run

BASE = "3cc61372ad2097982098efc49cc8e47183faa08c"
ENGINE = "355673b9dcbcc536d1f6853faa1a42bc56bd0f4b"
ALLOWED = ("tools/phase02b_int_cal/", "tests/phase02b_int_cal/", "schemas/phase02b_int_cal/")


def main(candidate):
    run(["git", "merge-base", "--is-ancestor", BASE, candidate], check=True)
    if check_output(["git", "rev-list", "--merges", f"{BASE}..{candidate}"]):
        raise SystemExit("Standalone INT-CAL candidate must have linear ancestry from INT")
    run(["git", "diff", "--exit-code", ENGINE, candidate, "--", "xauusd",
         ":!xauusd/data_pipeline", "web", "tests/test_engine.py"], check=True)
    fields = check_output(["git", "diff", "--no-renames", "--name-status", "-z",
                           BASE, candidate]).decode().split("\0")
    for status, path in zip(fields[::2], fields[1::2]):
        allowed = (path.startswith(ALLOWED) or path == ".github/workflows/phase02b-int-cal.yml"
                   or (path.startswith("reports/PHASE_02B_INT_CAL_") and path.endswith(".md")))
        if status != "A" or not allowed:
            raise SystemExit(f"Unexpected standalone change: {status} {path}")
    print(f"Standalone INT-CAL provenance verified at {candidate}")


if __name__ == "__main__":
    main(sys.argv[1])
