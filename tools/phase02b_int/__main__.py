"""Reproduce a publication from an explicit source receipt JSON."""
import argparse
import json
import subprocess
from pathlib import Path

from .adapters import Source
from .publication import publish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", required=True)
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--trusted-sha256")
    args = parser.parse_args()
    code_paths = ("tools/phase02b_int", "xauusd/data_pipeline")
    subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", *code_paths], check=True)
    untracked = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard", "--", *code_paths], text=True)
    if untracked:
        parser.error("untracked transformation code in checkout")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    receipts = json.loads(args.receipts.read_bytes())
    inputs = [(args.receipts.parent / item["path"], Source(**item["source"])) for item in receipts]
    evidence = json.loads(args.evidence.read_bytes()) if args.evidence else None
    print(publish(args.output, inputs, args.start, args.as_of, commit,
                  evidence=evidence, trusted_sha256=args.trusted_sha256))


if __name__ == "__main__":
    main()
