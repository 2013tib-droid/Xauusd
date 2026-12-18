"""Penjaga isolasi POSIX-only (W-NAT-07) agar bukan skip sembarangan.

1. Daftar `POSIX_ONLY` persis sama dengan modul tes yang graf impornya mencapai
   `fcntl` (tidak boleh kurang, tidak boleh lebih).
2. Tanpa `fcntl`, modul produksi gagal tertutup saat impor; tidak ada fallback
   tanpa lock yang diam-diam berjalan.
3. Di Windows, W-NAT-07 dikunci strict xfail: bila suatu saat modul itu bisa
   diimpor di Windows, tes ini XPASS dan memaksa daftar diperbarui.
"""
import os
import subprocess
import sys

import pytest

from _posix_only import POSIX_ONLY, ROOT, reaches_posix_only

TESTS = ROOT / "tests"
PRODUCTION = ("xauusd.data_pipeline.ingest", "tools.phase02b_int.publication")


def test_posix_only_list_matches_import_graph():
    found = sorted(path.relative_to(TESTS).as_posix() for path in TESTS.rglob("*.py")
                   if reaches_posix_only(path))
    conftests = [path for path in found if path.endswith("conftest.py")]
    assert conftests == [], "conftest yang mencapai fcntl akan menggagalkan seluruh direktori"
    assert found == sorted(POSIX_ONLY)


def test_scanner_sees_transitive_and_sibling_imports():
    # Kontrol positif/negatif pemindai itu sendiri.
    assert reaches_posix_only(ROOT / "xauusd/data_pipeline/ingest.py")
    assert reaches_posix_only(ROOT / "xauusd/data_pipeline/cli.py")          # via ingest
    assert reaches_posix_only(TESTS / "data_pipeline/test_qa_resolution.py")  # via test_pipeline
    assert not reaches_posix_only(ROOT / "scripts/mt5_history_export.py")     # fcntl di dalam fungsi
    assert not reaches_posix_only(TESTS / "phase02b_int_iqa/test_iqa_adapters.py")


@pytest.mark.parametrize("module", PRODUCTION)
def test_import_fails_closed_without_fcntl(module):
    code = (f"import sys; sys.modules['fcntl'] = None; sys.path.insert(0, {str(ROOT)!r})\n"
            f"try:\n    import {module}\nexcept ModuleNotFoundError as e:\n"
            f"    print(e.name); raise SystemExit(0)\nraise SystemExit(3)\n")
    result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True,
                            cwd=ROOT, timeout=120)
    assert result.returncode == 0, result.stderr or result.stdout
    assert result.stdout.strip() == "fcntl"


@pytest.mark.xfail(os.name == "nt", strict=True, raises=ModuleNotFoundError,
                   reason="W-NAT-07 OPEN: fcntl di data_pipeline/publication; keputusan owner")
@pytest.mark.parametrize("module", PRODUCTION)
def test_w_nat_07_import_on_this_os(module):
    __import__(module)


def test_conftest_isolates_only_on_windows():
    # Muat berdasarkan path: nama modul "conftest" bisa milik direktori lain.
    import importlib.util
    spec = importlib.util.spec_from_file_location("tests_root_conftest", TESTS / "conftest.py")
    conftest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conftest)
    assert conftest.collect_ignore == (list(POSIX_ONLY) if os.name == "nt" else [])
