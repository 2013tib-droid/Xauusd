"""Konfigurasi koleksi tingkat tests/.

1. Isolasi eksplisit modul tes POSIX-only di Windows (W-NAT-07/B21). Daftar dan
   alasannya ada di `_posix_only.py`; ketepatannya dikunci
   `test_posix_only_isolation.py`. Pengecualian ini dilaporkan di ringkasan pytest,
   tidak diam-diam, dan `XAUUSD_POSIX_ONLY_STRICT=1` mematikannya sehingga error
   koleksi aslinya terlihat lagi.
2. Bila `web/quantlab/dist` belum dibangun, ringkasan menyebutnya. Tes API dashboard
   tetap gagal (bukan skip); pesan ini hanya mencegah kegagalan itu dibaca sebagai
   regresi kode (regresi laptop 17 Des: 4 dari 5 FAIL).
"""
import os
from pathlib import Path

from _posix_only import POSIX_ONLY

STRICT = os.environ.get("XAUUSD_POSIX_ONLY_STRICT") == "1"
collect_ignore = list(POSIX_ONLY) if os.name == "nt" and not STRICT else []
DIST = Path(__file__).resolve().parents[1] / "web" / "quantlab" / "dist" / "index.html"


def pytest_terminal_summary(terminalreporter):
    if collect_ignore:
        terminalreporter.write_sep("-", f"W-NAT-07: {len(collect_ignore)} modul POSIX-only tidak dikoleksi di Windows")
        for path in collect_ignore:
            terminalreporter.write_line(f"tests/{path} (fcntl; keputusan owner W-NAT-07 OPEN)")
        terminalreporter.write_line("Bukan PASS. XAUUSD_POSIX_ONLY_STRICT=1 memperlihatkan error koleksi aslinya.")
    if not DIST.is_file():
        terminalreporter.write_sep("-", "web/quantlab/dist belum dibangun")
        terminalreporter.write_line("Tes API dashboard akan gagal. Bangun seperti CI: "
                                    "npm ci --prefix web/quantlab && npm run build --prefix web/quantlab")
