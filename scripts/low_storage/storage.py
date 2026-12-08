"""Admission and private artifact primitives for bounded HDR2 jobs."""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
from uuid import uuid4

GB = 10**9
WINDOWS_RESERVE = 20 * GB
CLOUD_RESERVE = 50 * GB
BLOCK = 1024 * 1024


class StorageError(OSError):
    pass


def integer(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected nonnegative bytes")
    return value


def volume(path):
    path = Path(path).resolve(strict=True)
    if os.name != "nt":
        return path.stat().st_dev, shutil.disk_usage(path).free
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.windll.kernel32
    mount = ctypes.create_unicode_buffer(32768)
    identity = ctypes.create_unicode_buffer(32768)
    if not kernel.GetVolumePathNameW(wintypes.LPCWSTR(str(path)), mount, len(mount)):
        raise StorageError("Volume mount could not be resolved")
    if not kernel.GetVolumeNameForVolumeMountPointW(wintypes.LPCWSTR(mount.value), identity, len(identity)):
        raise StorageError("Volume identity could not be verified")
    available = ctypes.c_ulonglong()
    if not kernel.GetDiskFreeSpaceExW(wintypes.LPCWSTR(str(path)), ctypes.byref(available), None, None):
        raise StorageError("Volume free bytes could not be verified")
    return identity.value.casefold(), available.value


@dataclass(frozen=True)
class Admission:
    system: Path
    staging: Path
    cache: Path
    staging_budget: int
    cache_budget: int
    probe: object = volume

    def check(self, stage_growth, cache_growth=0, *, stage_used=0, cache_used=0):
        stage_growth, stage_used = integer(stage_growth), integer(stage_used)
        cache_growth, cache_used = integer(cache_growth), integer(cache_used)
        if (stage_growth + stage_used > integer(self.staging_budget)
                or cache_growth + cache_used > integer(self.cache_budget)):
            raise StorageError("Configured staging or cache budget exceeded")
        free, required = {}, {}
        for path, claim in ((self.system, WINDOWS_RESERVE), (self.staging, stage_growth),
                            (self.cache, cache_growth)):
            device, available = self.probe(path)
            if device is None or device == "":
                raise StorageError("Volume identity unavailable")
            available = integer(available)
            free[device] = min(free.get(device, available), available)
            required[device] = required.get(device, 0) + claim
        if any(free[key] < need for key, need in required.items()):
            raise StorageError("Per-volume capacity reserve would be breached")
        return {key: free[key] - need for key, need in required.items()}


def cloud_admit(available, pending):
    if integer(available) - integer(pending) < CLOUD_RESERVE:
        raise StorageError("Cloud capacity reserve would be breached")


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def durable(path, data):
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.part")
    try:
        with temporary.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        sync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


def sync_directory(path):
    if os.name != "nt":
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def private_file(root, relative):
    root = Path(root).resolve(strict=True)
    candidate = root / relative
    if (candidate != candidate.resolve(strict=True) or not candidate.is_relative_to(root)
            or not candidate.is_file()):
        raise ValueError("Unsafe or missing artifact path")
    return candidate


def drive_sha(data):
    return hashlib.sha256(data).hexdigest()
