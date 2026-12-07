"""DQA-R-01 closure IQA (7 Des 2026): probe independen terhadap checkout kandidat yang dipin.

    cd <checkout kandidat> && IQA_CANDIDATE_ROOT=$PWD PYTHONTZPATH="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
        python -m pytest -q -p no:cacheprovider --import-mode=importlib <repo QA>/scripts/dqa_r01_closure_iqa

  Riset     ed4bcbe36c27e6f7d57ff1c0f466ed41afa8289f
  Integrasi c9d25401f1b85ea4282645b421615fd8bd1583bd
  Baseline  829528b5afb49cf329c2c74c704bdc330cfb5ad0 (diharapkan gagal: CR-IQA-01)
"""
import os
from pathlib import Path
import sys

_root = os.environ.get("IQA_CANDIDATE_ROOT")
CANDIDATE = Path(_root).resolve() if _root else None
if CANDIDATE is None or not (CANDIDATE / "xauusd").is_dir():
    collect_ignore_glob = ["test_*.py"]
else:
    sys.path.insert(0, str(CANDIDATE))
