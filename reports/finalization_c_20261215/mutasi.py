"""Mutasi terarah Finalization Sprint C (15 Des 2026): jangkar settle OA-NAT-03 dan fsync direktori.

Jalankan dari root repo: python reports/finalization_c_20261215/mutasi.py [ID ...]
Setiap mutan diterapkan ke salinan repo sementara; mutan harus membuat suite gagal ("terbunuh").
Hanya server tiruan dan fixture sintetis; bukan bukti native.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITE = ["scripts/low_storage/test_finalization_c_storage.py", "scripts/low_storage/test_oa_nat_03_settle.py",
         "scripts/low_storage/test_oa_nat_03_transfer_recovery.py", "scripts/low_storage/test_drive_diagnostic_restore.py",
         "scripts/low_storage/test_owner_backup.py"]
D, A, G, R, B = ("scripts/low_storage/" + n for n in
                 ("drive.py", "archive.py", "drive_diagnostic.py", "drive_reliability.py", "owner_backup.py"))
MUTANTS = {
    "J1 jangkar tidak dipersist": (D, "                anchor(str(base))\n", "                pass\n"),
    "J2 jangkar tersimpan diabaikan": (D, "            base = int(anchored)\n", "            base = observed\n"),
    "J3 versi awal resume tidak dicek terhadap jangkar": (D,
        "            if observed not in (base, base + 1):", "            if False:"),
    "J4 jangkar rusak diterima": (D, "        if anchored is not None and not _decimal(anchored):", "        if False:"),
    "J5 validasi jurnal abaikan jangkar": (D,
        "and (\"settle_base\" not in record or _decimal(record[\"settle_base\"])))", "and True)"),
    "J6 archive tidak menyimpan jurnal saat jangkar": (A,
        "            if save is not None:\n                save()\n", ""),
    "J7 objek berjangkar yang hilang diunggah ulang": (A,
        "            if record.get(\"settle_base\") is not None:\n", "            if False:\n"),
    "J8 reservasi diagnostik tidak menyimpan jangkar": (G,
        "        update(self.store, self.pins, pending_reservation=dict(record))\n", "        pass\n"),
    "J9 reservasi tertunda: jangkar tidak disimpan saat resume": (G,
        "                update(store, state, pending_reservation=dict(pending))\n", "                pass\n"),
    "J10 reservasi berjangkar yang hilang dibuat ulang": (G,
        "                if pending.get(\"settle_base\") is not None:\n", "                if False:\n"),
    "J11 klasifikasi lane mengabaikan objek berjangkar yang hilang": (R,
        "        elif info is None and record.get(\"settle_base\") is not None:\n", "        elif False:\n"),
    "F1 staging restore tidak di-flush sebelum rename": (G, "    sync_directory(staging)\n", ""),
    "F2 cache unduhan tidak di-flush": (D, "        sync_directory(target.parent)\n        return target\n",
                                        "        return target\n"),
    "F3 pin S3 tidak di-flush": (B, "        sync_directory(state)  # the pin's directory entry; a failed flush raises\n", ""),
    "F4 link restore S3 tidak di-flush sebelum staging dilepas": (B,
        "    sync_directory(target)  # the verified name is durable before staging goes away\n", ""),
    "F5 error flush restore S3 ditelan": (B,
        "    sync_directory(target)  # the verified name is durable before staging goes away\n",
        "    try:\n        sync_directory(target)\n    except OSError:\n        pass\n"),
    "F6 error flush staging restore ditelan": (G, "    sync_directory(staging)\n",
        "    try:\n        sync_directory(staging)\n    except OSError:\n        pass\n"),
    "F7 direktori target S3 tidak di-flush sesudah mkdir": (B, "    sync_directory(parent)\n", ""),
}


def main():
    killed = 0
    only = sys.argv[1:]
    for name, (path, old, new) in MUTANTS.items():
        if only and name.split()[0] not in only:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp) / "repo"
            shutil.copytree(ROOT, tmp, ignore=shutil.ignore_patterns(".git", "__pycache__", "data", "web", "node_modules"))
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
