"""Track A — storage safety. Independent adversarial tests; synthetic and local only."""
import functools
import os
from pathlib import Path
import shutil
import subprocess

import pytest

import lsiqa
from lsiqa import GB, Probe

from scripts.low_storage import storage
from scripts.low_storage.storage import Admission, StorageError, WINDOWS_RESERVE, CLOUD_RESERVE, cloud_admit

JAVA = pytest.mark.skipif(not shutil.which("javac"), reason="JDK required")


# ---------------------------------------------------------------- configured budgets (fixture inputs)

@pytest.mark.parametrize("free_gb,headroom_gb", [(50, 18), (75, 43), (100, 68)])
def test_single_volume_matrix(tmp_path, free_gb, headroom_gb):
    probe = Probe({tmp_path: ("vol-c", free_gb * GB)})
    policy = Admission(tmp_path / "Windows", tmp_path / "stage", tmp_path / "cache", 9 * GB, 3 * GB, probe)
    assert policy.check(9 * GB, 3 * GB) == {"vol-c": headroom_gb * GB}
    # exact boundary: consuming the whole headroom on top still passes only within budget
    with pytest.raises(StorageError):
        policy.check(9 * GB + 1, 3 * GB)          # staging budget, not volume, refuses
    with pytest.raises(StorageError):
        policy.check(9 * GB, 3 * GB + 1)          # cache budget refuses
    # each of the three claims is probed: the system reserve is never skipped
    assert len(probe.calls) >= 3


@pytest.mark.parametrize("free_gb", [50, 75, 100])
def test_three_volume_matrix(tmp_path, free_gb):
    probe = Probe({tmp_path / "C": ("c", free_gb * GB), tmp_path / "D": ("d", free_gb * GB),
                   tmp_path / "E": ("e", free_gb * GB)})
    policy = Admission(tmp_path / "C", tmp_path / "D" / "stage", tmp_path / "E" / "cache", 9 * GB, 3 * GB, probe)
    assert policy.check(9 * GB, 3 * GB) == {"c": (free_gb - 20) * GB, "d": (free_gb - 9) * GB,
                                            "e": (free_gb - 3) * GB}


def test_reserve_is_decimal_and_boundary_exact(tmp_path):
    assert WINDOWS_RESERVE == 20 * 10**9 and CLOUD_RESERVE == 50 * 10**9
    need = WINDOWS_RESERVE + 9 * GB + 3 * GB
    ok = Admission(tmp_path, tmp_path, tmp_path, 9 * GB, 3 * GB, Probe({tmp_path: ("v", need)}))
    assert ok.check(9 * GB, 3 * GB) == {"v": 0}
    short = Admission(tmp_path, tmp_path, tmp_path, 9 * GB, 3 * GB, Probe({tmp_path: ("v", need - 1)}))
    with pytest.raises(StorageError):
        short.check(9 * GB, 3 * GB)
    # system volume below reserve refuses even with zero growth
    low = Admission(tmp_path, tmp_path, tmp_path, 9 * GB, 3 * GB, Probe({tmp_path: ("v", WINDOWS_RESERVE - 1)}))
    with pytest.raises(StorageError):
        low.check(0, 0)


def test_aliased_paths_are_summed_per_volume(tmp_path):
    """Two different paths reporting the same identity must share one capacity pool."""
    probe = Probe({tmp_path / "C": ("guid-1", 31 * GB), tmp_path / "mnt": ("guid-1", 31 * GB),
                   tmp_path / "E": ("guid-2", 500 * GB)})
    policy = Admission(tmp_path / "C", tmp_path / "mnt" / "stage", tmp_path / "E", 9 * GB, 3 * GB, probe)
    # 20 + 9 on guid-1 fits 31; cache on another volume
    assert policy.check(9 * GB, 3 * GB)["guid-1"] == 2 * GB
    aliased = Admission(tmp_path / "C", tmp_path / "mnt" / "stage", tmp_path / "mnt" / "cache", 9 * GB, 3 * GB,
                        probe)
    with pytest.raises(StorageError):           # 20 + 9 + 3 = 32 > 31
        aliased.check(9 * GB, 3 * GB)


def test_alias_uses_minimum_reported_free(tmp_path):
    readings = iter([40 * GB, 25 * GB, 40 * GB])
    probe = lambda _: ("v", next(readings))
    policy = Admission(tmp_path, tmp_path, tmp_path, 9 * GB, 3 * GB, probe)
    with pytest.raises(StorageError):            # min(40,25,40)=25 < 32
        policy.check(9 * GB, 3 * GB)


@pytest.mark.parametrize("reading", [(None, 100 * GB), ("", 100 * GB), ("v", None), ("v", -1),
                                     ("v", 1.5e12), ("v", True), ("v", "100000000000")])
def test_unmeasurable_storage_fails_closed(tmp_path, reading):
    policy = Admission(tmp_path, tmp_path, tmp_path, 9 * GB, 3 * GB, lambda _: reading)
    with pytest.raises((StorageError, ValueError)):
        policy.check(0)


def test_probe_exception_propagates(tmp_path):
    def broken(_):
        raise OSError("GetDiskFreeSpaceExW failed")
    with pytest.raises(OSError):
        Admission(tmp_path, tmp_path, tmp_path, GB, GB, broken).check(0)


@pytest.mark.parametrize("value", [-1, 1.0, None, True])
def test_claims_must_be_nonnegative_integers(tmp_path, value):
    policy = Admission(tmp_path, tmp_path, tmp_path, 9 * GB, 3 * GB, Probe({tmp_path: ("v", 10**15)}))
    with pytest.raises(ValueError):
        policy.check(value)
    with pytest.raises(ValueError):
        policy.check(0, value)
    with pytest.raises(ValueError):
        policy.check(0, stage_used=value)


def test_budget_not_capacity_is_the_binding_limit(tmp_path):
    """Configured budgets bind even with abundant measured capacity."""
    policy = Admission(tmp_path, tmp_path, tmp_path, 9 * GB, 3 * GB, Probe({tmp_path: ("v", 10**15)}))
    policy.check(4 * GB, stage_used=5 * GB)
    with pytest.raises(StorageError):
        policy.check(4 * GB, stage_used=5 * GB + 1)
    with pytest.raises(StorageError):
        policy.check(0, 0, cache_used=3 * GB + 1)


def test_cloud_floor():
    cloud_admit(50 * GB, 0)
    with pytest.raises(StorageError):
        cloud_admit(50 * GB - 1, 0)
    with pytest.raises(StorageError):
        cloud_admit(51 * GB, GB + 1)
    with pytest.raises(ValueError):
        cloud_admit(-1, 0)


# ---------------------------------------------------------------- actual local measurement (Linux st_dev)

def test_real_probe_same_device_aggregates(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir(); b.mkdir()
    device_a, free_a = storage.volume(a)
    device_b, _ = storage.volume(b)
    assert device_a == device_b and type(free_a) is int
    with pytest.raises(OSError):
        storage.volume(tmp_path / "missing")       # cannot measure -> refuse


def _mount(target, size):
    target.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["mount", "-t", "tmpfs", "-o", f"size={size}", "tmpfs", str(target)],
                            capture_output=True)
    return result.returncode == 0


@pytest.fixture
def tiny(tmp_path):
    """A real 4 MiB tmpfs plus a bind-mount alias of the same volume (privileged hosts only)."""
    vol, alias = tmp_path / "vol", tmp_path / "alias"
    if os.name != "posix" or not _mount(vol, "4m"):
        pytest.skip("tmpfs mount unavailable")
    alias.mkdir()
    if subprocess.run(["mount", "--bind", str(vol), str(alias)], capture_output=True).returncode:
        subprocess.run(["umount", str(vol)])
        pytest.skip("bind mount unavailable")
    try:
        yield vol, alias
    finally:
        subprocess.run(["umount", str(alias)])
        subprocess.run(["umount", str(vol)])


def test_actual_capacity_overrides_configured_budget(tmp_path, tiny):
    """Configured 100 MB staging on a real 4 MiB volume: measurement, not configuration, decides."""
    vol, alias = tiny
    (vol / "stage").mkdir()
    (vol / "cache").mkdir()
    sys_dir = tmp_path / "sys"
    sys_dir.mkdir()
    zero_reserve = functools.partial(Admission, probe=storage.volume)
    policy = zero_reserve(sys_dir, vol / "stage", vol / "cache", 100 * 10**6, 10 * 10**6)
    if storage.volume(sys_dir)[1] < WINDOWS_RESERVE:
        pytest.skip("host system volume below 20 GB")
    policy.check(2 * 2**20, 1 * 2**20)
    with pytest.raises(StorageError):
        policy.check(3 * 2**20, 2 * 2**20)           # 5 MiB > 4 MiB actual, within configured budgets


def test_bind_alias_aggregated_by_python_probe(tmp_path, tiny):
    vol, alias = tiny
    (vol / "stage").mkdir()
    (vol / "cache").mkdir()
    assert storage.volume(vol / "stage")[0] == storage.volume(alias / "cache")[0]
    sys_dir = tmp_path / "sys"
    sys_dir.mkdir()
    if storage.volume(sys_dir)[1] < WINDOWS_RESERVE:
        pytest.skip("host system volume below 20 GB")
    policy = Admission(sys_dir, vol / "stage", alias / "cache", 100 * 10**6, 10 * 10**6)
    policy.check(2 * 2**20, 1 * 2**20)
    with pytest.raises(StorageError):               # 3 + 2 MiB on one 4 MiB volume via two mount points
        policy.check(3 * 2**20, 2 * 2**20)


@JAVA
def test_java_bounded_aggregates_bind_alias(tmp_path, tiny):
    """Aggregate the two sub-reserve claims on one 4 MiB filesystem."""
    vol, alias = tiny
    root, cache, sys_dir = vol / "root", alias / "cache", tmp_path / "sys"
    for p in (root, vol / "cache", sys_dir):
        p.mkdir()
    hour = 3 * 2**20 - 65536                         # per-hour growth 3 MiB
    staging = 24 * (hour + 65536) + 2**20            # configured minimum for one day
    cache_budget = 2 * 2**20                         # spare cache 2 MiB
    # Python per-volume check of the same per-hour claim refuses (3 + 2 MiB > 4 MiB actual)
    with pytest.raises(StorageError):
        Admission(sys_dir, root, cache, staging, cache_budget,
                  lambda p: ("system", 100 * GB) if p == sys_dir else storage.volume(p)
                  ).check(hour + 65536, cache_budget)
    ticks = lsiqa.adversarial_day("2020-01-15")[:2]
    result = lsiqa.run_bounded(root, "alias", "2020-01-15", sys_dir, cache.resolve(), staging, cache_budget,
                               hour, ticks, mode="real-space")
    assert result["calls"] == 0 and "BOUNDED_STORAGE_REFUSED" in result["err"], result


# ---------------------------------------------------------------- Java Bounded stage contract

@pytest.fixture
def desk(tmp_path):
    for name in ("sys", "root", "cache"):
        (tmp_path / name).mkdir()
    return tmp_path


def _run(desk, folder, **kw):
    params = dict(staging_bytes=10**8, cache_bytes=10**7, hour_bytes=4096,
                  ticks=lsiqa.adversarial_day("2020-01-15"))
    params.update(kw)
    return lsiqa.run_bounded(desk / "root", folder, "2020-01-15", desk / "sys", desk / "cache",
                             params["staging_bytes"], params["cache_bytes"], params["hour_bytes"], params["ticks"],
                             mode=kw.get("mode", "normal"), approval=kw.get("approval", "write"))


@JAVA
def test_java_bounded_aggregates_shared_volume_with_redirected_system_path(desk):
    # Distinct directories live on one volume. A real-path redirect must retain
    # the system reserve in the same sum as both hourly claims.
    system = desk / "sys"
    alias = desk / "sys-alias"
    if os.name == "nt":
        created = subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(alias), str(system)],
                                 capture_output=True)
        assert created.returncode == 0, created.stderr
    else:
        alias.symlink_to(system, target_is_directory=True)
    hour = 3 * 2**20 - 65536
    try:
        result = lsiqa.run_bounded(desk / "root", "shared", "2020-01-15", alias, desk / "cache",
                                   24 * (hour + 65536) + 2**20, 2 * 2**20, hour, [],
                                   mode="shared-volume")
        assert result["calls"] == 0 and "BOUNDED_STORAGE_REFUSED" in result["err"], result
    finally:
        alias.rmdir() if os.name == "nt" else alias.unlink()


@JAVA
def test_java_bounded_refuses_unknown_volume_identity(desk):
    result = _run(desk, "identity", mode="unknown-volume-platform")
    assert result["calls"] == 0 and result["err"] == "BOUNDED_STORAGE_REFUSED", result


@JAVA
def test_java_bounded_full_day(desk):
    result = _run(desk, "ok")
    assert result["calls"] == 24 and result["err"] == "", result
    assert len(list((desk / "root" / "ok").glob("*.receipt"))) == 24
    assert len(list((desk / "root" / "ok.jforex-commitment").glob("*.committed"))) == 24


@JAVA
@pytest.mark.parametrize("approval,expect", [("none", "AUTHORIZATION_REQUIRED"),
                                             ("tamper", "AUTHORIZATION_REQUIRED")])
def test_java_bounded_requires_bound_approval(desk, approval, expect):
    result = _run(desk, "auth", approval=approval)
    assert result["calls"] == 0 and expect in result["err"], result
    assert not (desk / "root" / "auth").exists()


@JAVA
def test_java_bounded_rejects_staging_below_day_minimum(desk):
    minimum = 24 * (4096 + 65536) + 2**20
    result = _run(desk, "small", staging_bytes=minimum - 1)
    assert result["calls"] == 0 and "AUTHORIZATION_REQUIRED" in result["err"], result
    result = _run(desk, "exact", staging_bytes=minimum)
    assert result["calls"] == 24, result


@JAVA
def test_java_bounded_system_path_must_match_systemroot(desk, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    env_mismatch = subprocess.run(
        ["java", "-cp", str(lsiqa.java_classes()), "BoundedHarness", str(desk / "root"), "sysmis", "2020-01-15",
         str(other), str(desk / "cache"), str(10**8), str(10**7), "4096", str(_ticks(desk)), "normal", "write"],
        env={**os.environ, "SystemRoot": str(desk / "sys")}, capture_output=True, text=True, timeout=120)
    assert "CALLS=0" in env_mismatch.stdout and "BOUNDED_STORAGE_REFUSED" in env_mismatch.stdout


def _ticks(desk):
    path = desk / "ticks.csv"
    path.write_text("".join(",".join(map(str, r)) + "\n" for r in lsiqa.adversarial_day("2020-01-15")))
    return path


@JAVA
def test_java_bounded_cache_inside_staging_refused(desk):
    inner = desk / "root" / "vendor-cache"
    inner.mkdir()
    result = lsiqa.run_bounded(desk / "root", "nested", "2020-01-15", desk / "sys", inner, 10**8, 10**7, 4096,
                               lsiqa.adversarial_day("2020-01-15"))
    assert result["calls"] == 0 and "BOUNDED_STORAGE_REFUSED" in result["err"], result


@JAVA
def test_java_bounded_existing_staging_counts(desk):
    minimum = 24 * (4096 + 65536) + 2**20
    (desk / "root" / "older-day.bin").write_bytes(b"\0" * (minimum - 1000))
    result = _run(desk, "full", staging_bytes=minimum)
    assert result["calls"] == 0 and "BOUNDED_STORAGE_REFUSED" in result["err"], result


@JAVA
def test_java_bounded_cache_over_budget_before_start(desk):
    (desk / "cache" / "vendor.bin").write_bytes(b"\0" * 1001)
    result = _run(desk, "cachefull", cache_bytes=1000)
    assert result["calls"] == 0 and "BOUNDED_STORAGE_REFUSED" in result["err"], result


@JAVA
def test_java_bounded_vendor_cache_growth_detected_only_after_call(desk):
    """The wrapper cannot bound writes inside one getTicks call; it refuses after the fact."""
    result = _run(desk, "grow", cache_bytes=150_000, mode="cachegrow=100000")
    assert result["calls"] == 2 and "BOUNDED_STORAGE_REFUSED" in result["err"], result
    used = sum(p.stat().st_size for p in (desk / "cache").iterdir())
    assert used == 200_000 > 150_000                 # overshoot = one full call's vendor growth


@JAVA
def test_java_bounded_dense_hour_refused_and_retained(desk):
    dense = [(lsiqa.ms("2020-01-15T05:00:00+00:00") + i, 1930.5, 1930.75, 1.0, 1.0) for i in range(400)]
    ticks = lsiqa.adversarial_day("2020-01-15") + dense
    first = _run(desk, "dense", ticks=ticks)
    assert first["calls"] == 6 and "BOUNDED_STORAGE_REFUSED" in first["err"], first
    folder = desk / "root" / "dense"
    hour5 = f"{lsiqa.ms('2020-01-15T05:00:00+00:00'):013d}_{lsiqa.ms('2020-01-15T06:00:00+00:00'):013d}"
    assert (folder / f"{hour5}.receipt").read_text().split(",")[7] == "IN_PROGRESS"
    assert not (folder / f"{hour5}.csv").exists()
    assert (folder / f"{hour5}.csv.part").stat().st_size <= 4096
    second = _run(desk, "dense", ticks=ticks, approval="keep")
    assert second["calls"] == 1 and "BOUNDED_STORAGE_REFUSED" in second["err"], second
    archived = list((folder / "interrupted").iterdir())
    assert archived and all(p.stat().st_size <= 4096 for p in archived)


@JAVA
def test_java_bounded_resume_after_stop_is_identical(desk):
    _run(desk, "clean")
    stopped = _run(desk, "resumed", mode="stopafter=7")
    assert stopped["calls"] == 7
    resumed = _run(desk, "resumed", approval="keep")
    assert resumed["calls"] == 17 and resumed["err"] == "", resumed
    clean = {p.name: p.read_bytes() for p in (desk / "root" / "clean").glob("*.csv")}
    again = {p.name: p.read_bytes() for p in (desk / "root" / "resumed").glob("*.csv")}
    assert clean == again and len(clean) == 24


# ---------------------------------------------------------------- legacy 250 GiB gate

def test_legacy_full_gate_preserved():
    """HIST-EXP-01 retains the bulk budget on Dev and refuses mixed Full."""
    from types import SimpleNamespace
    from scripts.windows import winprep

    source = (lsiqa.CANDIDATE / "scripts" / "windows" / "winprep.py").read_text(encoding="utf-8")
    assert '(250 if args.ticks else 8) * GIB if args.stage == "Dev"' in source
    assert "storage(root, 250 * GIB)" in source
    with pytest.raises(ValueError, match="Mixed history disabled"):
        winprep.plans(SimpleNamespace(stage="Full", authorize_full=winprep.APPROVAL, window=None))

    git = ["git", "-C", str(lsiqa.CANDIDATE)]
    base = "3eb7bd9a3f6eb6c228287c0b916f04819af2755b"
    legacy = subprocess.check_output([*git, "show", base + ":scripts/windows/winprep.py"])
    assert b'(250 if args.ticks else 8) * GIB if args.stage == "Full"' in legacy

    # Exact post-images from cf4073b for the four affected paths in this check.
    # Keep the original path scope, including new files and mode changes.
    expected = {
        "scripts/mt5_history_export.py": "71ee9b50681c70805e680c50c1c01004b468744f",
        "scripts/windows/02_xm_acquire.ps1": "e28ac4976797106a9e8e0a6eadd1708880482d0d",
        "scripts/windows/test_winprep.py": "5939e3b51dc89847483f64132cd969ecdfcd6079",
        "scripts/windows/winprep.py": "d0fe70de0c18b7f82edcabc664374d347fcd08e6",
    }
    diff = subprocess.check_output([*git, "diff", "--raw", "--no-abbrev", "--no-renames",
                                    base, "HEAD", "--", "scripts/windows", "scripts/mt5_history_export.py",
                                    "scripts/validate_broker_history.py"], text=True)
    actual = {}
    for row in diff.splitlines():
        metadata, name = row.split("\t")
        before, after, _, blob, status = metadata.split()
        assert (before, after, status) == (":100644", "100644", "M")
        actual[name] = blob
    assert actual == expected


def test_prepare_admits_before_any_native_prerequisite(tmp_path, monkeypatch):
    """Day admission (peak + full cache budget + reserve) must refuse before vendor checks run."""
    from types import SimpleNamespace
    from scripts.low_storage import prepare as prep
    from scripts.windows import winprep

    root, cache = tmp_path / "root", tmp_path / "cache"
    root.mkdir(); cache.mkdir()
    called = []

    class Reached(Exception):
        pass

    def prerequisites(a):
        called.append(a)
        raise Reached()        # stop at the ordering point; later provenance steps are out of scope

    monkeypatch.setattr(winprep, "jforex_prerequisites", prerequisites)
    probe = Probe({tmp_path: ("v", 20 * GB + 2 * 10**9)})
    monkeypatch.setattr(prep, "Admission", functools.partial(Admission, probe=probe))
    import datetime as dt
    args = SimpleNamespace(authorize_full=winprep.APPROVAL, approve_day=prep.TOKEN, root=str(root),
                           cache=str(cache), client_build="4.1.0", hour_bytes=40 * 10**6, staging_bytes=2 * 10**9,
                           cache_bytes=10**9, day=dt.date(2020, 1, 15), run="r1", resume=False)
    # daily peak 24*(40e6+65536)+1 MiB = 0.962 GB; cache claim 1 GB; reserve 20 GB: 21.96 GB <= 22 GB
    with pytest.raises(Reached):                    # admission passed, prerequisites reached
        prep.prepare(args, tmp_path / "sys")
    assert called, "admission should pass for this sizing"
    called.clear()
    tight = SimpleNamespace(**{**vars(args), "cache_bytes": 2 * 10**9, "run": "r2"})
    with pytest.raises(StorageError):
        prep.prepare(tight, tmp_path / "sys")
    assert not called
