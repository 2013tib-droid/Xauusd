"""Reproduce the public ALT2 pilot, with a byte cap across all attempts."""
import argparse
import hashlib
import http.client
import json
import os
import tempfile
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
    if (target.is_file() and target.stat().st_size == entry["bytes"]
            and checksum(target) == entry["sha256"]):
        return remaining
    if entry["bytes"] > remaining:
        raise ValueError("Download budget exhausted")

    size = entry["bytes"]
    etag = entry.get("strong_etag")
    with tempfile.NamedTemporaryFile(dir=root, prefix=f".{target.name}.",
                                     suffix=".part", delete=False) as temporary:
        partial = Path(temporary.name)
    resumable = False
    try:
        for attempt in range(3):
            offset = partial.stat().st_size if resumable else 0
            if offset == size:
                offset = 0
            if size - offset > remaining:
                raise ValueError("Download budget exhausted after interruption")
            request = entry["url"]
            if offset:
                request = urllib.request.Request(request, headers={
                    "Range": f"bytes={offset}-", "If-Range": etag,
                })
            try:
                with opener(request, timeout=30) as response:
                    headers = getattr(response, "headers", {})
                    content_range = headers.get("Content-Range")
                    if response.status == 206 and offset:
                        expected_range = f"bytes {offset}-{size - 1}/{size}"
                        if content_range != expected_range or headers.get("ETag") != etag:
                            raise ValueError("Resume response identity mismatch")
                    elif response.status == 200 and content_range is None:
                        offset = 0
                        if size > remaining:
                            raise ValueError("Download budget exhausted after server restarted response")
                    else:
                        raise ValueError(f"Unexpected HTTP status {response.status} or Content-Range")
                    length = headers.get("Content-Length")
                    if length is not None and int(length) > size - offset:
                        raise ValueError("Archive exceeds declared size or budget")
                    resumable = bool(etag and headers.get("ETag") == etag)
                    with partial.open("ab" if offset else "wb") as stream:
                        while remaining:
                            try:
                                block = response.read(min(65536, remaining))
                            except http.client.IncompleteRead as error:
                                remaining -= len(error.partial)
                                if stream.tell() + len(error.partial) > size:
                                    raise ValueError("Archive exceeds declared size or budget") from error
                                stream.write(error.partial)
                                raise
                            if not block:
                                break
                            remaining -= len(block)
                            if stream.tell() + len(block) > size:
                                raise ValueError("Archive exceeds declared size or budget")
                            stream.write(block)
                if partial.stat().st_size < size:
                    raise http.client.IncompleteRead(b"", size - partial.stat().st_size)
                if checksum(partial) != entry["sha256"]:
                    raise ValueError("Archive checksum mismatch")
                partial.replace(target)
                return remaining
            except urllib.error.HTTPError as error:
                if error.code not in (500, 502, 503, 504) or error.headers.get("Retry-After") or attempt == 2:
                    raise
            except (TimeoutError, ConnectionError, urllib.error.URLError, http.client.IncompleteRead):
                if attempt == 2:
                    raise
            if size - (partial.stat().st_size if resumable else 0) > remaining:
                raise ValueError("Download budget exhausted after interruption")
            sleep(2 ** attempt)
    finally:
        partial.unlink(missing_ok=True)
    raise RuntimeError("Unreachable retry state")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("private_root", type=Path)
    parser.add_argument("--budget-mib", type=int, default=500, choices=range(1, 501),
                        metavar="1..500")
    parser.add_argument("--only", choices=("C.zip",), help="Replay only the Sepaul snapshot")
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
        if args.only and entry["file"] != args.only:
            continue
        remaining = acquire(entry, root, remaining)
        time.sleep(.5)


if __name__ == "__main__":
    main()
