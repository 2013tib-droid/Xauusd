"""Independent 03B/03C QA suite: bind imports to a pinned candidate checkout.

Run with IQA_CANDIDATE_ROOT=/path/to/detached/checkout. The suite never imports
from this QA branch's own `xauusd` package (main does not contain the research
framework), so a missing root is a hard error rather than a silent skip.
"""
import os
import sys
from pathlib import Path

ROOT = os.environ.get("IQA_CANDIDATE_ROOT")
if not ROOT or not (Path(ROOT) / "xauusd/research/signals.py").is_file():
    raise RuntimeError("set IQA_CANDIDATE_ROOT to a checkout of the audited candidate")
ROOT = str(Path(ROOT).resolve())
sys.path[:] = [p for p in sys.path if not p.endswith("Xauusd") or p == ROOT]
sys.path.insert(0, ROOT)
sys.path.insert(1, str(Path(__file__).resolve().parent))
for name in [m for m in sys.modules if m == "xauusd" or m.startswith("xauusd.")]:
    del sys.modules[name]
import xauusd  # noqa: E402

assert str(Path(xauusd.__file__).resolve()).startswith(ROOT), xauusd.__file__

HAS_03C = (Path(ROOT) / "xauusd/research/phase03c/walk_forward.py").is_file()
collect_ignore = [] if HAS_03C else ["test_iqa_03c_research.py"]
