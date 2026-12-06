"""Collect the R3 independent QA suite only in a tree that has the R2/R3 MT5 commitment code.

The QA branch carries these files on top of ``main``; they are meant to be overlaid on the
pinned candidate (or the R2 baseline for reproduction). See the QA report, section 10.
"""
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_EXPORTER = _ROOT / "scripts" / "mt5_history_export.py"
if not (_ROOT / "scripts" / "windows" / "winprep.py").is_file() or "def commitment(" not in _EXPORTER.read_text(
        encoding="utf-8"):
    collect_ignore_glob = ["test_*.py"]
