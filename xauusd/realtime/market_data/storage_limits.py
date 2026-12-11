"""Conservative headroom checks for the single-writer diagnostic pilot."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
import math
from pathlib import Path
import sqlite3
from shutil import disk_usage

MIB = 1024 * 1024
# Reserve for a transaction, its WAL frames, SQLite sidecars and checkpoint
# growth. This is admission headroom, not a filesystem quota.
WRITE_RESERVE = 128 * MIB
# Ruang untuk WAL yang belum di-checkpoint; ikut dihitung dalam budget journal.
WAL_ALLOWANCE = 32 * MIB
MIN_SIZING_MARGIN = 1.5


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


def _mib(value):
    return math.ceil(value / MIB)


def recommend_limits(bytes_per_poll, *, poll_seconds, hours, margin=2.0):
    """Hitung --journal-budget-mib dan --min-free-mib untuk satu pilot berdurasi tetap.

    budget   = byte per poll x poll x margin + WAL_ALLOWANCE + WRITE_RESERVE
    min_free = 2 x budget, supaya replay pasca-pilot (check_replay_space) muat
               di volume yang sama bahkan bila journal tumbuh sampai batas budget
    awal     = min_free + WRITE_RESERVE + budget ruang kosong saat collector mulai
    """
    values = (bytes_per_poll, poll_seconds, hours, margin)
    if (not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values)
            or bytes_per_poll <= 0 or not 0.1 <= poll_seconds <= 10 or hours <= 0
            or margin < MIN_SIZING_MARGIN):
        raise ValueError("Invalid sizing input")
    polls = math.ceil(hours * 3600 / poll_seconds)
    projected = bytes_per_poll * polls
    budget = _mib(projected * margin + WAL_ALLOWANCE + WRITE_RESERVE)
    min_free = 2 * budget
    StorageLimits(min_free * MIB, budget * MIB)
    return {
        "bytes_per_poll": bytes_per_poll, "poll_seconds": poll_seconds, "hours": hours,
        "margin": margin, "polls": polls, "projected_journal_mib": round(projected / MIB, 1),
        "journal_budget_mib": budget, "min_free_mib": min_free,
        "required_free_at_start_mib": min_free + _mib(WRITE_RESERVE) + budget,
    }


def has_journal_sidecars(path):
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            Path(f"{path}{suffix}").lstat()
        except FileNotFoundError:
            continue
        return True
    return False


def journal_stayed_offline(path, before):
    """Periksa perubahan selama pembacaan immutable atas journal yang tertutup."""
    try:
        after = Path(path).stat()
    except FileNotFoundError:
        return False
    return ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            and not has_journal_sidecars(path))


def open_readonly(path, *, immutable=None):
    """Koneksi baca-saja ke journal, tanpa menulis apa pun ke folder pilot.

    ``mode=ro`` biasa pada journal WAL yang sudah berhenti bersih tetap membuat
    berkas ``-wal`` (0 B) dan ``-shm`` (32 KiB) baru yang tertinggal setelah
    koneksi ditutup, sehingga pengukuran berikutnya ikut menghitungnya. Bila
    belum ada berkas pendamping, journal dibuka ``immutable=1``: tidak ada
    berkas yang dibuat. Bila ada (collector masih jalan atau berhenti tidak
    bersih), dibuka ``mode=ro`` biasa supaya isi WAL ikut terbaca; journal
    rollback yang masih ``-journal`` panas gagal tertutup di SQLite.
    """
    path = Path(path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    if immutable is None:
        immutable = not has_journal_sidecars(path)
    return sqlite3.connect(path.as_uri() + ("?mode=ro&immutable=1" if immutable else "?mode=ro"), uri=True)


@contextmanager
def read_replay_snapshot(path):
    before = path.stat()
    offline = not has_journal_sidecars(path)
    with closing(open_readonly(path, immutable=offline)) as db:
        db.execute("BEGIN")
        yield db
    if offline and not journal_stayed_offline(path, before):
        raise sqlite3.OperationalError("Replay source changed during offline read")


def measured_bytes_per_poll(path):
    """Byte journal (db + wal + shm) per input BATCH dari journal yang sudah ada.

    Konservatif: overhead skema dan poll tanpa BATCH ikut dibebankan ke BATCH.
    """
    path = Path(path).expanduser().resolve()
    total = sum(journal_sizes(path))
    with closing(open_readonly(path)) as db:
        batches = db.execute("SELECT count(*) FROM inputs WHERE kind='BATCH'").fetchone()[0]
    if batches == 0:
        raise ValueError("Journal has no BATCH input to measure")
    return math.ceil(total / batches), batches
