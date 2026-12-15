"""Finalization Sprint C (15 Des 2026): jangkar settle OA-NAT-03 dan durabilitas direktori.

Dua hal yang dikunci di sini, semuanya dengan server tiruan dan fixture sintetis:

1. **R-MAS-A-1 ditutup.** Versi pertama yang terlihat saat settle (`settle_base`) dipersist ke
   jurnal sebelum baca berikutnya. Retry, timeout atau crash di tengah settle melanjutkan dari
   basis yang sama, sehingga izin satu langkah `v -> v+1` tidak bisa didapat dua kali
   (`v -> v+2` lintas run kini ditolak). Objek yang sudah teramati lalu hilang sebelum dipin
   tidak diunggah ulang. Jangkar yang rusak di jurnal ditolak fail-closed.
2. **fsync direktori (Linux/POSIX).** Restore diagnostik mem-flush direktori staging sebelum
   rename ke target; cache unduhan mem-flush direktori setelah `os.replace`; restore dan pin
   S3 `owner_backup` mem-flush entri direktorinya. Kegagalan flush (EIO) selalu dinaikkan,
   tidak pernah ditelan, dan tidak pernah meninggalkan target yang tampak sah.

Bukan bukti native: tidak ada Google Drive, S3, token, data owner atau Windows di sini.
"""
import errno
import os

import pytest

from scripts.low_storage import drive as drive_module
from scripts.low_storage import drive_diagnostic as diagnostic
from scripts.low_storage import owner_backup as backup_module
from scripts.low_storage import storage as storage_module
from scripts.low_storage.drive import (Drive, DriveConfig, RemoteError, Retryable, VersionChanged,
                                       valid_journal_version)
from scripts.low_storage.test_oa_nat_03_settle import FOLDER, Scripted, meta, unpinned
from scripts.low_storage.test_oa_nat_03_transfer_recovery import (  # noqa: F401
    WRITE, Lane, SimulatedCrash, key, lane, verify_published)
from scripts.low_storage.test_owner_backup import DEST, NAME, case, send  # noqa: F401

EIO = OSError(errno.EIO, "synthetic I/O error")


def drive_for(script):
    api = Scripted(script)
    return Drive(DriveConfig(FOLDER, lambda: "t"), api), api


# ------------------------------------------------------------------ R-MAS-A-1: unit


def test_anchor_is_persisted_before_the_first_pause():
    drive, api = drive_for([meta(1), meta(2)])
    events = []
    record = unpinned()

    def anchor(version):
        events.append(("anchor", version, api.reads))

    drive.settle(record, lambda _: events.append(("pause",)), anchor)
    assert events[0] == ("anchor", "1", 1)          # after exactly one read, before any pause
    assert sum(1 for e in events if e[0] == "anchor") == 1


def test_retry_after_step_cannot_buy_a_second_step():
    """Without the anchor a retry re-based on v2 accepted v3 (R-MAS-A-1). Now it is refused."""
    script = [meta(1), meta(2), TimeoutError("lost"), meta(3)]
    # Control: the pre-anchor behaviour (no persisted base) accepts the cumulative +2.
    drive, _ = drive_for(script)
    legacy = unpinned()
    with pytest.raises(Retryable):
        drive.settle(legacy, lambda _: None)
    assert drive.settle(legacy, lambda _: None)["version"] == "3"
    # With the anchor the same sequence fails closed.
    drive, _ = drive_for(script)
    record = unpinned()
    store = lambda version: record.__setitem__("settle_base", version)  # noqa: E731
    with pytest.raises(Retryable):
        drive.settle(record, lambda _: None, store)
    assert record["settle_base"] == "1"
    with pytest.raises(VersionChanged, match="persisted settle anchor"):
        drive.settle(record, lambda _: None, store)


@pytest.mark.parametrize("script, expected", [
    ([meta(1)], "1"),               # never stepped
    ([meta(2)], "2"),               # stepped before the crash or after it
    ([meta(1), meta(2)], "2"),      # steps during the resumed settle
])
def test_anchored_record_accepts_only_base_or_one_step(script, expected):
    drive, _ = drive_for(script)
    record = {**unpinned(), "settle_base": "1"}
    calls = []
    assert drive.settle(record, lambda _: None, calls.append)["version"] == expected
    assert calls == [] and record["settle_base"] == "1"   # an existing anchor is never moved


@pytest.mark.parametrize("script", [
    [meta(3)], [meta(0)], [meta(2), meta(3)], [meta(2), meta(1)], [meta(1), meta(3)],
], ids=["jump-across-runs", "below-base", "second-step", "flip-back", "jump"])
def test_anchored_record_refuses_any_other_movement(script):
    drive, _ = drive_for(script)
    with pytest.raises(VersionChanged):
        drive.settle({**unpinned(), "settle_base": "1"}, lambda _: None)


@pytest.mark.parametrize("bad", ["", " 1", "1 ", "-1", "x", "1.0", 1, None.__class__, "١"])
def test_malformed_anchor_is_refused_before_any_request(bad):
    drive, api = drive_for([meta(1)])
    record = {**unpinned(), "settle_base": bad}
    assert not valid_journal_version(record)
    with pytest.raises(RemoteError, match="settle anchor"):
        drive.settle(record, lambda _: None)
    assert api.calls == []


def test_valid_anchor_and_pin_pass_journal_validation():
    assert valid_journal_version({"settle_base": "1"})
    assert valid_journal_version({"settle_base": "1", "version": "2"})
    assert not valid_journal_version({"settle_base": "1", "version": "02x"})


# ------------------------------------------------------------------ R-MAS-A-1: lanes


def crash_after_anchor(monkeypatch, role_filter=None):
    """Stop the process right after the anchor is journaled (one time only)."""
    original = drive_module.Drive.settle
    fired = {"done": False}

    def settle(self, record, wait, anchor=None):
        def persisted_then_crash(version):
            anchor(version)
            if not fired["done"] and (role_filter is None or role_filter(record)):
                fired["done"] = True
                raise SimulatedCrash(9)
        return original(self, record, wait, persisted_then_crash if anchor else None)

    monkeypatch.setattr(drive_module.Drive, "settle", settle)
    return fired


def bump(lane, role, times=1):
    for file_id, (meta_, payload) in list(lane.api.objects.items()):
        if lane.api.role(file_id) == role:
            lane.api.objects[file_id] = ({**meta_, "version": str(int(meta_["version"]) + times)}, payload)
            return
    raise AssertionError(role)


def is_role(role):
    return lambda record: record.get("key") == key(role)


def is_reservation(record):
    return record.get("key") not in {key(r) for r in ("empty", "one-byte", "multi-chunk", "publication")}


def test_crash_after_anchor_then_single_step_publishes(lane, monkeypatch):
    fired = crash_after_anchor(monkeypatch, is_role("multi-chunk"))
    with pytest.raises(SimulatedCrash):
        lane.run("upload", grant=WRITE["upload"])
    assert fired["done"]
    record = lane.store.load()["journal"]["objects"][key("multi-chunk")]
    assert record["settle_base"] == "1" and "version" not in record   # anchor is durable, no pin
    bump(lane, "multi-chunk")                                          # the native H1 step
    assert lane.run("resume", grant=WRITE["resume"]) == "SYNTHETIC_SHA256_VERIFIED"
    verify_published(lane)
    pinned = lane.store.load()["journal"]["objects"][key("multi-chunk")]
    assert (pinned["settle_base"], pinned["version"]) == ("1", "2")
    assert lane.api.begins["multi-chunk"] == 1 and lane.api.conflicts == 0


def test_crash_after_anchor_then_two_steps_fails_closed(lane, monkeypatch):
    crash_after_anchor(monkeypatch, is_role("multi-chunk"))
    with pytest.raises(SimulatedCrash):
        lane.run("upload", grant=WRITE["upload"])
    bump(lane, "multi-chunk", times=2)
    with pytest.raises(VersionChanged, match="persisted settle anchor"):
        lane.run("resume", grant=WRITE["resume"])
    state = lane.store.load()
    assert not state.get("published")
    assert "version" not in state["journal"]["objects"][key("multi-chunk")]
    assert lane.window() != "PUBLISHED"


def test_anchored_object_that_disappears_is_never_uploaded_again(lane, monkeypatch):
    crash_after_anchor(monkeypatch, is_role("one-byte"))
    with pytest.raises(SimulatedCrash):
        lane.run("upload", grant=WRITE["upload"])
    begins = dict(lane.api.begins)
    for file_id in [f for f in lane.api.objects if lane.api.role(f) == "one-byte"]:
        del lane.api.objects[file_id]
    assert lane.classify()["roles"]["one-byte"] == "anchored-missing"
    assert lane.window() == "INCONSISTENT"
    with pytest.raises(RemoteError, match="observed object disappeared"):
        lane.run("resume", grant=WRITE["resume"])
    assert lane.api.begins == begins and not lane.store.load().get("published")


def test_pending_reservation_anchor_survives_a_crash(lane, monkeypatch):
    crash_after_anchor(monkeypatch, is_reservation)
    with pytest.raises(SimulatedCrash):
        lane.run("upload", grant=WRITE["upload"])
    state = lane.store.load()
    assert state["pending_reservation"]["settle_base"] == "1" and not state.get("reservation")
    bump(lane, "reservation", times=2)
    with pytest.raises(VersionChanged, match="persisted settle anchor"):
        lane.run("resume", grant=WRITE["resume"])
    assert not lane.store.load().get("reservation")


def test_pending_reservation_anchor_then_single_step_publishes(lane, monkeypatch):
    crash_after_anchor(monkeypatch, is_reservation)
    with pytest.raises(SimulatedCrash):
        lane.run("upload", grant=WRITE["upload"])
    bump(lane, "reservation")
    assert lane.run("resume", grant=WRITE["resume"]) == "SYNTHETIC_SHA256_VERIFIED"
    assert lane.store.load()["reservation"]["version"] == "2"
    verify_published(lane)


def test_corrupt_anchor_in_journal_is_refused(lane, monkeypatch):
    crash_after_anchor(monkeypatch, is_role("multi-chunk"))
    with pytest.raises(SimulatedCrash):
        lane.run("upload", grant=WRITE["upload"])
    state = lane.store.load()
    state["journal"]["objects"][key("multi-chunk")]["settle_base"] = "1 "
    lane.store.save(state)
    assert lane.classify()["roles"]["multi-chunk"] == "journal-conflict"
    with pytest.raises(RemoteError, match="journal version|settle anchor"):
        lane.run("resume", grant=WRITE["resume"])
    assert not lane.store.load().get("published")


# ------------------------------------------------------------------ durability (POSIX fsync)


def published_lane(lane):
    assert lane.run("upload", grant=WRITE["upload"]) == "SYNTHETIC_SHA256_VERIFIED"
    return lane.store.root.parent / "restore-target"


def test_restore_flushes_staging_before_rename_and_parent_after(lane, monkeypatch):
    target = published_lane(lane)
    calls = []
    real = diagnostic.sync_directory
    monkeypatch.setattr(diagnostic, "sync_directory", lambda p: (calls.append((str(p), os.path.isdir(target))),
                                                                   real(p))[1])
    result = lane.run("restore", grant=diagnostic.RESTORE_GRANT, target=str(target))
    assert result.startswith("RESTORE_SHA256_VERIFIED files=4")
    staging = f"{target}.{diagnostic.RESTORE_INCOMPLETE}"
    assert (staging, False) in calls and calls[-1] == (str(target.parent), True)
    assert calls.index((staging, False)) < len(calls) - 1


@pytest.mark.parametrize("which", ["staging", "cache-entry"])
def test_restore_flush_failure_is_raised_and_leaves_no_target(lane, monkeypatch, which):
    target = published_lane(lane)
    staging = target.with_name(f"{target.name}.{diagnostic.RESTORE_INCOMPLETE}")

    def failing(path):
        if (which == "staging" and str(path) == str(staging)) or which == "cache-entry":
            raise EIO
        storage_module.sync_directory(path)

    module = diagnostic if which == "staging" else drive_module
    monkeypatch.setattr(module, "sync_directory", failing)
    with pytest.raises(OSError) as raised:
        lane.run("restore", grant=diagnostic.RESTORE_GRANT, target=str(target))
    assert raised.value.errno == errno.EIO
    assert not os.path.lexists(target) and staging.is_dir()   # explicitly incomplete, nothing published


def test_cache_download_flushes_its_directory(lane, monkeypatch):
    target = published_lane(lane)
    flushed = []
    real = drive_module.sync_directory
    monkeypatch.setattr(drive_module, "sync_directory", lambda p: (flushed.append(str(p)), real(p))[1])
    lane.run("restore", grant=diagnostic.RESTORE_GRANT, target=str(target))
    staging = f"{target}.{diagnostic.RESTORE_INCOMPLETE}"
    assert flushed and set(flushed) == {staging}          # one flush per non-empty downloaded object


def test_durable_write_propagates_fsync_and_directory_errors(tmp_path, monkeypatch):
    path = tmp_path / "journal.json"
    path.write_bytes(b"old")
    monkeypatch.setattr(storage_module.os, "fsync", lambda fd: (_ for _ in ()).throw(EIO))
    with pytest.raises(OSError):
        storage_module.durable(path, b"new")
    assert path.read_bytes() == b"old" and sorted(p.name for p in tmp_path.iterdir()) == ["journal.json"]
    monkeypatch.undo()
    monkeypatch.setattr(storage_module, "sync_directory", lambda p: (_ for _ in ()).throw(EIO))
    with pytest.raises(OSError):
        storage_module.durable(path, b"new")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["journal.json"]   # no temp left behind


def test_owner_backup_pin_directory_is_flushed_and_failure_raised(case, monkeypatch):
    s3, _, state = case
    flushed = []
    monkeypatch.setattr(backup_module, "sync_directory", flushed.append)
    assert send(case) == "READBACK_VERIFIED"
    assert flushed == [state]
    # A failed flush of a new pin is an error, never a silent success.
    case2_state = state.parent / "state2"
    case2_state.mkdir()
    monkeypatch.setattr(backup_module, "sync_directory", lambda p: (_ for _ in ()).throw(EIO))
    with pytest.raises(OSError):
        backup_module.backup(s3, *DEST, case[1], case2_state, NAME, approval="BACKUP_G1_DEV")


def test_owner_backup_restore_flushes_link_before_dropping_staging(case, tmp_path, monkeypatch):
    s3, _, state = case
    send(case)
    target = tmp_path / "restored"
    events = []
    real_unlink = backup_module.Path.unlink

    def unlink(self, *args, **kwargs):
        events.append(("unlink", self.name))
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(backup_module, "sync_directory", lambda p: events.append(("sync", str(p))))
    monkeypatch.setattr(backup_module.Path, "unlink", unlink)
    assert backup_module.restore(s3, *DEST, state, NAME, target) == "RESTORE_SHA256_VERIFIED"
    assert events == [("sync", str(tmp_path)), ("sync", str(target)), ("unlink", NAME + ".partial"),
                      ("sync", str(target))]


def test_owner_backup_restore_flush_failure_never_drops_staging(case, tmp_path, monkeypatch):
    s3, _, state = case
    send(case)
    target = tmp_path / "restored"
    monkeypatch.setattr(backup_module, "sync_directory",
                        lambda p: (_ for _ in ()).throw(EIO) if p == target else None)
    with pytest.raises(OSError):
        backup_module.restore(s3, *DEST, state, NAME, target)
    assert (target / (NAME + ".partial")).exists()      # staging kept, failure explicit


def test_resumed_pending_reservation_journals_its_anchor(lane, monkeypatch):
    """Resume path (`drive_diagnostic.transfer`, pending reservation): the anchor is stored too."""
    original = drive_module.Drive.settle
    calls = {"n": 0}

    def settle(self, record, wait, anchor=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TimeoutError("synthetic: process lost before the reservation was observed")
        if calls["n"] == 2:
            def persisted_then_crash(version):
                anchor(version)
                raise SimulatedCrash(9)
            return original(self, record, wait, persisted_then_crash)
        return original(self, record, wait, anchor)

    monkeypatch.setattr(drive_module.Drive, "settle", settle)
    with pytest.raises(TimeoutError):
        lane.run("upload", grant=WRITE["upload"])
    assert "settle_base" not in lane.store.load()["pending_reservation"]
    with pytest.raises(SimulatedCrash):
        lane.run("resume", grant=WRITE["resume"])
    state = lane.store.load()
    assert state["pending_reservation"]["settle_base"] == "1" and not state.get("reservation")
    bump(lane, "reservation", times=2)
    with pytest.raises(VersionChanged, match="persisted settle anchor"):
        lane.run("resume", grant=WRITE["resume"])
    assert not lane.store.load().get("reservation")


def test_anchored_pending_reservation_that_disappears_is_never_recreated(lane, monkeypatch):
    crash_after_anchor(monkeypatch, is_reservation)
    with pytest.raises(SimulatedCrash):
        lane.run("upload", grant=WRITE["upload"])
    pending = lane.store.load()["pending_reservation"]
    assert pending["settle_base"] == "1"
    del lane.api.objects[pending["id"]]
    writes = []
    original = type(lane.api).__call__

    def recording(self, method, url, **kwargs):
        if method in {"POST", "PUT", "PATCH", "DELETE"}:
            writes.append((method, url))
        return original(self, method, url, **kwargs)

    monkeypatch.setattr(type(lane.api), "__call__", recording)
    with pytest.raises(RemoteError, match="observed reservation disappeared"):
        lane.run("resume", grant=WRITE["resume"])
    assert writes == [] and pending["id"] not in lane.api.objects
    assert not lane.store.load().get("reservation")
