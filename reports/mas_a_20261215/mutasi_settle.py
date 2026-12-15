"""Mutasi terarah untuk perbaikan OA-NAT-03 settle-before-pin dan penanda restore C1-11 (MAS-A 20261215).

Jalankan dari root repo: python reports/mas_a_20261215/mutasi_settle.py [ID ...]
Setiap mutan diterapkan ke salinan repo sementara; mutan harus membuat suite gagal ("terbunuh").
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITE = ["scripts/low_storage/test_oa_nat_03_settle.py", "scripts/low_storage/test_oa_nat_03_transfer_recovery.py",
         "scripts/low_storage/test_drive_diagnostic_restore.py"]
MUTANTS = {
    "S1 langkah +1 berulang diterima": ("scripts/low_storage/drive.py",
        "elif version == base + 1:", "elif version == int(current[\"version\"]) + 1:"),
    "S2 kenaikan berapa pun diterima": ("scripts/low_storage/drive.py",
        "elif version == base + 1:", "elif version > int(current[\"version\"]):"),
    "S3 penurunan versi diterima": ("scripts/low_storage/drive.py",
        "elif version == base + 1:", "elif abs(version - base) == 1:"),
    "S4 metadata tetap tidak diperiksa": ("scripts/low_storage/drive.py",
        "any(info.get(name) != current.get(name) for name in SETTLE_FIXED)", "False"),
    "S5 field baru tidak diperiksa": ("scripts/low_storage/drive.py",
        "or set(info) - {\"sha256Checksum\"} != set(current) - {\"sha256Checksum\"}", "or False"),
    "S6 checksum boleh hilang/berubah": ("scripts/low_storage/drive.py",
        "and info.get(\"sha256Checksum\") != current[\"sha256Checksum\"])", "and False)"),
    "S7 masa tenang tidak diulang sesudah langkah": ("scripts/low_storage/drive.py",
        "                quiet = 0\n", "                pass\n"),
    "S8 masa tenang satu baca": ("scripts/low_storage/drive.py",
        "SETTLE_QUIET = 10", "SETTLE_QUIET = 1"),
    "S9 record berpin ikut di-settle": ("scripts/low_storage/drive.py",
        "if record.get(\"version\") is not None:", "if False:"),
    "S10 objek hilang diterima": ("scripts/low_storage/drive.py",
        "if info is None or self.conflicts(record, info):", "if info is not None and self.conflicts(record, info):"),
    "S11 identitas tidak diperiksa saat settle": ("scripts/low_storage/drive.py",
        "if info is None or self.conflicts(record, info):", "if info is None:"),
    "S12 batas baca diabaikan": ("scripts/low_storage/drive.py",
        "if reads >= SETTLE_MAX_READS:", "if False:"),
    "S13 archive men-settle record berpin": ("scripts/low_storage/archive.py",
        "        if record.get(\"version\"):\n            return self.retry(lambda: self.drive.match(record))[\"version\"]\n", ""),
    "S14 archive kembali ke pin langsung (perilaku lama)": ("scripts/low_storage/archive.py",
        "return self.retry(lambda: self.drive.settle(record, self.settle_wait, anchor))[\"version\"]",
        "return self.retry(lambda: self.drive.match(record))[\"version\"]"),
    "S15 reservasi tertunda tanpa settle": ("scripts/low_storage/drive_diagnostic.py",
        "drive.settle(pending, archive.settle_wait, anchor)[\"version\"]", "drive.match(pending)[\"version\"]"),
    "S16 jeda settle tidak dipakai": ("scripts/low_storage/drive.py",
        "            wait(SETTLE_INTERVAL)\n", ""),
    "S17 jeda settle dicampur backoff retry": ("scripts/low_storage/archive.py",
        "self.settle_wait = settle_wait if settle_wait is not None else wait", "self.settle_wait = wait"),
    "S18 ACL tidak diperiksa ulang sesudah settle": ("scripts/low_storage/drive.py",
        "        self.owner_only(record[\"id\"])\n        return current\n", "        return current\n"),
    "R1 restore langsung ke target (C1-11)": ("scripts/low_storage/drive_diagnostic.py",
        "    staging = target.with_name(f\"{target.name}.{RESTORE_INCOMPLETE}\")\n", "    staging = target\n"),
    "R2 sisa restore tak lengkap dipakai ulang (C1-11)": ("scripts/low_storage/drive_diagnostic.py",
        "    if os.path.lexists(staging):\n        raise RemoteError(\"An earlier incomplete restore exists; choose a new target\")\n"
        "    staging.mkdir()\n", "    staging.mkdir(exist_ok=True)\n"),
    "R3 target yang muncul belakangan ditimpa (C1-11)": ("scripts/low_storage/drive_diagnostic.py",
        "    if os.path.lexists(target):\n        raise RemoteError(\"Restore target must be a new absolute directory\")\n"
        "    os.rename(staging, target)\n",
        "    os.rename(staging, target)\n"),
}


def main():
    killed = 0
    only = sys.argv[1:]
    for name, (path, old, new) in MUTANTS.items():
        if only and name.split()[0] not in only:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp) / "repo"
            shutil.copytree(ROOT, tmp, ignore=shutil.ignore_patterns(".git", "__pycache__", "data", "web"))
            target = tmp / path
            text = target.read_text()
            assert text.count(old) == 1, (name, "anchor")
            target.write_text(text.replace(old, new))
            result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *SUITE],
                                    cwd=tmp, capture_output=True, text=True)
            dead = result.returncode != 0
            killed += dead
            print(f"{'TERBUNUH' if dead else 'BERTAHAN'}  {name}  ({result.stdout.strip().splitlines()[-1]})")
    total = len([n for n in MUTANTS if not only or n.split()[0] in only])
    print(f"{killed}/{total} mutan terbunuh")
    return 0 if killed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
