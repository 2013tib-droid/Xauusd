"""Probe review B1 (CR-IQA-01), ditulis oleh peninjau. Tidak mengimpor helper dari probe lain.

    cd <checkout yang ditinjau> && IQA_CANDIDATE_ROOT=$PWD PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
        python -m pytest -q -p no:cacheprovider <repo ini>/scripts/b1_review

Target: 933cce5de043b2a7174465b4605703aba45b19e2 (harus lolos, kecuali xfail strict = temuan).
Kontrol: 829528b5afb49cf329c2c74c704bdc330cfb5ad0 (fuzz dan sebagian probe terarah harus gagal).
Opsi --b1-scenarios N mengubah jumlah skenario fuzz per sisi (bawaan 1500).
"""
import os
import sys
from pathlib import Path

ROOT = os.environ.get("IQA_CANDIDATE_ROOT")
if not ROOT or not (Path(ROOT) / "xauusd/research/replay.py").is_file():
    raise RuntimeError("set IQA_CANDIDATE_ROOT ke checkout yang ditinjau")
ROOT = str(Path(ROOT).resolve())
sys.path.insert(0, ROOT)
for _name in [m for m in sys.modules if m == "xauusd" or m.startswith("xauusd.")]:
    del sys.modules[_name]
import xauusd  # noqa: E402

assert str(Path(xauusd.__file__).resolve()).startswith(ROOT), xauusd.__file__


def pytest_addoption(parser):
    parser.addoption("--b1-scenarios", type=int, default=1500)


def pytest_generate_tests(metafunc):
    if "scenario_seed" in metafunc.fixturenames:
        n = metafunc.config.getoption("--b1-scenarios")
        metafunc.parametrize("scenario_seed", range(n))
