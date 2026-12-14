"""Scan changed Git content without echoing matches or filenames."""
import argparse
import re
import subprocess

PATTERNS = (
    rb"GOCSPX-[\w-]{12,}",
    rb"ya29\.[\w.-]{12,}",
    rb"1//[\w-]{16,}",
    rb"(?i)bearer\s+[a-z0-9_.~+/-]{24,}",
    rb"""(?i)["'](?:refresh_token|client_secret|access_token|code_verifier)["']\s*:\s*["'][a-z0-9_./~-]{24,}""",
    rb"(?i)https://(?:www\.googleapis\.com|content\.googleapis\.com)/[^\s\"']*upload_id=[^\s\"']{12,}",
)
SECRET_NAME = re.compile(rb"(?i)(^|/)(?:\.secrets/|\.env$|client\.oauth\.json$|client_secret[^/]*\.json$|token\.json$)|\.(?:dpapi|journal\.json)$")


def findings(diff, paths):
    return (any(re.search(pattern, diff) for pattern in PATTERNS)
            or any(SECRET_NAME.search(path) for path in paths.split(b"\0")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    args = parser.parse_args()
    revision = [args.base, "HEAD"] if args.base else ["--cached"]
    diff = subprocess.check_output(["git", "diff", "--no-ext-diff", "--no-textconv", "--unified=0", *revision, "--"])
    additions = b"\n".join(line[1:] for line in diff.splitlines()
                           if line.startswith(b"+") and not line.startswith(b"+++ "))
    paths = subprocess.check_output(["git", "diff", "--name-only", "--diff-filter=ACMRT", "-z", *revision, "--"])
    if findings(additions, paths):
        print("SECRET_SCAN_REFUSED")
        return 1
    print("SECRET_SCAN_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
