"""LS-IQA-02: agregasi volume per jam di exporter Java mode Bounded, pada volume tmpfs sungguhan.

Membutuhkan Linux dengan hak mount (root). Setiap kasus juga dibandingkan dengan keputusan
`Admission` Python untuk klaim yang sama, karena perbedaan keduanya adalah inti temuan aslinya.
"""
import os
import shutil
import subprocess

import pytest

import lsiqa
from scripts.low_storage import storage
from scripts.low_storage.storage import Admission, StorageError

pytestmark = pytest.mark.skipif(not shutil.which("javac") or os.name != "posix", reason="JDK + Linux required")
DAY = "2020-01-15"
HOUR = 3 * 2**20 - 65536            # pertumbuhan staging per jam = 3 MiB
CACHE = 2 * 2**20                   # sisa anggaran cache = 2 MiB
STAGING = 24 * (HOUR + 65536) + 2**20


def mount(target, size):
    target.mkdir(parents=True, exist_ok=True)
    if subprocess.run(["mount", "-t", "tmpfs", "-o", f"size={size}", "tmpfs", str(target)],
                      capture_output=True).returncode:
        if os.environ.get("LSIQA_REQUIRE_MOUNTS") == "1":
            pytest.fail("Hosted Linux tmpfs mount unavailable")
        pytest.skip("tmpfs mount unavailable")
    return target


@pytest.fixture
def mounts(tmp_path):
    made = []

    def make(name, size=None, bind=None):
        target = tmp_path / name
        if bind is not None:
            target.mkdir()
            if subprocess.run(["mount", "--bind", str(bind), str(target)], capture_output=True).returncode:
                if os.environ.get("LSIQA_REQUIRE_MOUNTS") == "1":
                    pytest.fail("Hosted Linux bind mount unavailable")
                pytest.skip("bind mount unavailable")
        else:
            mount(target, size)
        made.append(target)
        return target

    yield make
    for target in reversed(made):
        subprocess.run(["umount", str(target)])


def layout(tmp_path, mounts, case):
    system = tmp_path / "sys"
    system.mkdir()
    if case == "bind-alias-4m":
        vol = mounts("vol", "4m")
        cache_parent = mounts("alias", bind=vol)
    elif case == "symlink-alias-4m":
        vol = mounts("vol", "4m")
        (tmp_path / "link").symlink_to(vol, target_is_directory=True)
        cache_parent = tmp_path / "link"
    elif case == "distinct-4m-volumes":
        vol = mounts("vol", "4m")
        cache_parent = mounts("other", "4m")
    elif case == "bind-alias-16m":
        vol = mounts("vol", "16m")
        cache_parent = mounts("alias", bind=vol)
    else:
        raise AssertionError(case)
    (vol / "root").mkdir()
    (cache_parent / "cache").mkdir(exist_ok=True)
    return system, vol / "root", cache_parent / "cache"


CASES = {"bind-alias-4m": False, "symlink-alias-4m": False, "distinct-4m-volumes": True, "bind-alias-16m": True}


@pytest.mark.parametrize("case", sorted(CASES))
def test_02_java_matches_python_per_volume_decision(tmp_path, mounts, case):
    system, root, cache = layout(tmp_path, mounts, case)
    python = Admission(system, root, cache, STAGING, CACHE,
                       lambda p: ("system", 100 * lsiqa.GB) if p == system else storage.volume(p))
    try:
        python.check(HOUR + 65536, CACHE)
        python_admits = True
    except StorageError:
        python_admits = False
    result = lsiqa.run_bounded(root, "alias", DAY, system, cache, STAGING, CACHE, HOUR,
                               lsiqa.adversarial_day(DAY)[:2], mode="real-space")
    java_admits = result["calls"] == 24 and "BOUNDED_STORAGE_REFUSED" not in result["err"]
    if not java_admits:
        assert result["calls"] == 0 and "BOUNDED_STORAGE_REFUSED" in result["err"], result
    assert (python_admits, java_admits) == (CASES[case], CASES[case]), result


def test_02_unknown_volume_identity_refused(tmp_path):
    for name in ("sys", "root", "cache"):
        (tmp_path / name).mkdir()
    result = lsiqa.run_bounded(tmp_path / "root", "unknown", DAY, tmp_path / "sys", tmp_path / "cache",
                               10**8, 10**7, 4096, lsiqa.adversarial_day(DAY), mode="unknown-volume-platform")
    assert result["calls"] == 0 and result["err"] == "BOUNDED_STORAGE_REFUSED", result
