"""Verifikasi lintas-agen (Claude, bukan penulis kandidat) untuk CR-IQA-01.

    cd <checkout kandidat> && IQA_CANDIDATE_ROOT=$PWD python -m pytest -q -p no:cacheprovider \
        <repo ini>/scripts/takeover_qa/test_cr_iqa_01_fuzz.py

Tanpa checkout kandidat (modul xauusd.research belum ada di main), probe ini tidak dikoleksi.
"""
import os
from pathlib import Path
import sys

CANDIDATE = Path(os.environ.get("IQA_CANDIDATE_ROOT", "")).resolve() if os.environ.get("IQA_CANDIDATE_ROOT") else None
if CANDIDATE is None or not (CANDIDATE / "xauusd").is_dir():
    # Tanpa checkout kandidat yang dipin, probe ini tidak relevan: jangan dikoleksi.
    collect_ignore_glob = ["test_*.py"]
else:
    sys.path.insert(0, str(CANDIDATE))
