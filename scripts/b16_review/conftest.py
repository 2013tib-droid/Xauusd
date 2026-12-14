"""Probe peninjau B16 untuk simulator akun kecil (xauusd/smallcap/).

Ditulis oleh sesi Claude khusus review yang tidak memegang engineering dan belum pernah menulis
kode di repo ini. Probe diturunkan dari preregistrasi, amandemen 01 dan
docs/SMALL_CAPITAL_SIMULATOR.md, BUKAN dari tests/test_smallcap.py. Probe yang GAGAL adalah temuan
terbuka (lihat reports/XAUUSD_B16_REVIEW.md), bukan tes yang rewel.

    python3 -m pytest -q -p no:cacheprovider scripts/b16_review/
    python3 scripts/b16_review/run_mutants.py      # mutan M01..N08 (+R) terhadap probe ini

SMALLCAP_QA_ROOT=<checkout lain> menguji paket xauusd dari checkout itu (dipakai run_mutants.py).
Folder ini sengaja di luar tests/ sehingga tidak dijalankan CI.
"""
import os
from pathlib import Path
import sys

ROOT = Path(os.environ.get("SMALLCAP_QA_ROOT") or Path(__file__).resolve().parents[2]).resolve()
sys.path.insert(0, str(ROOT))
sys.path.insert(1, str(Path(__file__).resolve().parent))
