import base64
import errno
import hashlib
import io
import os
from pathlib import Path

import pytest

from scripts.low_storage import owner_backup as b

NAME = next(iter(b.PINS))
DATA = b"x" * (b.BLOCK + 11)
DEST = ("synthetic-bucket", "123456789012")


class S3:
    class exceptions:
        class NoSuchKey(Exception):
            pass

    data = None
    puts = 0
    version = "v1"
    lost = False

    def put_object(self, Body, ContentLength, IfNoneMatch, ChecksumSHA256, **loc):
        assert IfNoneMatch == "*" and self.data is None
        assert loc == b.location(*DEST, NAME)
        self.puts += 1
        self.data = Body.read(ContentLength)
        assert base64.b64encode(hashlib.sha256(self.data).digest()).decode() == ChecksumSHA256
        if self.lost:
            raise TimeoutError()
        return dict(VersionId=self.version)

    def get_object(self, **loc):
        assert loc == b.location(*DEST, NAME)
        if self.data is None:
            raise self.exceptions.NoSuchKey()
        return dict(Body=io.BytesIO(self.data), VersionId=self.version, ContentLength=len(self.data))

    def head_object(self, **loc):
        return dict(VersionId=self.version)


@pytest.fixture
def case(tmp_path, monkeypatch):
    src, state = tmp_path / "src", tmp_path / "state"
    src.mkdir()
    state.mkdir()
    (src / NAME).write_bytes(DATA)
    monkeypatch.setitem(b.PINS, NAME, hashlib.sha256(DATA).hexdigest())
    return S3(), src, state


def send(case, name=NAME):
    s3, src, state = case
    return b.backup(s3, *DEST, src, state, name, approval="BACKUP_G1_DEV")


def test_lost_response_restart_duplicate_and_restore(case, tmp_path):
    s3, src, state = case
    s3.lost = True
    with pytest.raises(TimeoutError):
        send(case)
    assert not list(state.iterdir())
    assert send(case) == "READBACK_VERIFIED"
    assert send(case) == "ALREADY_VERIFIED"
    assert s3.puts == 1
    target = tmp_path / "new"
    assert b.restore(s3, *DEST, state, NAME, target) == "RESTORE_SHA256_VERIFIED"
    with pytest.raises(FileExistsError):
        b.restore(s3, *DEST, state, NAME, target)
    assert (target / NAME).read_bytes() == (src / NAME).read_bytes() == DATA


@pytest.mark.parametrize("name", ["../" + NAME, "C:\\data\\" + NAME, "/tmp/" + NAME,
                                  NAME + ":token", "XAUUSD_M15.csv", "manifest_rencana_20261212.json",
                                  "oauth.json", "account.txt", "unknown", "mixed.csv"])
def test_denied_before_open(case, name, monkeypatch):
    monkeypatch.setattr(Path, "open", lambda *a: pytest.fail("content accessed"))
    with pytest.raises(ValueError):
        send(case, name)


def test_metadata_only(case, monkeypatch):
    s3, src, state = case
    for name in ("XAUUSD_M15.csv", "client_secret.json", "unknown"):
        (src / name).touch()
    monkeypatch.setattr(Path, "open", lambda *a: pytest.fail("content accessed"))
    result = b.inventory(src, DEST[0])
    assert result["estimated_bytes"] == len(DATA)
    assert (result["excluded"], result["unknown_denied"]) == (2, 1)
    assert s3.puts == 0


@pytest.mark.parametrize("fault", ["version", "missing", "checksum", "partial", "pin", "source"])
def test_restart_refuses_conflicts(case, fault):
    s3, src, state = case
    send(case)
    if fault == "version":
        s3.version = "v2"
    elif fault == "missing":
        s3.data = None
    elif fault == "checksum":
        s3.data = b"y" * len(DATA)
    elif fault == "partial":
        s3.data = DATA[:100]
    elif fault == "pin":
        next(state.iterdir()).write_bytes(b"{")
    else:
        (src / NAME).write_bytes(b"mutated")
    with pytest.raises(ValueError):
        send(case)
    assert s3.puts == 1


@pytest.mark.parametrize("fault", ["expired", "disk", "mutation", "drift"])
def test_no_false_checkpoint(case, monkeypatch, fault):
    s3, src, state = case
    original = s3.head_object

    def head(**loc):
        if fault == "mutation":
            (src / NAME).write_bytes(b"changed")
        if fault == "drift":
            s3.version = "v2"
        return original(**loc)

    def fail(*args, **kwargs):
        if fault == "expired":
            raise PermissionError("ExpiredToken")
        raise OSError(errno.ENOSPC, "disk full")

    monkeypatch.setattr(s3, "head_object", head)
    if fault == "expired":
        monkeypatch.setattr(s3, "get_object", fail)
    if fault == "disk":
        original_open = Path.open
        monkeypatch.setattr(Path, "open", lambda p, mode: fail() if mode == "xb" else original_open(p, mode))
    with pytest.raises(OSError if fault in ("disk", "expired") else ValueError):
        send(case)
    assert not list(state.iterdir())
    if fault == "expired":
        assert s3.puts == 0


def test_corrupt_restore_never_publishes(case, tmp_path):
    s3, src, state = case
    send(case)
    s3.data = b"corrupt"
    target = tmp_path / "restore"
    with pytest.raises(ValueError, match="integrity"):
        b.restore(s3, *DEST, state, NAME, target)
    assert not (target / NAME).exists()
    assert (src / NAME).read_bytes() == DATA


def test_hardlink_is_not_eligible(case):
    s3, src, state = case
    (src / "mixed.csv").hardlink_to(src / NAME)
    assert b.inventory(src, DEST[0])["estimated_bytes"] == 0
    with pytest.raises(ValueError, match="Unsafe"):
        send(case)
    assert s3.puts == 0


def test_approval_required(case):
    s3, src, state = case
    with pytest.raises(ValueError, match="approval"):
        b.backup(s3, *DEST, src, state, NAME, approval=None)
    assert s3.puts == 0


# P7-01 (PAKET-12-20261214): checkpoint divalidasi penuh sebelum I/O remote atau staging.
OPAQUE = ["3HL4kqtJlcpXroDTDmJ+rmSpXd3dIbrHY+MTRCxf3vjVBH40Nr8X8gdRQBpUMLUo",
          "Ab_c.D-e~f/=", "NULL", "Null", "null ", " v1", "v1\t2", "0"]
INVALID_VERSIONS = ["", " ", "   ", "\t", "\n", "  ", "null", None, 0, 1.0, True, [], {}]


def remote_calls(s3, monkeypatch):
    calls = []
    for name in ("get_object", "head_object", "put_object"):
        def spy(*a, _name=name, **k):
            calls.append(_name)
            pytest.fail(f"remote {_name} on invalid checkpoint")
        monkeypatch.setattr(s3, name, spy)
    return calls


def pins(state):
    return {p.name: p.read_bytes() for p in state.iterdir()}


def bad_checkpoints():
    loc = b.location(*DEST, NAME)
    out = {f"version={v!r}": b.canonical(dict(location=loc, version=v)) for v in INVALID_VERSIONS}
    out.update({
        "missing-version": b.canonical(dict(location=loc)),
        "list": b.canonical([dict(location=loc, version="v1")]),
        "string": b.canonical("v1"),
        "number": b"1\n",
        "empty-file": b"",
        "not-utf8": b"\xff\xfe{}",
        "deep-nesting": b"[" * 4000,
        "oversized": b.canonical(dict(location=loc, version="v" * 4096)),
        "non-canonical": b.canonical(dict(location=loc, version="v1")).replace(b",", b", "),
        "other-location": b.canonical(dict(location=dict(loc, Key="g1-dev/v1/other"), version="v1")),
    })
    return out


# Label saja saat koleksi; isi dibangun di dalam tes karena fixture `case` mengganti PINS
# (lokasi bergantung hash). Membangunnya saat impor membuat semua kasus ditolak karena lokasi.
LABELS = [f"version={v!r}" for v in INVALID_VERSIONS] + [
    "missing-version", "list", "string", "number", "empty-file", "not-utf8", "deep-nesting",
    "oversized", "non-canonical", "other-location"]


def bad_pin(label):
    payload = bad_checkpoints()[label]
    if label.startswith("version="):
        # Penjaga: satu-satunya cacat kasus ini adalah nilai versi.
        loc = b.location(*DEST, NAME)
        assert payload == b.canonical(dict(location=loc, version=INVALID_VERSIONS[LABELS.index(label)]))
    return payload


def test_labels_cover_payloads():
    assert sorted(LABELS) == sorted(bad_checkpoints())


@pytest.mark.parametrize("label", LABELS)
def test_invalid_checkpoint_restore_no_remote_no_target(case, tmp_path, monkeypatch, label):
    s3, src, state = case
    assert send(case) == "READBACK_VERIFIED"
    pin = state / (NAME + ".pin")
    pin.write_bytes(bad_pin(label))
    before = pins(state)
    calls = remote_calls(s3, monkeypatch)
    target = tmp_path / "restore"
    with pytest.raises(ValueError, match="Invalid checkpoint"):
        b.restore(s3, *DEST, state, NAME, target)
    assert calls == []
    assert not target.exists() and not os.path.lexists(target)
    # Bukti tidak dibersihkan: pin rusak dan sumber tetap ada apa adanya.
    assert pins(state) == before
    assert (src / NAME).read_bytes() == DATA


@pytest.mark.parametrize("label", LABELS)
def test_invalid_checkpoint_restart_no_remote(case, monkeypatch, label):
    s3, src, state = case
    assert send(case) == "READBACK_VERIFIED"
    (state / (NAME + ".pin")).write_bytes(bad_pin(label))
    before = pins(state)
    calls = remote_calls(s3, monkeypatch)
    with pytest.raises(ValueError, match="Invalid checkpoint"):
        send(case)
    assert calls == [] and s3.puts == 1
    assert pins(state) == before
    assert (src / NAME).read_bytes() == DATA


@pytest.mark.parametrize("version", OPAQUE)
def test_opaque_version_ids_round_trip(case, tmp_path, version):
    s3, src, state = case
    s3.version = version
    assert send(case) == "READBACK_VERIFIED"
    assert b.checkpoint(state / (NAME + ".pin"), b.location(*DEST, NAME)) == version
    assert send(case) == "ALREADY_VERIFIED"
    target = tmp_path / "restore"
    assert b.restore(s3, *DEST, state, NAME, target) == "RESTORE_SHA256_VERIFIED"
    assert (target / NAME).read_bytes() == DATA and s3.puts == 1


@pytest.mark.parametrize("version", OPAQUE + INVALID_VERSIONS)
def test_checkpoint_and_verify_share_one_contract(case, tmp_path, version):
    """Pin lokal diterima tepat ketika respons S3 dengan VersionId yang sama diterima."""
    s3, src, state = case
    loc = b.location(*DEST, NAME)
    s3.data, s3.version = DATA, version
    try:
        b.verify(s3, loc, b.PINS[NAME])
        remote_ok = True
    except ValueError:
        remote_ok = False
    pin = tmp_path / "x.pin"
    pin.write_bytes(b.canonical(dict(location=loc, version=version)))
    try:
        local_ok = b.checkpoint(pin, loc) == version
    except ValueError:
        local_ok = False
    assert local_ok == remote_ok == b.valid_version(version)


def test_unsafe_target_parent_rejected_before_remote(case, tmp_path, monkeypatch):
    s3, src, state = case
    send(case)
    calls = remote_calls(s3, monkeypatch)
    with pytest.raises(ValueError, match="Separate restore"):
        b.restore(s3, *DEST, state, NAME, state / "restore")
    assert calls == [] and not (state / "restore").exists()


def test_failed_remote_restore_keeps_partial_and_blocks_reuse(case, tmp_path):
    s3, src, state = case
    send(case)
    s3.version = "v2"
    target = tmp_path / "restore"
    with pytest.raises(ValueError, match="version"):
        b.restore(s3, *DEST, state, NAME, target)
    # Kegagalan setelah checkpoint sah tetap fail-closed: staging parsial disimpan, tanpa publikasi.
    assert (target / (NAME + ".partial")).exists() and not (target / NAME).exists()
    s3.version = "v1"
    with pytest.raises(FileExistsError):
        b.restore(s3, *DEST, state, NAME, target)
    assert (target / (NAME + ".partial")).exists()
