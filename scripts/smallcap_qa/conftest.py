"""Probe QA lintas-agen untuk simulator akun kecil (xauusd/smallcap/).

Ini QA LINTAS-AGEN (Claude memeriksa kode yang juga ditulis Claude), BUKAN QA independen.
Probe menguji terhadap spesifikasi (preregistrasi + amandemen 01 + docs/SMALL_CAPITAL_SIMULATOR.md),
bukan terhadap klaim penulis. Probe yang GAGAL adalah temuan terbuka, bukan tes yang rewel; lihat
reports/XAUUSD_SMALLCAP_SIMULATOR_CROSS_AGENT_QA.md.

    python3 -m pytest -q -p no:cacheprovider scripts/smallcap_qa/

SMALLCAP_QA_ROOT=<checkout lain> menguji paket xauusd dari checkout itu (dipakai mutation_probe.py).
Folder ini sengaja di luar tests/ sehingga tidak dijalankan CI.
"""
import os
from pathlib import Path
import sys

ROOT = Path(os.environ.get("SMALLCAP_QA_ROOT") or Path(__file__).resolve().parents[2]).resolve()
sys.path.insert(0, str(ROOT))
