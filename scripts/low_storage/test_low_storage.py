"""Synthetic only. The deterministic backend has no outgoing connection path."""
from collections import Counter
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from scripts import mt5_history_export as mt5
from scripts.low_storage.archive import Archive
from scripts.low_storage.drive import (AuthorizationExpired, CHUNK, Drive, DriveConfig,
                                       QuotaExceeded, RemoteError, Response, Retryable)
from scripts.low_storage.mock_drive import MockDrive
from scripts.low_storage.partition import DAY_MS, HEADER, convert, ordered_ticks
from scripts.low_storage.replay import replay
from scripts.low_storage.storage import Admission, GB, StorageError, cloud_admit, digest
from scripts.windows.jforex_fixture import desktop_commit, desktop_scope
from xauusd.data_pipeline.aggregate import aggregate_day

START = datetime(2020, 1, 1, tzinfo=UTC)


def seal_day(parent, day):
    root = parent / day.date().isoformat()
    root.mkdir()
    end = day + timedelta(days=1)
    session_id = "00000000-0000-0000-0000-000000000001"
    session = root / "session.txt"
    session.write_bytes(("schema=2\nsource=Dukascopy/JForex\ninstrument=XAU/USD\nenvironment=DEMO\n"
                         f"session_id={session_id}\n").encode())
    (root / "request.txt").write_bytes(("schema=2\nsymbol=XAU/USD\nsource=JForex\nchunk_ms=3600000\n"
                                        f"start={day.isoformat()}\nend_exclusive={end.isoformat()}\n"
                                        f"session_id={session_id}\nsession_sha256={digest(session)}\n"
                                        "stage=Bounded\n").encode())
    desktop_scope(root)
    for hour in range(24):
        begin = mt5.epoch_ms(day + timedelta(hours=hour))
        stop = begin + 3_600_000
        stamp = begin if hour == 0 else stop - 1
        with_ticks = hour in {0, 23}
        leaf = f"{begin:013d}_{stop:013d}"
        raw = root / f"{leaf}.csv"
        data = f"{stamp},1930.0100,1930.09,1E-4,2.0\n{stamp},1930.03,1930.1,2.5,3.0\n"
        raw.write_bytes((",".join(HEADER) + "\n" + (data if with_ticks else "")).encode())
        bounds = f"{stamp},{stamp}" if with_ticks else ","
        status = "OBSERVED" if with_ticks else "EMPTY_UNCLASSIFIED"
        (root / f"{leaf}.receipt").write_bytes(
            f"{begin},{stop},{2 if with_ticks else 0},{bounds},{raw.stat().st_size},{digest(raw)},{status},0,0,0\n".encode())
        raw.with_suffix(".sealed").write_bytes(raw.with_suffix(".receipt").read_bytes())
        desktop_commit(raw)
    return root


@pytest.fixture
def workspace(tmp_path):
    root, dest, cache, state = [tmp_path / name for name in ("raw", "out", "cache", "state")]
    for path in (root, dest, cache, state):
        path.mkdir()

    def admit(stage, probe=lambda _: ("shared", 75 * GB)):
        return Admission(tmp_path, stage, cache, 5 * GB, 2 * GB, probe)

    return SimpleNamespace(raw=root, dest=dest, cache=cache, state=state, admit=admit)


def entry(dest, day):
    key = day.date().isoformat() + ".json"
    return {"path": key, "sha256": digest(dest / key)}


@pytest.mark.parametrize("free,left", [(50, 18), (75, 43), (100, 68)])
def test_storage_capacity(free, left, tmp_path):
    policy = Admission(tmp_path, tmp_path, tmp_path, 9 * GB, 3 * GB, lambda _: ("volume", free * GB))
    assert policy.check(9 * GB, 3 * GB) == {"volume": left * GB}
    with pytest.raises(StorageError):
        policy.check(9 * GB, 3 * GB, stage_used=1)


def test_unknown_separate_and_cloud(workspace):
    policy = workspace.admit(workspace.dest, lambda p: (p, 20 * GB if p == workspace.dest.parent else GB))
    policy.check(GB, GB)
    with pytest.raises(StorageError):
        policy.check(GB + 1, GB)
    with pytest.raises(StorageError):
        workspace.admit(workspace.dest, lambda _: (None, 100 * GB)).check(0)
    with pytest.raises(ValueError):
        workspace.admit(workspace.dest, lambda _: ("volume", None)).check(0)
    cloud_admit(51 * GB, GB)
    with pytest.raises(StorageError):
        cloud_admit(51 * GB, GB + 1)


def test_partition_restart_and_checksum(workspace):
    raw = seal_day(workspace.raw, START)
    unknown = workspace.admit(workspace.dest, lambda _: ("shared", 20 * GB))
    with pytest.raises(StorageError):
        convert(raw, workspace.dest, unknown, GB)
    assert not list(workspace.dest.glob("*.json"))
    policy = workspace.admit(workspace.dest)
    with pytest.raises(OSError, match="exceeded"):
        convert(raw, workspace.dest, policy, 10)
    manifest = convert(raw, workspace.dest, policy, GB)
    assert manifest["rows"] == 4 and manifest["coverage_qualified"] is False
    assert convert(raw, workspace.dest, policy, GB) == manifest
    candidate = next(raw.glob("*.csv"))
    candidate.write_bytes(candidate.read_bytes() + b"unexpected")
    with pytest.raises(ValueError, match="checksum|size"):
        convert(raw, workspace.dest, policy, GB)


def test_partition_replay_matches_monolithic(workspace):
    entries = []
    for day in (START, START + timedelta(days=1)):
        convert(seal_day(workspace.raw, day), workspace.dest, workspace.admit(workspace.dest), GB)
        entries.append(entry(workspace.dest, day))
    end = START + timedelta(days=2)
    catalog = {"start_utc": START.isoformat(), "end_exclusive_utc": end.isoformat(),
               "partitions": entries, "version": "synthetic"}
    calendar = SimpleNamespace(state=lambda _: "active")
    policy = Admission(workspace.raw.parent, workspace.state, workspace.dest, GB, GB,
                       lambda _: ("shared", 75 * GB))
    ticks = list(ordered_ticks(workspace.dest, entries, mt5.epoch_ms(START),
                              mt5.epoch_ms(START) + 2 * DAY_MS, admission=policy))
    assert len(ticks) == 8
    assert ticks[2]["timestamp_utc"] < ticks[4]["timestamp_utc"]
    assert ticks[2]["timestamp_utc"] == ticks[3]["timestamp_utc"]
    assert ticks[0]["source"]["bid_volume"] == "1E-4"
    assert ticks[1]["source"]["ask_volume"] == "3.0"
    run = SimpleNamespace(start=START, end=end, latency=0, version="synthetic", calendar=calendar,
                          store=SimpleNamespace(kind="tick", provider="jforex", instrument="XAUUSD"))
    baseline = dict(aggregate_day(run, ticks, frames=(1, 5, 15)))
    actual, gaps = {1: [], 5: [], 15: []}, Counter()
    for bars, accounting in replay(workspace.dest, catalog, calendar, max_rows_15m=100, admission=policy):
        for frame, values in bars.items():
            actual[frame].extend(values)
        gaps.update(accounting)
    assert baseline == actual
    assert [len(bars) for bars in actual.values()] == [4, 4, 4]
    assert actual[1][0]["bid_open"] != actual[1][0]["bid_close"]
    assert actual[1][0]["ask_open"] != actual[1][0]["ask_close"]
    assert gaps == {"active_missing": 2876, "observed": 4}
    with pytest.raises(ValueError):
        list(replay(workspace.dest, {**catalog, "partitions": entries[:1]}, calendar,
                    max_rows_15m=100, admission=policy))
    with pytest.raises(ValueError, match="hash"):
        list(replay(workspace.dest, {**catalog, "partitions": [{**entries[0], "sha256": "x"}, entries[1]]},
                    calendar, max_rows_15m=100, admission=policy))


def setup_archive(workspace):
    mock = MockDrive()
    drive = Drive(DriveConfig("private", lambda: "synthetic"), mock)
    archive = Archive(drive, workspace.state, workspace.admit(workspace.state), wait=lambda _: None)
    return mock, drive, archive


def test_upload_download_restarts_and_corruption(workspace):
    mock, drive, archive = setup_archive(workspace)
    data = b"a" * CHUNK + b"second"
    source = workspace.raw / "synthetic.bin"
    source.write_bytes(data)
    records = {}
    key = "a" * 64

    def interrupt(method, path, headers):
        span = headers.get("Content-Range", "")
        if method == "PUT" and span.startswith(f"bytes {CHUNK}-"):
            raise TimeoutError

    mock.hook = interrupt
    with pytest.raises(Retryable):
        archive._put(source, key, len(data), digest(source), lambda: None, records, "standalone")
    assert len(mock.objects) == 0
    assert records[key]["session"]
    mock.hook = lambda *_: None
    record = archive._put(source, key, len(data), digest(source), lambda: None, records, "standalone")
    assert len(mock.objects) == 1
    assert archive._put(source, key, len(data), digest(source), lambda: None, records, "standalone") == record

    def block_download(method, path, headers):
        if headers.get("Range", "").startswith(f"bytes={CHUNK}-"):
            raise ConnectionError

    mock.hook = block_download
    target = workspace.cache / record["sha256"]
    with pytest.raises(Retryable):
        drive.download(record, target, workspace.admit(workspace.dest), maximum=2 * CHUNK)
    assert not target.exists()
    assert next(workspace.cache.glob("*.part")).stat().st_size == CHUNK
    mock.hook = lambda *_: None
    assert drive.download(record, target, workspace.admit(workspace.dest), maximum=2 * CHUNK).read_bytes() == data
    mock.read_corruption = True
    with pytest.raises(RemoteError, match="readback"):
        drive.readback(record)
    mock.read_corruption = False
    meta, payload = mock.objects[record["id"]]
    mock.objects["duplicate"] = ({**meta, "id": "duplicate"}, payload)
    with pytest.raises(RemoteError, match="duplicate"):
        archive._put(source, key, len(data), digest(source), lambda: None, records, "standalone")


def test_replay_cache_scope_and_reserve(workspace):
    mock, drive, archive = setup_archive(workspace)
    source = workspace.raw / "fixture"
    source.write_bytes(b"cache fixture")
    record = archive._put(source, "c" * 64, source.stat().st_size, digest(source), lambda: None, {}, "standalone-cache")
    policy = workspace.admit(workspace.dest)
    with drive.replay_cache(record, policy, maximum=20) as path:
        assert path.read_bytes() == source.read_bytes()
        with pytest.raises(ValueError, match="lock"):
            drive.download(record, path, policy, maximum=20)
    assert not path.exists() and source.exists()
    no_cache = Admission(policy.system, policy.staging, policy.cache, GB, 0, policy.probe)
    with pytest.raises(StorageError):
        with drive.replay_cache(record, no_cache, maximum=20):
            pytest.fail("Exceeded cache budget")


def test_prepare_rejects_missing_scope_before_native_verification(workspace):
    from scripts.low_storage.prepare import prepare

    with pytest.raises(ValueError, match="explicit"):
        prepare(SimpleNamespace(authorize_full=None, approve_day=None), workspace.raw.parent)


def test_expired_session_uses_same_immutable_id(workspace):
    mock, drive, archive = setup_archive(workspace)
    source = workspace.raw / "synthetic.bin"
    source.write_bytes(b"abc")
    key = "b" * 64
    records = {key: {"key": key, "bytes": 3, "sha256": digest(source), "id": "previous",
                     "session": "https://www.googleapis.com/mock-session/expired"}}
    result = archive._put(source, key, 3, digest(source), lambda: None, records, "previous")
    assert result["id"] == "previous" and len(mock.objects) == 1


def test_archive_publication_restart_privacy_and_retention(workspace):
    raw = seal_day(workspace.raw, START)
    convert(raw, workspace.dest, workspace.admit(workspace.dest), GB)
    roots = (raw, raw.with_name(raw.name + ".jforex-commitment"))
    arguments = workspace.dest, entry(workspace.dest, START), roots
    mock, drive, archive = setup_archive(workspace)
    pin = archive.reserve(*arguments, reservation_id=drive.allocate(), fresh_folder=True)
    archive.reservation = pin
    mock.owners_only = False
    with pytest.raises(RemoteError, match="owner-only"):
        archive.publish(*arguments)
    mock.owners_only = True
    mock.quota = 49 * GB
    with pytest.raises(StorageError):
        archive.publish(*arguments)
    mock.quota = 100 * GB
    mock.hook = lambda method, path, headers: Response(401, {}) if method == "PUT" else None
    with pytest.raises(AuthorizationExpired):
        archive.publish(*arguments)
    mock.hook = lambda method, path, headers: (
        Response(403, {}, {"error": {"errors": [{"reason": "dailyLimitExceeded"}]}})
        if method == "PUT" else None)
    with pytest.raises(QuotaExceeded):
        archive.publish(*arguments)
    mock.hook = lambda *_: None

    def crash_before_catalog(path, value):
        if path.name.endswith(".published.json"):
            raise OSError("simulated crash after remote publication")
        return write(path, value)

    write = archive._write
    archive._write = crash_before_catalog
    with pytest.raises(OSError, match="simulated crash"):
        archive.publish(*arguments)
    count = len(mock.objects)
    assert count and not list(workspace.state.glob("*.published.json"))
    archive = Archive(drive, workspace.state, workspace.admit(workspace.state), reservation=pin, wait=lambda _: None)
    result = archive.publish(*arguments)
    assert len(mock.objects) == count and result["backup_verified"] is False
    with pytest.raises(PermissionError):
        archive.delete_source(raw)
    assert raw.is_dir()

    backup = SimpleNamespace(failure_domain="synthetic-offline", restore=lambda _: [b"x"])
    assert archive.publish(*arguments, backup=backup)["backup_status"] == "BACKUP_NOT_ESTABLISHED"
    with pytest.raises(PermissionError):
        archive.delete_source(raw)
    assert root_files_present(raw, roots[1])


def root_files_present(raw, commitment):
    return len(list(raw.glob("*.receipt"))) == len(list(commitment.glob("*.committed"))) == 24


@pytest.mark.parametrize("keep", [3, 7, 14])
@pytest.mark.parametrize("outage", [0, 7, 14])
def test_synthetic_lifecycle(workspace, keep, outage):
    from scripts.low_storage.offline_stage import restored_digest, stage_gzip

    mock, drive, archive = setup_archive(workspace)
    policy = workspace.admit(workspace.dest)
    journal, pending, verified = {}, {}, set()

    def offline(*args):
        raise ConnectionError

    def publish(day):
        source, packed, original, key = pending[day]
        record = archive._put(packed, key, packed.stat().st_size, key, lambda: None,
                              journal, f"fixture-{day}")
        with drive.replay_cache(record, policy, maximum=GB) as restored:
            assert digest(restored) == key
            assert restored_digest(restored) == original == digest(source)
        verified.add(day)
        del pending[day]

    # Model complete UTC days. Eligibility is a hypothetical age + evidence
    # filter only, never authorization to evict or a substitute for custody.
    def candidates(now, online, independent):
        if not online:
            return set()
        return {day for day in verified & independent if now - day >= keep}

    total = keep + outage
    backups = set()
    for day in range(total):
        source = workspace.raw / f"{day}.csv"
        source.write_bytes(f"{day},1930.01,1930.09\n".encode() * 256)
        original = digest(source)
        backup = workspace.state / f"{day}.copy"
        backup.write_bytes(source.read_bytes())
        assert digest(backup) == original
        backups.add(day)
        packed = workspace.dest / f"{day}.gz"
        key = stage_gzip(source, packed, original)
        assert packed.stat().st_size < source.stat().st_size
        pending[day] = source, packed, original, key
        if day < keep:
            publish(day)
        else:
            mock.hook = offline
            with pytest.raises(Retryable):
                publish(day)
            assert not candidates(day + 1, False, backups)
            assert len(pending) == day + 1 - keep

    assert len(mock.objects) == keep
    mock.hook = lambda *_: None
    assert not candidates(total, True, backups) & pending.keys()
    for day in sorted(pending):
        publish(day)
    assert not candidates(total, True, set())
    assert candidates(total, True, backups) == set(range(outage + 1))
    assert len(mock.objects) == total == len(verified)
    assert {p.name for p in workspace.cache.iterdir()} <= {".capture.lock"}
    for day in range(total):
        assert restored_digest(workspace.dest / f"{day}.gz") == digest(workspace.raw / f"{day}.csv")


def test_stage_rejects_bad_manifest_and_overwrite(workspace):
    from scripts.low_storage.offline_stage import stage_gzip

    source, target = workspace.raw / "input", workspace.dest / "copy.gz"
    source.write_bytes(b"fixture")
    with pytest.raises(ValueError, match="integrity"):
        stage_gzip(source, target, "0" * 64)
    with pytest.raises(FileExistsError):
        stage_gzip(source, target, digest(source))
    assert source.read_bytes() == b"fixture"


def test_cache_accounting(workspace):
    from scripts.low_storage.drive import cache_bytes

    for i in range(100):
        (workspace.cache / str(i)).write_bytes(bytes(i))
    assert cache_bytes(workspace.cache) == 4950
    (workspace.cache / "directory").mkdir()
    with pytest.raises(RemoteError, match="regular"):
        cache_bytes(workspace.cache)


def test_corrupt_restore_never_reaches_verification(workspace):
    mock, drive, archive = setup_archive(workspace)
    source = workspace.raw / "original"
    source.write_bytes(b"synthetic closed file")
    key = digest(source)
    record = archive._put(source, key, source.stat().st_size, key, lambda: None, {}, "fixture-bad")
    mock.read_corruption = True
    with pytest.raises(RemoteError):
        with drive.replay_cache(record, workspace.admit(workspace.dest), maximum=GB):
            pytest.fail("Corrupt data reached eligibility check")
    assert digest(source) == key
    assert not (workspace.cache / key).exists()
