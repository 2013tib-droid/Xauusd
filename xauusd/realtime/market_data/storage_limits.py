"""Conservative headroom checks for the single-writer diagnostic pilot."""

from dataclasses import dataclass
from pathlib import Path
from shutil import disk_usage

MIB = 1024 * 1024
# Reserve for a transaction, its WAL frames, SQLite sidecars and checkpoint
# growth. This is admission headroom, not a filesystem quota.
WRITE_RESERVE = 128 * MIB


@dataclass(frozen=True)
class StorageLimits:
    min_free_bytes: int
    journal_budget_bytes: int

    def __post_init__(self):
        if self.min_free_bytes < 0 or self.journal_budget_bytes <= WRITE_RESERVE:
            raise ValueError("Invalid pilot storage limits")

    def inspect(self, path):
        path = Path(path)
        sizes = journal_sizes(path)
        free = disk_usage(path.parent).free
        reason = None
        if free < self.min_free_bytes + WRITE_RESERVE:
            reason = "STORAGE_FREE_SPACE"
        elif sum(sizes) + WRITE_RESERVE > self.journal_budget_bytes:
            reason = "STORAGE_JOURNAL_BUDGET"
        return reason, dict(db_bytes=sizes[0], wal_bytes=sizes[1], shm_bytes=sizes[2], free_bytes=free)

def journal_sizes(path):
    sizes = []
    for name in (str(path), f"{path}-wal", f"{path}-shm"):
        try:
            sizes.append(Path(name).stat().st_size)
        except FileNotFoundError:
            sizes.append(0)
    return sizes


def check_replay_space(source, destination):
    # Preserve space for the staged database, its WAL and working pages.
    # Use a stopped source on the pilot volume so its size is stable.
    free = disk_usage(Path(destination).parent).free
    if free < 2 * sum(journal_sizes(source)) + WRITE_RESERVE:
        raise OSError(f"STORAGE_REPLAY_HEADROOM free_bytes={free}")
