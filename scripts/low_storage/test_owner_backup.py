import base64
import errno
import hashlib
import io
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
