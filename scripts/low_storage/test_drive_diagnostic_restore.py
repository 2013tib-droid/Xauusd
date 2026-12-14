"""Restore sintetis `drive_diagnostic restore` (handoff v1.45 §10.4).

Restore membaca jendela sintetis yang sudah dipublikasikan ke direktori BARU, tanpa
mutasi Drive, lalu menghitung ulang SHA-256 dari berkas hasil restore. Tes negatif
memastikan tidak ada overwrite, tidak ada target di dalam folder privat, tidak ada
restore sebelum publikasi, dan isi remote yang berubah ditolak.
"""
import hashlib
import os

import pytest

from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage.drive import RemoteError
from scripts.low_storage.test_drive_diagnostic import installation, provision  # noqa: F401

GRANT = diagnostic.RESTORE_GRANT
TOTAL = diagnostic.FIXTURE_BYTES + 1


def published(run):
    provision(run)
    assert run("upload", grant=diagnostic.WRITE_GRANTS["upload"]) == "SYNTHETIC_SHA256_VERIFIED"


def new_target(store):
    return store.root.parent / f"{store.root.name}-restore"


def test_restore_verifies_every_byte_without_drive_mutation(installation):
    store, api, run = installation
    published(run)
    target = new_target(store)
    before = list(api.mutations)
    result = run("restore", grant=GRANT, target=str(target))
    assert result.startswith("RESTORE_SHA256_VERIFIED files=4 bytes=")
    assert api.mutations == before
    restored = {p.name: p for p in target.iterdir() if p.name != ".capture.lock"}
    for role in ("empty", "one-byte", "multi-chunk"):
        local = (store.root / f"fixture-{role}.bin").read_bytes()
        digest = hashlib.sha256(local).hexdigest()
        assert restored[digest].read_bytes() == local
    assert len(restored) == 4
    assert int(result.rsplit("=", 1)[1]) > TOTAL


def test_restore_refuses_existing_target_and_leaves_it_untouched(installation):
    store, _, run = installation
    published(run)
    target = new_target(store)
    target.mkdir()
    (target / "owner.txt").write_bytes(b"keep")
    with pytest.raises(RemoteError, match="new absolute directory"):
        run("restore", grant=GRANT, target=str(target))
    assert [p.name for p in target.iterdir()] == ["owner.txt"]
    assert (target / "owner.txt").read_bytes() == b"keep"


def test_restore_refuses_target_inside_private_store(installation):
    store, _, run = installation
    published(run)
    target = store.root / "restore"
    with pytest.raises(RemoteError, match="outside the private store"):
        run("restore", grant=GRANT, target=str(target))
    assert not target.exists()


def test_restore_refuses_relative_target(installation):
    _, _, run = installation
    published(run)
    with pytest.raises(RemoteError, match="new absolute directory"):
        run("restore", grant=GRANT, target="restore-relative")


def test_restore_requires_grant_and_target(installation):
    store, _, run = installation
    published(run)
    for kwargs in ({"target": str(new_target(store))}, {"grant": GRANT},
                   {"grant": diagnostic.WRITE_GRANTS["upload"], "target": str(new_target(store))}):
        with pytest.raises(RemoteError, match="Separate explicit authorization"):
            run("restore", **kwargs)
    assert not new_target(store).exists()


def test_restore_before_publication_is_refused(installation):
    store, _, run = installation
    provision(run)
    with pytest.raises(RemoteError, match="Nothing published"):
        run("restore", grant=GRANT, target=str(new_target(store)))
    assert not new_target(store).exists()


def test_restore_refuses_changed_remote_content(installation):
    store, api, run = installation
    published(run)
    for file_id, (meta, payload) in list(api.objects.items()):
        if len(payload) == 1:
            api.objects[file_id] = (meta, b"Y")
    with pytest.raises(RemoteError):
        run("restore", grant=GRANT, target=str(new_target(store)))


def test_restore_refuses_changed_local_fixture(installation):
    store, _, run = installation
    published(run)
    (store.root / "fixture-one-byte.bin").write_bytes(b"Z")
    with pytest.raises(RemoteError, match="does not match the local fixture"):
        run("restore", grant=GRANT, target=str(new_target(store)))
    assert not new_target(store).exists()


def test_restore_refuses_nested_private_target(installation):
    store, _, run = installation
    published(run)
    target = store.root / "nested" / "restore"
    target.parent.mkdir()
    with pytest.raises(RemoteError, match="outside the private store"):
        run("restore", grant=GRANT, target=str(target))
    assert not target.exists()


def test_restore_refuses_git_target(installation):
    store, _, run = installation
    published(run)
    target = new_target(store) / "restore"
    (target.parent / ".git").mkdir(parents=True)
    (target.parent / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
    with pytest.raises(ValueError, match="outside Git"):
        run("restore", grant=GRANT, target=str(target))
    assert not target.exists()


@pytest.mark.parametrize("field", ["id", "version"])
def test_restore_rejects_inconsistent_record_before_creation(installation, field):
    store, _, run = installation
    published(run)
    record = next(iter(store.saved["journal"]["objects"].values()))
    record[field] = "invalid"
    target = new_target(store)
    with pytest.raises(RemoteError, match="custody record"):
        run("restore", grant=GRANT, target=str(target))
    assert not target.exists()


def test_restore_checks_empty_object_on_drive(installation):
    store, api, run = installation
    published(run)
    del api.objects[store.saved["plan"]["ids"]["empty"]]
    with pytest.raises(RemoteError):
        run("restore", grant=GRANT, target=str(new_target(store)))


# ------------------------------------------------- C1-11 (MAS-A 20261215): no partial target


def fixture_sha(store, role):
    return hashlib.sha256((store.root / f"fixture-{role}.bin").read_bytes()).hexdigest()


def staging_of(target):
    return target.with_name(f"{target.name}.{diagnostic.RESTORE_INCOMPLETE}")


def test_successful_restore_appears_only_under_the_target_name(installation):
    store, _, run = installation
    published(run)
    target = new_target(store)
    assert run("restore", grant=GRANT, target=str(target)).startswith("RESTORE_SHA256_VERIFIED files=4")
    assert not os.path.lexists(staging_of(target))
    names = {p.name for p in target.iterdir()} - {".capture.lock"}
    assert len(names) == 4 and {fixture_sha(store, r) for r in ("empty", "one-byte", "multi-chunk")} <= names


@pytest.mark.parametrize("failure", ["content", "version", "timeout"])
def test_failed_restore_never_creates_the_target(installation, monkeypatch, failure):
    """C1-11: a restore that stops early leaves no target, only the directory named incomplete."""
    store, api, run = installation
    published(run)
    multi = next(fid for fid, (_, payload) in api.objects.items() if len(payload) == diagnostic.FIXTURE_BYTES)
    meta, payload = api.objects[multi]
    if failure == "content":
        api.objects[multi] = (meta, b"Y" + payload[1:])
    elif failure == "version":
        api.objects[multi] = ({**meta, "version": str(int(meta["version"]) + 1)}, payload)
    else:
        original = type(api).__call__

        def timeout(self, method, url, **kwargs):
            if (kwargs.get("params") or {}).get("alt") == "media" and url.endswith(multi):
                raise TimeoutError("synthetic media timeout")
            return original(self, method, url, **kwargs)

        monkeypatch.setattr(type(api), "__call__", timeout)
    target = new_target(store)
    with pytest.raises(RemoteError):
        run("restore", grant=GRANT, target=str(target))
    assert not os.path.lexists(target)
    staging = staging_of(target)
    assert staging.is_dir() and not (staging / fixture_sha(store, "multi-chunk")).exists()
    # The leftover is never reused or cleaned up silently: the same name stays refused.
    with pytest.raises(RemoteError, match="incomplete restore"):
        run("restore", grant=GRANT, target=str(target))
    assert not os.path.lexists(target)


def test_files_are_written_only_into_the_incomplete_directory(installation, monkeypatch):
    store, _, run = installation
    published(run)
    target = new_target(store)
    seen = []
    original = diagnostic.Drive.download

    def watch(self, record, path, admission, *, maximum):
        seen.append((path.parent == staging_of(target), os.path.lexists(target)))
        return original(self, record, path, admission, maximum=maximum)

    monkeypatch.setattr(diagnostic.Drive, "download", watch)
    run("restore", grant=GRANT, target=str(target))
    assert seen and all(seen_staging and not exists for seen_staging, exists in seen)


@pytest.mark.parametrize("content", [b"keep", None])
def test_target_appearing_during_restore_is_not_replaced(installation, monkeypatch, content):
    """POSIX rename would silently replace an empty directory; the restore refuses instead."""
    store, _, run = installation
    published(run)
    target = new_target(store)
    original = diagnostic.Drive.download

    def intruder(self, record, path, admission, *, maximum):
        result = original(self, record, path, admission, maximum=maximum)
        if not target.exists():
            target.mkdir()
            if content is not None:
                (target / "owner.txt").write_bytes(content)
        return result

    monkeypatch.setattr(diagnostic.Drive, "download", intruder)
    with pytest.raises(RemoteError, match="new absolute directory"):
        run("restore", grant=GRANT, target=str(target))
    assert [p.name for p in target.iterdir()] == (["owner.txt"] if content is not None else [])
