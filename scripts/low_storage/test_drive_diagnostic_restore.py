"""Restore sintetis `drive_diagnostic restore` (handoff v1.45 §10.4).

Restore membaca jendela sintetis yang sudah dipublikasikan ke direktori BARU, tanpa
mutasi Drive, lalu menghitung ulang SHA-256 dari berkas hasil restore. Tes negatif
memastikan tidak ada overwrite, tidak ada target di dalam folder privat, tidak ada
restore sebelum publikasi, dan isi remote yang berubah ditolak.
"""
import hashlib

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
