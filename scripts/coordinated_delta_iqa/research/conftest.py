"""Bind the independent delta research suite to a pinned candidate checkout (IQA_CANDIDATE_ROOT)."""
import os
import sys
from pathlib import Path

ROOT = os.environ.get("IQA_CANDIDATE_ROOT")
if not ROOT or not (Path(ROOT) / "xauusd/research/phase03c/walk_forward.py").is_file():
    raise RuntimeError("set IQA_CANDIDATE_ROOT to a checkout of the audited research or integrated candidate")
ROOT = str(Path(ROOT).resolve())
sys.path[:] = [p for p in sys.path if not p.rstrip("/").endswith("Xauusd")]
sys.path.insert(0, ROOT)
for name in [m for m in sys.modules if m == "xauusd" or m.startswith("xauusd.")]:
    del sys.modules[name]
import xauusd  # noqa: E402

assert str(Path(xauusd.__file__).resolve()).startswith(ROOT), xauusd.__file__


def pytest_addoption(parser):
    parser.addoption("--dense", action="store_true", help="run the slow dense selection fixtures (~10 min)")


def pytest_configure(config):
    config.addinivalue_line("markers", "dense: slow dense selection fixtures")


def pytest_collection_modifyitems(config, items):
    import pytest
    if config.getoption("--dense"):
        return
    skip = pytest.mark.skip(reason="dense fixture: pass --dense")
    for item in items:
        if "dense" in item.keywords:
            item.add_marker(skip)
