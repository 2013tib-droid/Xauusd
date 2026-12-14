"""Pengaman output konsol untuk Windows.

Laporan memakai simbol seperti →, — dan ⚠️. Di PowerShell tanpa
PYTHONUTF8=1, stdout memakai cp1252 dan print() langsung crash dengan
UnicodeEncodeError — backtest berhenti di tengah dan file Tee-Object terpotong.
Dengan errors="replace", simbol yang tak bisa ditampilkan jadi "?" saja.
"""

from __future__ import annotations

import sys


def amankan() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(errors="replace")
