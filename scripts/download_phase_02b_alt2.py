"""Reproduce the public ALT2 pilot, with a byte cap across all attempts."""
import argparse
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def acquire(entry, root, remaining, *, opener=urllib.request.urlopen, sleep=time.sleep):
    target = root / entry["file"]
    if target.parent != root or target.name in ("", ".", ".."):
        raise ValueError("Expected a private-root filename")
    if target.is_file() and checksum(target) == entry["sha256"]:
        return remaining
    if entry["bytes"] > remaining:
        raise ValueError("Download budget exhausted")
    partial = target.with_suffix(target.suffix + ".part")
    for attempt in range(3):
        try:
            with opener(entry["url"], timeout=30) as response:
                if response.status != 200:
                    raise ValueError(f"Unexpected HTTP status {response.status}")
                with partial.open("xb") as stream:
                    while remaining and (block := response.read(min(65536, remaining))):
                        remaining -= len(block)
                        if stream.tell() + len(block) > entry["bytes"]:
                            raise ValueError("Archive exceeds declared size or budget")
                        stream.write(block)
            if partial.stat().st_size != entry["bytes"] or checksum(partial) != entry["sha256"]:
                raise ValueError("Archive checksum or size mismatch")
            partial.replace(target)
            return remaining
        except urllib.error.HTTPError as error:
            if error.code not in (500, 502, 503, 504) or error.headers.get("Retry-After") or attempt == 2:
                raise
        except (TimeoutError, ConnectionError, urllib.error.URLError):
            if attempt == 2:
                raise
        finally:
            partial.unlink(missing_ok=True)
        if entry["bytes"] > remaining:
            raise ValueError("Download budget exhausted after interruption")
        sleep(2 ** attempt)
    raise RuntimeError("Unreachable retry state")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_root", type=Path)
    parser.add_argument("--budget-mib", type=int, default=500, choices=range(1, 501),
                        metavar="1..500")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    root = args.private_root.resolve()
    if root.is_relative_to(repo) or repo.is_relative_to(root):
        parser.error("Private data must reside outside the repository")
    os.umask(0o077)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if root.stat().st_mode & 0o077:
        parser.error("Private root must have mode 0700")
    manifest = repo / "reports/phase_02b_alt2/raw_checksums.json"
    remaining = args.budget_mib * 1024 * 1024
    for entry in json.loads(manifest.read_text()):
        remaining = acquire(entry, root, remaining)
        time.sleep(.5)


if __name__ == "__main__":
    main()
