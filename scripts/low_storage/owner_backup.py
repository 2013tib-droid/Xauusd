"""G1-DEV only. Offline inventory CLI, explicit library calls for approved S3 operations."""
import argparse
import base64
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import stat

from scripts.mt5_history_export import private_root
from .backup import PROVIDER, valid_destination
from .storage import canonical, digest, sync_directory

# Acquisition K2, XAUUSD_OWNER_EXECUTION_20261209. No manifest import.
PINS = {
    "XAUUSD_M15_2020_2022.csv": "335d2db9ca2f2c432e2843437f8b93192ebe9b887143ab823ecf611bbd481943",
    "XAUUSD_M1_2020_2022.csv": "a5d935ee118f752645eaba647e347f98c6a5a9c0514e59d23b6b8548eee625a2",
}
BLOCK = 1024 * 1024


def directory(path):
    path = Path(path).absolute()
    if path.resolve(strict=True) != path or not path.is_dir() or any(
            p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
        raise ValueError("Unsafe directory")
    return path


def regular(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("Unsafe file")
    return info


def inventory(root, bucket):
    """Never open contents. Suppress arbitrary filenames in evidence."""
    root = directory(root)
    eligible = {}
    excluded = unknown = 0
    with os.scandir(root) as entries:
        for entry in entries:
            if entry.name in PINS:
                try:
                    eligible[entry.name] = regular(root / entry.name).st_size
                except (ValueError, OSError):
                    excluded += 1
            elif any(word in entry.name.lower() for word in (
                    "xauusd_m15.csv", "holdout", "sealed", "mixed", "secret", "account",
                    "akun", "oauth", "token", "credential", "manifest", ".env", "password")):
                excluded += 1
            else:
                unknown += 1
    return dict(eligible_pending_sha256=eligible, estimated_bytes=sum(eligible.values()),
                missing_or_unsafe=sorted(PINS.keys() - eligible.keys()),
                excluded=excluded, unknown_denied=unknown, destination=f"s3://{bucket}/g1-dev/v1/")


def location(bucket, owner, name):
    if name not in PINS or not valid_destination(f"arn:aws:s3:::{bucket}", owner, PROVIDER):
        raise ValueError("Unapproved name or destination")
    return dict(Bucket=bucket, ExpectedBucketOwner=owner, Key="g1-dev/v1/" + PINS[name])


def valid_version(version):
    """Satu kontrak untuk pin lokal dan respons S3: ID opaque non-kosong, bukan sentinel "null".

    "null" adalah VersionId S3 untuk objek tanpa versioning, jadi tidak bisa menjadi pin.
    Isi lain tidak ditafsirkan agar ID versi sah tetap diterima apa adanya.
    """
    return isinstance(version, str) and bool(version.strip()) and version != "null"


def verify(s3, loc, sha, version=None, output=None):
    response = s3.get_object(**loc)
    with closing(response["Body"]) as stream:
        current = response.get("VersionId")
        if not valid_version(current) or (version is not None and current != version):
            raise ValueError("Missing or changed S3 version")
        check = hashlib.sha256()
        size = 0
        while block := stream.read(BLOCK):
            size += len(block)
            if size > 128 * BLOCK:
                raise ValueError("Outside G1-DEV size budget")
            check.update(block)
            if output is not None:
                output.write(block)
        if check.hexdigest() != sha or size != response["ContentLength"]:
            raise ValueError("Remote integrity failure")
    if s3.head_object(**loc).get("VersionId") != current:
        raise ValueError("Version changed during readback")
    return current


def checkpoint(path, loc):
    regular(path)
    with path.open("rb") as f:
        data = f.read(4097)
    # Validasi penuh sebelum GET, mkdir atau .partial: pin yang pasti ditolak verify()
    # tidak boleh meninggalkan target restore atau memicu I/O remote (P7-01).
    try:
        version = json.loads(data)["version"] if len(data) <= 4096 else None
    except (ValueError, TypeError, KeyError, IndexError, RecursionError):
        raise ValueError("Invalid checkpoint") from None
    if not valid_version(version) or data != canonical(dict(location=loc, version=version)):
        raise ValueError("Invalid checkpoint")
    return version


def backup(s3, bucket, owner, root, state, name, *, approval):
    loc = location(bucket, owner, name)
    if approval != "BACKUP_G1_DEV":
        raise ValueError("Explicit approval required")
    root, state = directory(root), private_root(directory(state))
    if root.is_relative_to(state) or state.is_relative_to(root):
        raise ValueError("Separate checkpoint directory required")
    src, pin = root / name, state / (name + ".pin")
    sha = PINS[name]
    before = regular(src)
    if before.st_size > 128 * BLOCK or digest(src) != sha:
        raise ValueError("Acquisition digest mismatch")
    saved = checkpoint(pin, loc) if os.path.lexists(pin) else None
    try:
        version = verify(s3, loc, sha, saved)
    except s3.exceptions.NoSuchKey:
        if saved is not None:
            raise ValueError("Pinned object disappeared") from None
        with src.open("rb") as body:
            result = s3.put_object(**loc, Body=body, IfNoneMatch="*", ContentLength=before.st_size,
                                   ChecksumSHA256=base64.b64encode(bytes.fromhex(sha)).decode())
        version = verify(s3, loc, sha, result["VersionId"])
        if version != result["VersionId"]:
            raise ValueError("Unversioned upload")
    after = regular(src)
    if (not os.path.samestat(before, after) or before.st_mtime_ns != after.st_mtime_ns
            or digest(src) != sha):
        raise ValueError("Local source changed")
    if saved is None:
        with pin.open("xb") as f:
            f.write(canonical(dict(location=loc, version=version)))
            f.flush()
            os.fsync(f.fileno())
        sync_directory(state)  # the pin's directory entry; a failed flush raises
    return "READBACK_VERIFIED" if saved is None else "ALREADY_VERIFIED"


def restore(s3, bucket, owner, state, name, target):
    loc = location(bucket, owner, name)
    state = private_root(directory(state))
    version = checkpoint(state / (name + ".pin"), loc)
    target = Path(target).absolute()
    parent = private_root(directory(target.parent))
    if parent.is_relative_to(state):
        raise ValueError("Separate restore location required")
    target.mkdir(mode=0o700)
    sync_directory(parent)
    path = target / (name + ".partial")
    with path.open("xb") as output:
        verify(s3, loc, PINS[name], version, output)
        output.flush()
        os.fsync(output.fileno())
    if digest(path) != PINS[name]:
        raise ValueError("Restore digest mismatch")
    # Atomic no-clobber publication. Failed restores stay explicitly partial.
    os.link(path, target / name)
    sync_directory(target)  # the verified name is durable before staging goes away
    path.unlink()  # only the verified restore staging link, never the source
    sync_directory(target)
    return "RESTORE_SHA256_VERIFIED"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", required=True)
    parser.add_argument("--root", required=True)
    parser.add_argument("--bucket", required=True)
    args = parser.parse_args()
    print(json.dumps(inventory(args.root, args.bucket), sort_keys=True))
