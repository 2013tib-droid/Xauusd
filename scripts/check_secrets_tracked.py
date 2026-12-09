"""Tolak kredensial yang ikut dilacak Git — seluruh pohon, bukan hanya diff.

Dijalankan check wajib `uji`. Pola token Google diambil dari
scripts/low_storage/scan_drive_secrets.py (satu sumber), ditambah kunci privat PEM dan
nama berkas kredensial umum. Isi yang cocok tidak pernah dicetak; yang dicetak hanya jumlah,
dan path berkas bila --show-paths diberikan (jalankan lokal untuk memperbaikinya).
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.low_storage.scan_drive_secrets import PATTERNS, SECRET_NAME  # noqa: E402

EXTRA_PATTERNS = (rb"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----",)
EXTRA_NAMES = re.compile(r"(?i)(^|/)(?:credentials?[^/]*\.json|service[_-]?account[^/]*\.json|[^/]*\.(?:pem|p12|pfx))$")
# Berkas yang memang memuat pola sebagai definisi pemindai/uji, bukan rahasia.
ALLOWED = {"scripts/low_storage/scan_drive_secrets.py", "scripts/check_secrets_tracked.py",
           "scripts/low_storage/test_drive_diagnostic.py", "tests/test_secret_guard.py"}
COMPILED = [re.compile(p) for p in (*PATTERNS, *EXTRA_PATTERNS)]


def scan(root="."):
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).split(b"\0")
    hits = []
    for raw in filter(None, files):
        name = raw.decode("utf-8", "surrogateescape")
        if name in ALLOWED:
            continue
        if SECRET_NAME.search(raw) or EXTRA_NAMES.search(name):
            hits.append(name)
            continue
        path = Path(root) / name
        if not path.is_file():
            continue
        data = path.read_bytes()
        if any(p.search(data) for p in COMPILED):
            hits.append(name)
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--show-paths", action="store_true")
    a = ap.parse_args(argv)
    hits = scan()
    if hits:
        print(f"SECRET_TRACKED_REFUSED: {len(hits)} berkas")
        if a.show_paths:
            print("\n".join(hits))
        return 1
    print("SECRET_TRACKED_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
