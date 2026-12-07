"""Pasang checkout kandidat OAuth (bukan cabang QA) ke sys.path.

Jalankan dari checkout kandidat yang dipin:

    OAUTH_IQA_CANDIDATE=<checkout 9764fb8> python -m pytest -q -rs <cabang QA>/scripts/oauth_iqa
"""
import os
from pathlib import Path
import sys

CANDIDATE = Path(os.environ.get("OAUTH_IQA_CANDIDATE", os.getcwd())).resolve()
if not (CANDIDATE / "scripts" / "low_storage" / "drive_diagnostic.py").is_file():
    raise RuntimeError("OAUTH_IQA_CANDIDATE harus menunjuk ke checkout kandidat Drive OAuth")
sys.path.insert(0, str(CANDIDATE))
sys.path.insert(0, str(Path(__file__).parent))
