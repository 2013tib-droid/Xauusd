"""Independent low-storage IQA: run from a checkout of the exact candidate.

    cd <candidate checkout> && LSIQA_CANDIDATE=$PWD python -m pytest -q -p no:cacheprovider <qa>/scripts/low_storage_iqa
"""
import os
from pathlib import Path
import sys

CANDIDATE = Path(os.environ.get("LSIQA_CANDIDATE", os.getcwd())).resolve()
if not (CANDIDATE / "scripts" / "low_storage" / "storage.py").is_file():
    raise RuntimeError("LSIQA_CANDIDATE must point at the low-storage candidate checkout")
sys.path.insert(0, str(CANDIDATE))
sys.path.insert(0, str(Path(__file__).parent))
