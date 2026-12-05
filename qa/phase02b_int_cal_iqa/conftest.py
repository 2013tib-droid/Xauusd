import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# These tests target the INT-CAL candidate checkout, not this tree. Without
# INTCAL_CANDIDATE_ROOT (e.g. a bare `pytest` at the repo root) they are not collected.
if not os.environ.get("INTCAL_CANDIDATE_ROOT"):
    collect_ignore_glob = ["test_iqa_*.py"]
