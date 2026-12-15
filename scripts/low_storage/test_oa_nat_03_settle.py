"""OA-NAT-03 settle-before-pin: regresi untuk perbaikan MAS-A (15 Des 2026).

Bukti masukan: trace native lane A 14 Des 2026 (5/5 objek baru naik `version` 1 -> 2 tanpa
request tulis, 0,4-2,2 dtk sesudah respons tulis, ukuran dan checksum tetap). Aturan yang
dikunci di sini:

* hanya record yang BELUM dipatok yang boleh "settle"; pin yang sudah ada tetap ketat;
* tepat satu langkah v -> v+1 diterima, dan hanya sebelum pin pertama;
* langkah kedua, lompatan, penurunan versi, perubahan metadata lain, checksum yang berubah
  atau hilang, objek hilang, dan objek yang tidak tenang dalam batas baca -> tetap ditolak;
* isi tetap diverifikasi lewat readback SHA-256 penuh; settle tidak membuktikan isi;
* settle hanya membaca (nol mutasi), dan jeda produksi memakai `time.sleep` sungguhan.

Tidak ada jaringan, token nyata, atau Google Drive owner.
"""
import time

import pytest

from scripts.low_storage import archive as archive_module
from scripts.low_storage import conftest as settle_conftest
from scripts.low_storage import drive as drive_module
from scripts.low_storage.drive import (Drive, DriveConfig, RemoteError, Response, Retryable,
                                       SETTLE_INTERVAL, SETTLE_QUIET, VersionChanged)
from scripts.low_storage.storage import drive_sha
from scripts.low_storage.test_oa_nat_03_transfer_recovery import (  # noqa: F401
    WRITE, Lane, diagnostic, key, lane, reliability, verify_published)

FOLDER = "folder"
PAYLOAD = b"abc"
KEY = "k" * 64


def meta(version, **change):
    info = {"id": "obj", "name": KEY, "trashed": False, "parents": [FOLDER], "size": str(len(PAYLOAD)),
            "appProperties": {"archiveKey": KEY}, "sha256Checksum": drive_sha(PAYLOAD),
            "mimeType": "application/octet-stream", "version": str(version)}
    info.update(change)
    return {name: value for name, value in info.items() if value is not ...}


class Scripted:
    """Serves metadata reads from a script (last entry repeats); records every request."""

    def __init__(self, script, shared_after=None):
        self.script = list(script)
        self.reads = 0
        self.calls = []
        self.shared_after = shared_after   # metadata reads after which the object becomes shared

    def __call__(self, method, url, *, headers, params, document, data):
        self.calls.append(method)
        if url.endswith("/permissions"):
            permissions = [{"type": "user", "role": "owner"}]
            if self.shared_after is not None and self.reads > self.shared_after:
                permissions.append({"type": "anyone", "role": "reader"})
            return Response(200, {}, {"permissions": permissions})
        if (params or {}).get("alt") == "media":
            return Response(206, {"content-range": f"bytes 0-2/{len(PAYLOAD)}"}, data=PAYLOAD)
        step = self.script[min(self.reads, len(self.script) - 1)]
        self.reads += 1
        if isinstance(step, BaseException):
            raise step
        if step is None:
            return Response(404, {})
        return Response(200, {}, dict(step))


def unpinned():
    return {"id": "obj", "key": KEY, "bytes": len(PAYLOAD), "sha256": drive_sha(PAYLOAD)}


def settle(script, record=None):
    api = Scripted(script)
    pauses = []
    drive = Drive(DriveConfig(FOLDER, lambda: "t"), api)
    try:
        return drive.settle(record or unpinned(), pauses.append), pauses, api
    finally:
        settle.last = (pauses, api)


# --------------------------------------------------------------------- benign changes


@pytest.mark.parametrize("bump_at", [1, 2, 3, 5])
def test_single_async_step_is_pinned_after_quiet_period(bump_at):
    """Native shape: v1 seen 0-2 times after the write, then v2 and stable."""
    info, pauses, api = settle([meta(1)] * bump_at + [meta(2)])
    assert info["version"] == "2"
    # Quiet reads count from the step, so the pin waits a full quiet period after it.
    assert api.reads == bump_at + 1 + SETTLE_QUIET
    assert pauses == [SETTLE_INTERVAL] * (api.reads - 1)
    assert sum(pauses[bump_at:]) >= 5.0 > 2.2          # quiet time > slowest native bump (2.125 s)


def test_object_already_stepped_or_never_stepping_is_pinned_as_seen():
    for version in (1, 2, 7):
        info, pauses, api = settle([meta(version)])
        assert info["version"] == str(version)
        assert api.reads == 1 + SETTLE_QUIET and len(pauses) == SETTLE_QUIET


def test_checksum_may_appear_late_but_only_as_the_local_digest():
    info, _, _ = settle([meta(1, sha256Checksum=...), meta(1, sha256Checksum=...), meta(2)])
    assert info["version"] == "2" and info["sha256Checksum"] == drive_sha(PAYLOAD)
    with pytest.raises(RemoteError) as refused:
        settle([meta(1, sha256Checksum=...), meta(1, sha256Checksum="b" * 64)])
    assert type(refused.value) is RemoteError


def test_settle_is_read_only():
    _, _, api = settle([meta(1), meta(1), meta(2)])
    assert set(api.calls) == {"GET"}


# --------------------------------------------------------------------- refused changes


@pytest.mark.parametrize("script", [
    [meta(1), meta(2), meta(3)],          # second step
    [meta(1), meta(3)],                   # jump
    [meta(2), meta(1)],                   # decrease (H2, stale replica)
    [meta(1), meta(2), meta(1)],          # step, then back
    [meta(1), meta(2)] + [meta(2)] * 4 + [meta(3)],   # second step late in the quiet period
], ids=["second-step", "jump", "decrease", "flip-back", "late-second-step"])
def test_any_other_version_movement_is_refused(script):
    with pytest.raises(VersionChanged):
        settle(script)


@pytest.mark.parametrize("change", [
    {"name": "other"}, {"mimeType": "text/plain"}, {"appProperties": {"archiveKey": KEY, "extra": "x"}},
    {"description": "added"}, {"sha256Checksum": ...},
], ids=["name", "mimeType", "appProperties-extra", "new-field", "checksum-vanishes"])
def test_metadata_change_while_settling_is_refused(change):
    with pytest.raises(RemoteError, match="changed while settling") as refused:
        settle([meta(1), meta(2, **change)])
    assert type(refused.value) is RemoteError and not isinstance(refused.value, Retryable)


@pytest.mark.parametrize("change", [
    {"size": "4"}, {"sha256Checksum": "b" * 64}, {"trashed": True}, {"parents": ["x"]}, {"id": "other"},
    {"appProperties": {"archiveKey": "f" * 64}}, {"version": "x"},
], ids=["size", "checksum", "trashed", "parents", "id", "archive-key", "version-not-decimal"])
def test_identity_change_while_settling_is_refused(change):
    with pytest.raises(RemoteError, match="conflicts with archive identity") as refused:
        settle([meta(1), {**meta(1), **change}])
    assert type(refused.value) is RemoteError


def test_identity_conflict_on_first_read_is_refused_before_any_pause():
    with pytest.raises(RemoteError, match="conflicts"):
        settle([meta(1, size="9")])
    assert settle.last[0] == []


def test_sharing_change_while_settling_is_refused():
    api = Scripted([meta(1), meta(2)], shared_after=1)
    with pytest.raises(RemoteError, match="owner-only"):
        Drive(DriveConfig(FOLDER, lambda: "t"), api).settle(unpinned(), lambda _: None)


def test_object_disappearing_while_settling_is_refused():
    with pytest.raises(RemoteError, match="conflicts"):
        settle([meta(1), None])


def test_pinned_record_is_never_settled():
    with pytest.raises(RemoteError, match="never settled"):
        settle([meta(2)], {**unpinned(), "version": "1"})
    assert settle.last[1].reads == 0


def test_object_that_never_settles_is_refused(monkeypatch):
    # With one step allowed the default bound is never reached; it is defence in depth.
    assert drive_module.SETTLE_MAX_READS > 2 * SETTLE_QUIET + 1
    monkeypatch.setattr(drive_module, "SETTLE_MAX_READS", 6)
    with pytest.raises(VersionChanged, match="did not settle"):
        settle([meta(1)] * 4 + [meta(2)])


def test_timeout_while_settling_is_retryable_not_success():
    with pytest.raises(Retryable):
        settle([meta(1), TimeoutError()])


def test_readback_still_refuses_a_step_after_the_pin():
    """A bump later than the quiet period is not absorbed: the pin is strict, as before."""
    api = Scripted([meta(1)] * (1 + SETTLE_QUIET) + [meta(1), meta(2)])
    drive = Drive(DriveConfig(FOLDER, lambda: "t"), api)
    record = unpinned()
    record["version"] = drive.settle(record, lambda _: None)["version"]
    assert record["version"] == "1"
    with pytest.raises(VersionChanged):
        drive.readback(record)


# ------------------------------------------------------------------ production defaults


def test_production_pauses_are_real():
    assert settle_conftest.PRODUCTION_SETTLE_WAIT is time.sleep
    import inspect

    assert inspect.signature(archive_module.Archive).parameters["wait"].default is time.sleep
    assert SETTLE_INTERVAL * SETTLE_QUIET >= 5.0


# ------------------------------------------------------------ full synthetic lane


ALL = ("reservation", "empty", "one-byte", "multi-chunk", "publication")


def test_native_lane_a_shape_publishes_in_one_run(lane, settle_pauses):
    """14 Dec lane A: all five new objects stepped once. It took 4 refused runs; now one run."""
    lane.api.bump_after = {role: 2 for role in ALL}
    mutations = len(lane.api.mutations)
    assert lane.run("upload", grant=WRITE["upload"]) == "SYNTHETIC_SHA256_VERIFIED"
    verify_published(lane)
    state = lane.store.load()
    assert state["reservation"]["version"] == "2"
    assert {r["version"] for r in state["journal"]["objects"].values()} == {"2"}
    writes = [m for m in lane.api.mutations[mutations:] if m[0] != "GET"]
    assert len([m for m in writes if m[0] == "POST"]) == 5        # one create per object, no duplicate
    assert lane.api.conflicts == 0
    assert len(settle_pauses) >= 5 * SETTLE_QUIET and set(settle_pauses) == {SETTLE_INTERVAL}
    target = lane.store.root.parent / "restore"
    assert lane.run("restore", grant=diagnostic.RESTORE_GRANT, target=str(target)).startswith(
        "RESTORE_SHA256_VERIFIED files=4")


def test_partial_upload_then_bump_resumes_and_publishes(lane):
    lane.api.bump_after = {"multi-chunk": 2, "publication": 2}
    code, before, after = lane.attempt("upload", "kill:multi-chunk:1:3000000")
    assert code == reliability.KILL_EXIT and after == "TRANSFER_INCOMPLETE"
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    verify_published(lane)
    assert lane.api.begins["multi-chunk"] == 1
    assert lane.api.received["multi-chunk"] == diagnostic.FIXTURE_BYTES   # nothing sent twice


@pytest.mark.parametrize("role", ["one-byte", "multi-chunk", "publication"])
def test_lost_final_response_and_bump_is_settled_on_resume(lane, role):
    lane.api.bump_after = {role: 2}
    code, _, after = lane.attempt("upload", f"dropkill:{role}:final")
    assert code == reliability.DROP_KILL_EXIT
    sent = lane.api.received[role]
    code, before, after = lane.attempt("resume")
    assert reliability.outcome(code, before, after) == "RECOVERY_SUCCEEDED"
    assert lane.api.received[role] == sent             # the complete object is not uploaded again
    verify_published(lane)


def test_pending_reservation_with_bump_is_settled_on_resume(lane, monkeypatch):
    """Native a1: the reservation was refused once and stayed pending; resume pins it after settling."""
    lane.api.bump_after = {"reservation": 2}
    original = drive_module.Drive.settle
    calls = {"n": 0}

    def crash_first(self, record, wait, anchor=None):
        calls["n"] += 1
        if calls["n"] == 1:
            raise TimeoutError("synthetic: process lost while the reservation settled")
        return original(self, record, wait, anchor)

    monkeypatch.setattr(drive_module.Drive, "settle", crash_first)
    with pytest.raises(TimeoutError):
        lane.run("upload", grant=WRITE["upload"])
    state = lane.store.load()
    assert state.get("pending_reservation") and not state.get("reservation")
    assert lane.run("resume", grant=WRITE["resume"]) == "SYNTHETIC_SHA256_VERIFIED"
    assert lane.store.load()["reservation"]["version"] == "2"
    verify_published(lane)


def test_double_step_on_new_object_fails_closed_and_stays_unpublished(lane, monkeypatch):
    lane.api.bump_after = {"multi-chunk": 2}
    original = lane.api.__call__.__func__

    def second_step(self, method, url, **kwargs):
        response = original(self, method, url, **kwargs)
        file_id = url.rsplit("/", 1)[-1]
        if self.role(file_id) == "multi-chunk" and self.reads.get(file_id) == 4 and method == "GET":
            item, payload = self.objects[file_id]
            self.objects[file_id] = ({**item, "version": "3"}, payload)
        return response

    monkeypatch.setattr(type(lane.api), "__call__", second_step)
    with pytest.raises(VersionChanged, match="more than once"):
        lane.run("upload", grant=WRITE["upload"])
    state = lane.store.load()
    assert not state.get("published")
    assert "version" not in state["journal"]["objects"][key("multi-chunk")]   # never pinned
    assert lane.classify()["roles"]["multi-chunk"] == "remote-unpinned"


def test_metadata_change_on_new_object_fails_closed(lane, monkeypatch):
    lane.api.bump_after = {"one-byte": 2}
    original = lane.api.__call__.__func__

    def rename(self, method, url, **kwargs):
        response = original(self, method, url, **kwargs)
        file_id = url.rsplit("/", 1)[-1]
        if self.role(file_id) == "one-byte" and self.reads.get(file_id) == 3 and method == "GET":
            item, payload = self.objects[file_id]
            self.objects[file_id] = ({**item, "name": "renamed"}, payload)
        return response

    monkeypatch.setattr(type(lane.api), "__call__", rename)
    with pytest.raises(RemoteError, match="changed while settling"):
        lane.run("upload", grant=WRITE["upload"])
    assert not lane.store.load().get("published")


def test_timeouts_while_settling_retry_then_fail_closed_then_resume(lane, monkeypatch):
    """A metadata timeout while settling is retried (bounded); if it persists nothing is pinned."""
    lane.api.bump_after = {"multi-chunk": 2}
    original = lane.api.__call__.__func__
    failing = {"on": True}

    def timeout(self, method, url, **kwargs):
        file_id = url.rsplit("/", 1)[-1]
        if (failing["on"] and method == "GET" and self.role(file_id) == "multi-chunk"
                and not (kwargs.get("params") or {}).get("alt") and self.reads.get(file_id, 0) >= 2):
            raise TimeoutError("synthetic metadata timeout")
        return original(self, method, url, **kwargs)

    monkeypatch.setattr(type(lane.api), "__call__", timeout)
    with pytest.raises(Retryable):
        lane.run("upload", grant=WRITE["upload"])
    state = lane.store.load()
    assert not state.get("published") and "version" not in state["journal"]["objects"][key("multi-chunk")]
    failing["on"] = False
    assert lane.run("resume", grant=WRITE["resume"]) == "SYNTHETIC_SHA256_VERIFIED"
    verify_published(lane)
    assert lane.api.begins["multi-chunk"] == 1 and lane.api.conflicts == 0


def test_step_on_pinned_object_after_publication_blocks_restore(lane, tmp_path):
    """Restore mismatch: a version change after the pin is never settled away."""
    lane.api.bump_after = {"multi-chunk": 2}
    lane.run("upload", grant=WRITE["upload"])
    file_id = lane.store.load()["plan"]["ids"]["multi-chunk"]
    item, payload = lane.api.objects[file_id]
    lane.api.objects[file_id] = ({**item, "version": "3"}, payload)
    assert lane.classify()["roles"]["multi-chunk"] == "pinned-version-drift"
    with pytest.raises(VersionChanged):
        lane.run("restore", grant=diagnostic.RESTORE_GRANT, target=str(tmp_path / "restore"))
    sha = lane.store.load()["journal"]["objects"][key("multi-chunk")]["sha256"]
    assert not (tmp_path / "restore" / sha).exists()   # the drifted object is never restored


def test_content_change_after_publication_blocks_restore(lane, tmp_path):
    """Restore mismatch: same metadata, different bytes -> refused, never written as the target file."""
    lane.run("upload", grant=WRITE["upload"])
    file_id = lane.store.load()["plan"]["ids"]["multi-chunk"]
    item, payload = lane.api.objects[file_id]
    lane.api.objects[file_id] = (item, b"Y" + payload[1:])
    with pytest.raises(RemoteError, match="checksum mismatch"):
        lane.run("restore", grant=diagnostic.RESTORE_GRANT, target=str(tmp_path / "restore"))
    sha = lane.store.load()["journal"]["objects"][key("multi-chunk")]["sha256"]
    assert not (tmp_path / "restore" / sha).exists()


def test_resume_of_pinned_record_keeps_strict_pin(lane):
    """A record pinned by an earlier run is matched, not settled: a later step is still refused."""
    code, _, _ = lane.attempt("upload", "kill:publication:0:400")
    assert code == reliability.KILL_EXIT
    file_id = lane.store.load()["plan"]["ids"]["multi-chunk"]
    item, payload = lane.api.objects[file_id]
    lane.api.objects[file_id] = ({**item, "version": str(int(item["version"]) + 1)}, payload)
    with pytest.raises(VersionChanged):
        lane.run("resume", grant=WRITE["resume"])
    assert not lane.store.load().get("published")


def test_archive_keeps_retry_backoff_separate_from_settle_pauses(tmp_path):
    from scripts.low_storage.archive import Archive
    from scripts.low_storage.storage import Admission

    root = tmp_path / "state"
    root.mkdir()
    admission = Admission(root, root, root, 10**9, 0, probe=lambda _: ("disk", 10**12))
    drive = Drive(DriveConfig(FOLDER, lambda: "t"), Scripted([meta(1)]))
    waits, pauses = [], []
    assert Archive(drive, root, admission, wait=waits.append).settle_wait == waits.append
    archive = Archive(drive, root, admission, wait=waits.append, settle_wait=pauses.append)
    assert archive._settle(unpinned()) == "1"
    assert waits == [] and pauses == [SETTLE_INTERVAL] * SETTLE_QUIET


def test_lane_status_and_refusals_name_settle_outcomes():
    for message in ("Remote object version did not settle",
                    "Remote object version changed more than once while settling",
                    "Remote metadata changed while settling"):
        assert reliability.refusal(VersionChanged(message) if "version" in message else RemoteError(message)) \
            .endswith(f"reason={message}")
