"""Re-verifikasi terarah LS-IQA-01–05 terhadap checkout kandidat yang dipin.

    cd <checkout kandidat> && LSIQA_CANDIDATE=$PWD python -m pytest -q -p no:cacheprovider \
        <repo QA>/scripts/low_storage_reverify

Suite ini memakai helper IQA yang diadopsi kandidat (custody, double Drive, harness Java), tetapi
setiap pengujian, double tambahan, dan fault di sini ditulis untuk siklus ini.
"""
import os
from pathlib import Path
import sys

CANDIDATE = Path(os.environ.get("LSIQA_CANDIDATE", os.getcwd())).resolve()
if not (CANDIDATE / "scripts" / "low_storage" / "storage.py").is_file():
    raise RuntimeError("LSIQA_CANDIDATE must point at the low-storage candidate checkout")
sys.path.insert(0, str(CANDIDATE))
sys.path.insert(0, str(CANDIDATE / "scripts" / "low_storage_iqa"))
sys.path.insert(0, str(Path(__file__).parent))
