"""Track C — Google Drive archive, against an independent deterministic Drive double only."""
import hashlib
import time
import json
from pathlib import Path
import shutil
from types import SimpleNamespace

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

import lsiqa
from lsiqa import GB, Probe
from iqa_drive import Crash, IQADrive

from scripts.low_storage import archive as archive_mod
from scripts.low_storage import drive as drive_mod
from scripts.low_storage.archive import Archive, BackupTrust
from scripts.low_storage.drive import (AuthorizationExpired, Drive, DriveConfig, QuotaExceeded, RemoteError,
                                       Retryable)
from scripts.low_storage.partition import convert
from scripts.low_storage.storage import Admission, StorageError, canonical, drive_sha

pytestmark = pytest.mark.skipif(not shutil.which("javac"), reason="JDK required")
DAY = "2020-01-15"
SIGNER = Ed25519PrivateKey.from_private_bytes(b"i" * 32)
TRUST = BackupTrust("arn:aws:s3:::iqa-vault", "123456789012", "aws-s3", SIGNER.public_key().public_bytes_raw())
ANCHOR = "reservation"


def sha(data):
    return hashlib.sha256(data).hexdigest()


@pytest.fixture(autouse=True)
def small_chunks(monkeypatch):
    monkeypatch.setattr(drive_mod, "CHUNK", 4096)
    monkeypatch.setattr(archive_mod, "CHUNK", 4096)


@pytest.fixture(scope="module")
def custody(tmp_path_factory):
    base = tmp_path_factory.mktemp("custody")
    for name in ("sys", "root", "cache", "out"):
        (base / name).mkdir()
    ticks = lsiqa.adversarial_day(DAY) + [(lsiqa.ms(f"{DAY}T07:00:00+00:00") + i, 1930 + i / 997, 1930.6 + i / 991,
                                           1.0, 2.0) for i in range(600)]
    lsiqa.run_bounded(base / "root", "day", DAY, base / "sys", base / "cache", 10**8, 10**7, 10**6, ticks)
    raw = base / "root" / "day"
    admission = Admission(base / "sys", base / "out", base / "cache", 10**9, 10**8, Probe({base: ("v", 500 * GB)}))
    convert(raw, base / "out", admission, 10**8)
    manifest = base / "out" / f"{DAY}.json"
    entry = {"path": manifest.name, "sha256": sha(manifest.read_bytes())}
    roots = (raw, raw.with_name(raw.name + ".jforex-commitment"))
    snapshot = {p: p.read_bytes() for r in roots for p in r.rglob("*") if p.is_file() and p.name != ".capture.lock"}
    return SimpleNamespace(base=base, out=base / "out", entry=entry, roots=roots, snapshot=snapshot)


def make(custody, tmp_path, drive=None, token=lambda: "tok", name="state"):
    state = tmp_path / name
    state.mkdir(exist_ok=True)
    drive = drive or IQADrive()
    client = Drive(DriveConfig(IQADrive.FOLDER, token), drive)
    admission = Admission(tmp_path, state, tmp_path, 10**9, 10**9, Probe({tmp_path: ("v", 500 * GB)}))
    waits = []
    archive = Archive(client, state, admission, backup_trust=TRUST, wait=waits.append)
    if ANCHOR not in drive.files:
        # Seed an independently constructed reservation before injecting publication faults.
        manifest = json.loads((custody.out / custody.entry["path"]).read_bytes())
        window = sha(canonical([manifest[name] for name in ("feed", "instrument", "day")]))
        key = sha(canonical([window, "reservation"]))
        roles = ["custody/" + item["path"] for item in manifest["custody"]]
        roles += ["partition/" + name for name in (manifest["partition"]["path"], custody.entry["path"])]
        data = canonical({"window": window, "folder": IQADrive.FOLDER, "scope": custody.entry,
                          "ids": {role: f"reserved{i:06d}" for i, role in enumerate(roles + ["publication"])}})
        drive.put_object(ANCHOR, key, data)
    item = drive.files[ANCHOR]
    archive.reservation = {"id": ANCHOR, "key": item["meta"]["name"], "sha256": sha(item["data"]),
                           "bytes": len(item["data"]), "version": str(item["version"])}
    return drive, client, archive, waits


def publish(archive, custody, **kw):
    return archive.publish(custody.out, custody.entry, custody.roots, **kw)


def assert_consistent(drive, archive, custody, result):
    """Independent post-conditions of a verified publication."""
    state = archive.state
    catalog = json.loads(next(state.glob("*.published.json")).read_bytes())
    assert catalog == result and catalog["local_eviction_enabled"] is False
    manifest_bytes = next(state.glob("*.archive.json")).read_bytes()
    record = catalog["manifest"]
    assert drive.files[record["id"]]["data"] == manifest_bytes and record["sha256"] == sha(manifest_bytes)
    manifest = json.loads(manifest_bytes)
    keys = set()
    for role, obj in manifest["objects"].items():
        remote = drive.files[obj["id"]]
        assert sha(remote["data"]) == obj["sha256"] and str(remote["version"]) == obj["version"]
        assert len(drive.objects_for(obj["key"])) == 1, role
        keys.add(obj["key"])
    assert len(drive.objects_for(record["key"])) == 1
    assert len(drive.files) == len(keys) + 2                 # no orphan duplicates
    assert "DELETE" not in drive.methods()
    for path, data in custody.snapshot.items():
        assert path.read_bytes() == data                      # custody untouched


# ---------------------------------------------------------------- happy path and identity

def test_publication_verifies_every_object(custody, tmp_path):
    drive, client, archive, _ = make(custody, tmp_path)
    result = publish(archive, custody)
    assert result["backup_verified"] is False
    assert_consistent(drive, archive, custody, result)
    # every data object was fully read back (ranged media GETs cover all bytes)
    media = [c for c in drive.calls if c[3].get("alt") == "media"]
    assert media
    roles = json.loads(next(archive.state.glob("*.archive.json")).read_bytes())["objects"]
    assert set(roles) >= {f"partition/{DAY}.parquet", f"partition/{DAY}.json"}
    assert any(r.startswith("custody/day/") for r in roles)
    assert any(r.startswith("custody/day.jforex-commitment/") for r in roles)
    # second publication is a no-op on the remote side
    before = dict(drive.files)
    again = publish(archive, custody)
    assert again == result and drive.files.keys() == before.keys()
    assert all(drive.files[k]["version"] == before[k]["version"] for k in before)


def test_partial_server_acceptance_resumes_at_confirmed_offset(custody, tmp_path):
    drive = IQADrive()
    drive.accept = 1000                     # server persists fewer bytes than sent
    drive, client, archive, _ = make(custody, tmp_path, drive)
    result = publish(archive, custody)
    assert_consistent(drive, archive, custody, result)
    starts = [int(c[2]["Content-Range"].split()[1].split("-")[0]) for c in drive.calls
              if c[0] == "PUT" and not c[2]["Content-Range"].startswith("bytes */")]
    assert 1000 in starts and 2000 in starts


# ---------------------------------------------------------------- crash sweeps

def clean_call_count(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path, name="probe")
    publish(archive, custody)
    return len(drive.calls)


def sweep_points(total):
    """Every call of the first object and of the final manifest phase, plus a fixed stride."""
    head = range(1, min(total, 30) + 1)
    tail = range(max(1, total - 45), total + 1)
    middle = range(31, max(31, total - 45), 53)
    return sorted(set(head) | set(tail) | set(middle))


@pytest.mark.parametrize("action", ["crash", "crash-after", "lose", "timeout"])
def test_remote_fault_sweep_restart_is_exact(custody, tmp_path, action):
    total = clean_call_count(custody, tmp_path)
    failures = []
    for n in sweep_points(total):
        work = tmp_path / f"{action}-{n}"
        work.mkdir()
        drive, _, archive, _ = make(custody, work)
        drive.faults = {n: action}
        try:
            publish(archive, custody)
            if action in {"crash", "crash-after"}:
                failures.append((n, "no crash"))
        except (Crash, RemoteError, OSError):
            assert not list(archive.state.glob("*.published.json")) or action in {"lose", "timeout"}
        drive.faults = {}
        _, _, archive2, _ = make(custody, work, drive)
        result = publish(archive2, custody)
        try:
            assert_consistent(drive, archive2, custody, result)
        except AssertionError as error:
            failures.append((n, str(error)[:200]))
    assert not failures, failures


def test_local_write_crash_sweep(custody, tmp_path, monkeypatch):
    original = archive_mod.durable
    count = {"n": 0}

    def counting(path, data):
        count["n"] += 1
        return original(path, data)

    monkeypatch.setattr(archive_mod, "durable", counting)
    drive, _, archive, _ = make(custody, tmp_path, name="probe")
    publish(archive, custody)
    total = count["n"]
    for k in range(1, total + 1):
        work = tmp_path / f"local-{k}"
        work.mkdir()
        drive, _, archive, _ = make(custody, work)
        seen = {"n": 0}

        def crash(path, data, k=k):
            seen["n"] += 1
            if seen["n"] == k:
                raise Crash(f"local write {k}: {path.name}")
            return original(path, data)

        monkeypatch.setattr(archive_mod, "durable", crash)
        with pytest.raises(Crash):
            publish(archive, custody)
        assert not list(archive.state.glob("*.published.json"))
        monkeypatch.setattr(archive_mod, "durable", original)
        _, _, archive2, _ = make(custody, work, drive)
        assert_consistent(drive, archive2, custody, publish(archive2, custody))


def test_journal_loss_with_search_lag_reconciles_reserved_ids(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    drive.rule = lambda *args: "crash" if len(drive.files) > 1 else None
    with pytest.raises(Crash):
        publish(archive, custody)
    original = set(drive.files) - {ANCHOR}
    assert len(original) == 1
    drive.rule = None
    next(archive.state.glob("*.journal.json")).unlink()
    drive.search_lag = 10**6
    _, _, restarted, _ = make(custody, tmp_path, drive)
    result = publish(restarted, custody)
    assert original <= drive.files.keys()
    assert not drive.ids
    assert_consistent(drive, restarted, custody, result)


def test_reservation_is_immutable_after_lost_create_response(custody, tmp_path):
    drive, client, archive, _ = make(custody, tmp_path)
    drive.files.clear()
    drive.rule = lambda n, method, path, headers, params: (
        "lose" if method == "POST" and params.get("uploadType") == "multipart" and not drive.files else None
    )
    archive.reservation = None
    args = custody.out, custody.entry, custody.roots
    pin = archive.reserve(*args, reservation_id=ANCHOR, fresh_folder=True)
    assert set(drive.files) == {ANCHOR}
    drive.search_lag = 10**6
    with pytest.raises(RemoteError, match="already exists"):
        archive.reserve(*args, reservation_id=ANCHOR, fresh_folder=True)
    archive.reservation = pin
    assert_consistent(drive, archive, custody, publish(archive, custody))


def test_remote_reservation_tamper_stops_publication(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    drive.replace(ANCHOR, b"x" * archive.reservation["bytes"], bump=False)
    with pytest.raises(RemoteError, match="RECONCILIATION_REQUIRED"):
        publish(archive, custody)
    assert set(drive.files) == {ANCHOR}
    assert all(call[0] == "GET" for call in drive.calls)


def test_missing_reservation_stops_with_unindexed_publication(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    publish(archive, custody)
    for path in archive.state.glob("*.json"):
        path.unlink()
    drive.search_lag = 10**6
    before = set(drive.files)
    archive.reservation = None
    start = len(drive.calls)
    with pytest.raises(RemoteError, match="RECONCILIATION_REQUIRED"):
        publish(archive, custody)
    assert set(drive.files) == before
    assert all(call[0] == "GET" for call in drive.calls[start:])


def test_published_manifest_reconciles_after_catalog_and_journal_loss(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    result = publish(archive, custody)
    for path in archive.state.glob("*.json"):
        path.unlink()
    drive.search_lag = 10**6
    start = len(drive.calls)
    assert publish(archive, custody) == result
    assert all(call[0] == "GET" for call in drive.calls[start:])
    manifest = json.loads(drive.files[result["manifest"]["id"]]["data"])
    first = next(iter(manifest["objects"].values()))
    drive.files.pop(first["id"])
    for path in archive.state.glob("*.json"):
        path.unlink()
    with pytest.raises(RemoteError, match="disappeared"):
        publish(archive, custody)
    assert first["id"] not in drive.files
    assert not list(archive.state.glob("*.published.json"))


# ---------------------------------------------------------------- corruption, substitution, identity

def test_upload_success_with_corrupt_storage_never_publishes(custody, tmp_path):
    drive = IQADrive()
    drive.corrupt_store = True
    drive.sha_field = False                   # server provides no checksum: only full readback can catch it
    drive, _, archive, _ = make(custody, tmp_path, drive)
    with pytest.raises(RemoteError, match="readback"):
        publish(archive, custody)
    assert not list(archive.state.glob("*.published.json"))
    journal = json.loads(next(archive.state.glob("*.journal.json")).read_bytes())
    assert not any("version" in r for r in journal["objects"].values())


def test_corrupt_reads_refused(custody, tmp_path):
    drive = IQADrive()
    drive.corrupt_reads = True
    drive, _, archive, _ = make(custody, tmp_path, drive)
    with pytest.raises(RemoteError):
        publish(archive, custody)
    assert not list(archive.state.glob("*.published.json"))


def test_range_lie_refused(custody, tmp_path):
    drive = IQADrive()
    drive.range_lie = True
    drive, _, archive, _ = make(custody, tmp_path, drive)
    with pytest.raises(RemoteError, match="range"):
        publish(archive, custody)


@pytest.mark.parametrize("bump", [True, False])
def test_substituted_remote_object_detected_on_restart(custody, tmp_path, bump):
    drive, _, archive, _ = make(custody, tmp_path)
    result = publish(archive, custody)
    target = result["manifest"]["id"]
    drive.replace(target, drive.files[target]["data"][:-1] + b"X", bump=bump)
    with pytest.raises(RemoteError):
        publish(archive, custody)


@pytest.mark.parametrize("change", ["parents", "trashed", "appkey", "anyone", "size"])
def test_identity_changes_refused(custody, tmp_path, change):
    drive, _, archive, _ = make(custody, tmp_path)
    result = publish(archive, custody)
    fid = result["manifest"]["id"]
    meta = drive.files[fid]["meta"]
    if change == "parents":
        meta["parents"] = ["otherFolder"]
    elif change == "trashed":
        meta["trashed"] = True
    elif change == "appkey":
        meta["appProperties"] = {"archiveKey": "0" * 64}
    elif change == "anyone":
        drive.extra_permissions[fid] = [{"type": "anyone", "role": "reader"}]
    elif change == "size":
        drive.replace(fid, drive.files[fid]["data"] + b"\n", bump=False)
    with pytest.raises(RemoteError):
        publish(archive, custody)


def test_folder_permission_widened_refused_before_upload(custody, tmp_path):
    drive = IQADrive()
    drive.extra_permissions[IQADrive.FOLDER] = [{"type": "domain", "role": "reader"}]
    drive, _, archive, _ = make(custody, tmp_path, drive)
    with pytest.raises(RemoteError, match="owner-only"):
        publish(archive, custody)
    assert set(drive.files) == {ANCHOR} and not any(c[0] == "PUT" for c in drive.calls)


def test_preexisting_duplicate_key_refused(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    publish(archive, custody)
    key = next(iter(json.loads(next(archive.state.glob("*.archive.json")).read_bytes())["objects"].values()))["key"]
    drive.put_object("plantedTwin1", key, b"whatever")
    with pytest.raises(RemoteError, match="duplicate"):
        publish(archive, custody)


def test_planted_wrong_object_under_key_is_not_trusted(custody, tmp_path):
    """An object pre-planted under a future key is adopted by ID but must fail verification."""
    drive, _, probe_archive, _ = make(custody, tmp_path, name="probe")
    publish(probe_archive, custody)
    manifest = json.loads(next(probe_archive.state.glob("*.archive.json")).read_bytes())
    role, obj = sorted(manifest["objects"].items())[0]
    fresh = IQADrive()
    fresh.put_object("plantedObj01", obj["key"], b"\0" * obj["bytes"])
    fresh, _, archive, _ = make(custody, tmp_path, fresh)
    with pytest.raises(RemoteError):
        publish(archive, custody)
    assert not list(archive.state.glob("*.published.json"))


# ---------------------------------------------------------------- authorization, quota, retry

def test_expired_authorization_then_recovery(custody, tmp_path):
    tokens = {"value": "tok"}
    drive = IQADrive()
    drive, _, archive, _ = make(custody, tmp_path, drive, token=lambda: tokens["value"])
    drive.rule = lambda n, m, p, h, q: "401" if m == "PUT" and n > 30 else None
    with pytest.raises(AuthorizationExpired):
        publish(archive, custody)
    drive.rule = None
    tokens["value"] = ""
    with pytest.raises(AuthorizationExpired):
        publish(archive, custody)
    tokens["value"] = "tok2"
    assert_consistent(drive, archive, custody, publish(archive, custody))


def test_quota_exhaustion_and_reserve(custody, tmp_path):
    drive = IQADrive()
    drive.rule = lambda n, m, p, h, q: "quota" if m == "PUT" else None
    drive, _, archive, _ = make(custody, tmp_path, drive)
    with pytest.raises(QuotaExceeded):
        publish(archive, custody)
    drive.rule = None
    drive.limit = 50 * GB + 10
    with pytest.raises(StorageError):
        publish(archive, custody)
    assert not any(c[0] == "PUT" and c[1].endswith("files") for c in drive.calls[-5:])
    drive.limit = 200 * GB
    assert_consistent(drive, archive, custody, publish(archive, custody))


def test_unlimited_quota_report_fails_closed(custody, tmp_path):
    drive = IQADrive()
    drive.unlimited = True
    drive, _, archive, _ = make(custody, tmp_path, drive)
    with pytest.raises(KeyError):
        publish(archive, custody)
    assert set(drive.files) == {ANCHOR}


def test_bounded_retry_with_backoff(custody, tmp_path):
    drive = IQADrive()
    seen = {"n": 0}

    def flaky(n, method, path, headers, params):
        if method == "PUT" and seen["n"] < 2:
            seen["n"] += 1
            return "429"
        return None

    drive.rule = flaky
    drive, _, archive, waits = make(custody, tmp_path, drive)
    publish(archive, custody)
    assert waits[:2] == [1, 2]
    drive2 = IQADrive()
    drive2.rule = lambda n, m, p, h, q: "429" if m == "PUT" else None
    (tmp_path / "x").mkdir()
    drive2, _, archive2, waits2 = make(custody, tmp_path / "x", drive2)
    with pytest.raises(Retryable):
        publish(archive2, custody)
    assert waits2 == [1, 2]


def test_exclusive_writer_lock(custody, tmp_path):
    drive, client, archive, _ = make(custody, tmp_path)
    errors = []

    def contender(n, method, path, headers, params):
        if n == 5:
            other = Archive(client, archive.state, archive.admission, reservation=archive.reservation,
                            wait=lambda _: None)
            try:
                publish(other, custody)
            except Exception as error:      # noqa: BLE001 - recording the refusal type
                errors.append(type(error).__name__ + ":" + str(error))
        return None

    drive.rule = contender
    publish(archive, custody)
    assert errors and "lock" in errors[0].lower(), errors


# ---------------------------------------------------------------- backup independence and deletion

def receipt_for(drive, **changes):
    # The verifier's synthetic restore reads separate byte copies and hashes them
    # independently of the publication manifest.
    restored = {fid: {"bytes": len(data), "sha256": sha(data)}
                for fid, data in {key: bytes(item["data"]) for key, item in drive.files.items()
                                  if key != ANCHOR}.items()}
    now = int(time.time())
    receipt = {"schema": 2, "source_provider": "google-drive", "restored_at": now, "expires_at": now + 900, "destination_id": TRUST.destination_id, "account_id": TRUST.account_id,
               "failure_domain": TRUST.failure_domain, "provenance_ref": "qa-vault-custody-record",
               "restore_run_id": "synthetic-restore-1", "source_account_id": "iqa-primary-account",
               "source_destination_id": IQADrive.FOLDER, "primary_access_disabled": True,
               "restored": restored, **changes}
    return {"receipt": receipt, "ed25519": SIGNER.sign(canonical(receipt)).hex()}


def test_failed_or_wrong_restore_never_marks_backup(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    publish(archive, custody)
    good = receipt_for(drive)["receipt"]["restored"]
    first = next(iter(good))
    for bad in ({}, {**good, first: {**good[first], "bytes": good[first]["bytes"] + 1}},
                {**good, first: {**good[first], "bytes": good[first]["bytes"] - 1}},
                {**good, first: {**good[first], "sha256": "0" * 64}}):
        result = publish(archive, custody, backup=receipt_for(drive, restored=bad))
        assert result["backup_status"] == "BACKUP_NOT_ESTABLISHED"
        assert result["backup_verified"] is False


@pytest.mark.parametrize("label", [None, "Google-Drive", "google drive", "gdrive-second-folder", "otherFolderId",
                                   "same-account-copy"])
def test_backup_independence_is_only_a_label(custody, tmp_path, label):
    drive, client, archive, _ = make(custody, tmp_path)
    same_account = SimpleNamespace(failure_domain=label, restore=lambda record: client.blocks(record))
    result = publish(archive, custody, backup=same_account)
    assert result["backup_status"] == "BACKUP_NOT_ESTABLISHED"


def test_source_deletion_never_authorized(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    publish(archive, custody)
    result = publish(archive, custody, backup=receipt_for(drive))
    assert result["backup_verified"] is True and result["local_eviction_enabled"] is False
    assert result["backup_provenance"]["destination_id"] == TRUST.destination_id
    for target in (custody.roots[0], custody.out / f"{DAY}.parquet", None):
        with pytest.raises(PermissionError):
            archive.delete_source(target)
    assert "DELETE" not in drive.methods()
    assert all(p.read_bytes() == d for p, d in custody.snapshot.items())


def test_static_deletion_surface():
    """Every deletion primitive in the candidate modules, enumerated for review."""
    import re
    root = lsiqa.CANDIDATE / "scripts" / "low_storage"
    found = {}
    for path in sorted(root.glob("*.py")):
        if path.name.startswith("test_") or path.name == "mock_drive.py":
            continue
        for i, line in enumerate(path.read_text().splitlines(), 1):
            if re.search(r"\.unlink\(|rmtree|os\.remove|\"DELETE\"|'DELETE'|\.rmdir\(", line):
                found[f"{path.name}:{i}"] = line.strip()
    expected_targets = ("temporary.unlink", "partial.unlink", "path.unlink()", "part.unlink")
    assert all(any(t in v for t in expected_targets) for v in found.values()), found
    assert not any("DELETE" in v for v in found.values())


# ---------------------------------------------------------------- download and restore

def published_record(custody, tmp_path):
    drive, client, archive, _ = make(custody, tmp_path)
    result = publish(archive, custody)
    manifest = json.loads(next(archive.state.glob("*.archive.json")).read_bytes())
    record = manifest["objects"][f"partition/{DAY}.parquet"]
    cache = tmp_path / "cache"
    cache.mkdir()
    admission = Admission(tmp_path, tmp_path / "state", cache, 10**9, 10**8, Probe({tmp_path: ("v", 500 * GB)}))
    return drive, client, record, admission


def test_interrupted_download_resumes_and_verifies(custody, tmp_path):
    drive, client, record, admission = published_record(custody, tmp_path)
    assert record["bytes"] > 3 * 4096
    target = admission.cache / record["sha256"]
    seen = {"n": 0}

    def cut(n, method, path, headers, params):
        if params.get("alt") == "media":
            seen["n"] += 1
            if seen["n"] == 3:
                return "timeout"
        return None

    drive.rule = cut
    with pytest.raises(Retryable):
        client.download(record, target, admission, maximum=10**8)
    partial = next(admission.cache.glob(".*.part"))
    assert partial.stat().st_size == 2 * 4096 and not target.exists()
    drive.rule = None
    first = len(drive.calls)
    client.download(record, target, admission, maximum=10**8)
    ranges = [c[2]["Range"] for c in drive.calls[first:] if c[3].get("alt") == "media"]
    assert ranges[0] == f"bytes={2 * 4096}-{3 * 4096 - 1}"
    assert sha(target.read_bytes()) == record["sha256"] and not list(admission.cache.glob(".*.part"))


def test_corrupt_partial_is_discarded_not_promoted(custody, tmp_path):
    drive, client, record, admission = published_record(custody, tmp_path)
    target = admission.cache / record["sha256"]
    partial = target.with_name(f".{target.name}.{record['id']}.{record['version']}.part")
    partial.write_bytes(b"\xff" * 4096)
    with pytest.raises(RemoteError, match="checksum"):
        client.download(record, target, admission, maximum=10**8)
    assert not target.exists() and not partial.exists()
    client.download(record, target, admission, maximum=10**8)
    assert sha(target.read_bytes()) == record["sha256"]


def test_download_refuses_without_cache_capacity(custody, tmp_path):
    drive, client, record, admission = published_record(custody, tmp_path)
    tight = Admission(admission.system, admission.staging, admission.cache, 10**9, record["bytes"] - 1,
                      admission.probe)
    before = len(drive.calls)
    with pytest.raises(StorageError):
        client.download(record, admission.cache / record["sha256"], tight, maximum=10**8)
    assert not any(c[3].get("alt") == "media" for c in drive.calls[before:])


def test_download_detects_version_change_and_unpinned(custody, tmp_path):
    drive, client, record, admission = published_record(custody, tmp_path)
    drive.replace(record["id"], drive.files[record["id"]]["data"])     # same bytes, new version
    with pytest.raises(RemoteError):
        client.download(record, admission.cache / record["sha256"], admission, maximum=10**8)
    with pytest.raises(RemoteError):
        client.download({**record, "version": None}, admission.cache / record["sha256"], admission, maximum=10**8)


def test_replay_cache_releases_only_own_copy(custody, tmp_path):
    drive, client, record, admission = published_record(custody, tmp_path)
    with client.replay_cache(record, admission, maximum=10**8) as path:
        assert sha(path.read_bytes()) == record["sha256"]
    assert not path.exists()
    client.download(record, admission.cache / record["sha256"], admission, maximum=10**8)
    with client.replay_cache(record, admission, maximum=10**8) as path:
        pass
    assert path.exists()                       # pre-existing copy is not released


@pytest.mark.parametrize("field,value", [("provenance_ref", ""), ("failure_domain", "Google-Drive"),
                                          ("destination_id", IQADrive.FOLDER)])
def test_backup_labels_that_are_refused(custody, tmp_path, field, value):
    drive, _, archive, _ = make(custody, tmp_path)
    publish(archive, custody)
    if field != "provenance_ref":
        trust = {"destination_id": TRUST.destination_id, "account_id": TRUST.account_id,
                 "failure_domain": TRUST.failure_domain, field: value}
        archive.backup_trust = BackupTrust(**trust, public_key=TRUST.public_key)
    assert publish(archive, custody, backup=receipt_for(drive, **{field: value}))["backup_verified"] is False


def test_authenticated_same_account_and_unauthenticated_evidence_refused(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    publish(archive, custody)
    archive.backup_trust = BackupTrust(TRUST.destination_id, "iqa-primary-account", TRUST.failure_domain, TRUST.public_key)
    backup = receipt_for(drive, account_id="iqa-primary-account")
    assert publish(archive, custody, backup=backup)["backup_status"] == "BACKUP_NOT_ESTABLISHED"
    archive.backup_trust = TRUST
    backup = receipt_for(drive)
    backup["ed25519"] = "0" * 128
    assert publish(archive, custody, backup=backup)["backup_status"] == "BACKUP_NOT_ESTABLISHED"


def test_publication_without_backup_is_not_marked_backed_up(custody, tmp_path):
    drive, _, archive, _ = make(custody, tmp_path)
    result = publish(archive, custody)
    assert result["backup_verified"] is False and result["backup_status"] == "BACKUP_NOT_ESTABLISHED"


def test_competing_object_appearing_during_upload_refused(custody, tmp_path):
    """C13: a different object under the same key that appears after the first lookup blocks publication."""
    drive, _, archive, _ = make(custody, tmp_path)
    drive.search_lag = 50                       # our fresh upload is not yet searchable
    planted = {}

    def plant(n, method, path, headers, params):
        if params.get("alt") == "media" and not path.endswith("/" + ANCHOR) and not planted:
            key = next(f for fid, f in drive.files.items() if fid != ANCHOR)["meta"]["appProperties"]["archiveKey"]
            drive.put_object("competitor01", key, b"other writer")
            drive.files["competitor01"]["t"] = -10**6      # already indexed
            planted["key"] = key
        return None

    drive.rule = plant
    with pytest.raises(RemoteError, match="conflicts|duplicate"):
        publish(archive, custody)
    assert planted and not list(archive.state.glob("*.published.json"))
