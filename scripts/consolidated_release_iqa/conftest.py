"""Konsolidasi IQA 7 Des 2026: probe adversarial terhadap checkout kandidat yang dipin.

    cd <checkout kandidat> && IQA_CANDIDATE_ROOT=$PWD python -m pytest -q -p no:cacheprovider \
        <repo QA>/scripts/consolidated_release_iqa/<file>

  test_oauth_iqa.py            -> 81fde6ff7127bb13fc64e1e1db4a994ae5b09e01 (Drive OAuth)
  test_dqa_r01_consecutive.py  -> 829528b5afb49cf329c2c74c704bdc330cfb5ad0 / 1c50ef61 (DIHARAPKAN GAGAL: CR-IQA-01)
  test_rt_dqa01_provider.py    -> 81d6d7ce6f10e9740c866afc0162f05ed069a243 / 1c50ef61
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
