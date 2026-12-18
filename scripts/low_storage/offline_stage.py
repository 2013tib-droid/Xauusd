"""Optional derived copy of a closed research file. No production archive wiring."""
import gzip
import hashlib
import shutil

from .storage import digest


def stage_gzip(source, target, expected_sha256):
    """Use a fresh private staging path. Only a successful return certifies the copy."""
    if source.is_symlink() or not source.is_file():
        raise ValueError("Expected regular source")
    with source.open("rb") as raw, target.open("xb") as output:
        with gzip.GzipFile(filename="", fileobj=output, mode="wb", compresslevel=1, mtime=0) as packed:
            shutil.copyfileobj(raw, packed, length=256 * 1024)
    if restored_digest(target) != expected_sha256 or digest(source) != expected_sha256:
        raise ValueError("Staging integrity mismatch")
    return digest(target)


def restored_digest(path):
    with gzip.open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
