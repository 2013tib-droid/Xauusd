"""Collect only when overlaid on a candidate tree that also carries the unchanged R2 audit suites.

This QA branch is based on ``main``. Overlay this directory and ``scripts/winprep_r2_iqa`` from
``8a35bafe902ab7cce5657a471cf1f820d9592880`` on the pinned candidate before running (report section 10).
"""
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_EXPORTER = _ROOT / "scripts" / "mt5_history_export.py"
_R2_AUDIT = _ROOT / "scripts" / "winprep_r2_iqa" / "test_continuation_r2.py"
if (not _R2_AUDIT.is_file() or not _EXPORTER.is_file()
        or "def commitment(" not in _EXPORTER.read_text(encoding="utf-8")):
    collect_ignore_glob = ["test_*.py"]
