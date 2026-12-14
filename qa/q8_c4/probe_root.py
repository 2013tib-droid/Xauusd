"""Q8 probe yang butuh root (Linux): izin berkas dan disk penuh sungguhan.

Tidak dipanggil pytest. Jalankan dari root repo:

    sudo python3 qa/q8_c4/probe_root.py <folder-kerja-di-luar-repo>

``<folder-kerja>`` harus bisa ditelusuri user lain (mis. /home/<user>/q8probe), karena
bagian izin menjalankan rebuild sebagai uid/gid 65534 lewat ``setpriv``. Bagian disk penuh
me-mount tmpfs kecil di ``<folder-kerja>/tmpfs`` lalu meng-unmount-nya lagi. Probe ini hanya
membuat berkas di ``<folder-kerja>``; tidak ada data pasar, tidak ada penghapusan di repo.
"""

from contextlib import closing
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests" / "realtime"), str(ROOT)]

import pytest  # noqa: E402
from test_q8_c4_independent import SECONDS, backup, build, quarantine  # noqa: E402

MODULE = "xauusd.realtime.market_data.journal_rebuild"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def listing(folder):
    return sorted((p.name, p.stat().st_size) for p in Path(folder).iterdir())


def main(work):
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    os.chmod(work, 0o755)
    source = work / "karantina.db"
    if not source.exists():
        journal = build(source)
        backup(journal, work / "live-before.db")
        quarantine(journal, source, "ack")
        journal.close()
    pkg = work / "pkg"
    shutil.copytree(ROOT / "xauusd", pkg / "xauusd", dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__"))
    subprocess.run(["chmod", "-R", "a+rX", str(work)], check=True)
    nobody = ["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", sys.executable, "-m", MODULE]

    # 1. Sumber 0444 di folder 0555, output di folder yang boleh ditulis.
    ro_src, out = work / "ro_src", work / "ro_out"
    for folder in (ro_src, out):
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
    shutil.copy(source, ro_src / "q.db")
    os.chmod(ro_src / "q.db", 0o444)
    os.chmod(ro_src, 0o555)
    os.chmod(out, 0o777)
    before = sha(ro_src / "q.db")
    run = subprocess.run(nobody + ["rebuild", "--source", str(ro_src / "q.db"), "--output", str(out / "r.db")],
                         cwd=pkg, capture_output=True, text=True)
    print("[izin] sumber read-only: exit", run.returncode, "| folder sumber", listing(ro_src),
          "| sha sama", sha(ro_src / "q.db") == before, "| output", listing(out))

    # 2. Folder output tidak bisa ditulis.
    ro_out = work / "ro_out2"
    shutil.rmtree(ro_out, ignore_errors=True)
    ro_out.mkdir()
    os.chmod(ro_out, 0o555)
    run = subprocess.run(nobody + ["rebuild", "--source", str(ro_src / "q.db"), "--output", str(ro_out / "r.db")],
                         cwd=pkg, capture_output=True, text=True)
    print("[izin] output read-only: exit", run.returncode, "| stdout", repr(run.stdout[:80]),
          "| stderr terakhir", (run.stderr.strip().splitlines() or [""])[-1])

    # 3. Disk penuh sungguhan: tmpfs kecil sebagai folder output.
    mount = work / "tmpfs"
    mount.mkdir(exist_ok=True)
    for kib in (128, 1024, 4096, 6144, 7168, 8192, 12288):
        subprocess.run(["mount", "-t", "tmpfs", "-o", f"size={kib}k", "tmpfs", str(mount)], check=True)
        try:
            run = subprocess.run([sys.executable, "-m", MODULE, "rebuild", "--source", str(source),
                                  "--output", str(mount / "r.db")], cwd=ROOT, capture_output=True, text=True)
            left = [(p.name, "dir" if p.is_dir() else p.stat().st_size) for p in mount.iterdir()]
            valid = None
            if (mount / "r.db").exists():
                with closing(sqlite3.connect((mount / "r.db").as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
                    valid = (db.execute("PRAGMA integrity_check").fetchone()[0],
                             db.execute("SELECT * FROM replay_complete").fetchone())
            reason = run.stdout.split('"detail": ')[-1].strip()[:40] if run.returncode else ""
            print(f"[ENOSPC] tmpfs {kib} KiB: exit {run.returncode} {reason} | sisa {left} | artefak {valid}")
        finally:
            subprocess.run(["umount", str(mount)], check=True)
    print("input sumber:", SECONDS + 2, "| ukuran sumber:", source.stat().st_size)


if __name__ == "__main__":
    pytest.MonkeyPatch  # pastikan pytest terpasang (dipakai fixture build/quarantine)
    main(sys.argv[1])
