"""Konfigurasi koleksi tingkat tests/.

Satu-satunya isi: isolasi eksplisit modul tes POSIX-only di Windows (W-NAT-07).
Daftar dan alasannya ada di `_posix_only.py`; ketepatannya dikunci
`test_posix_only_isolation.py`. Pengecualian ini dilaporkan di ringkasan pytest,
tidak diam-diam.
"""
import os

from _posix_only import POSIX_ONLY

collect_ignore = list(POSIX_ONLY) if os.name == "nt" else []


def pytest_terminal_summary(terminalreporter):
    if collect_ignore:
        terminalreporter.write_sep("-", f"W-NAT-07: {len(collect_ignore)} modul POSIX-only tidak dikoleksi di Windows")
        for path in collect_ignore:
            terminalreporter.write_line(f"tests/{path} (fcntl; keputusan owner W-NAT-07 OPEN)")
