"""Paket 7 synthetic acceptance criteria. No live clients."""
import pytest

from scripts.low_storage import owner_backup as backup
from scripts.low_storage.drive import Drive, RemoteError
from scripts.low_storage.test_oa_nat_03_transfer_recovery import (
    WRITE, diagnostic, lane, reliability,  # noqa: F401
)
from scripts.low_storage.test_owner_backup import DEST, NAME, case, send  # noqa: F401


@pytest.mark.parametrize("bad", [" ", None, "1.0"])
def test_invalid_pin_stops_before_resume(lane, bad):
    assert lane.attempt("upload", "kill:multi-chunk:1:3000000")[0] == reliability.KILL_EXIT
    state = lane.store.load()
    next(r for r in state["journal"]["objects"].values() if r.get("version"))["version"] = bad
    lane.store.save(state)
    writes = list(lane.api.mutations)
    assert lane.window() == "INCONSISTENT"
    with pytest.raises(RemoteError, match="version"):
        lane.run("resume", grant=WRITE["resume"])
    assert lane.api.mutations == writes
    assert not lane.store.load().get("published")


def test_equal_length_change_during_readback(lane, monkeypatch):
    original = Drive.readback

    def readback(self, record):
        original(self, record)
        if record["bytes"] == diagnostic.FIXTURE_BYTES:
            with (lane.store.root / "fixture-multi-chunk.bin").open("r+b") as f:
                byte = f.read(1)[0]
                f.seek(0)
                f.write(bytes([byte ^ 1]))

    monkeypatch.setattr(Drive, "readback", readback)
    with pytest.raises(RemoteError, match="source"):
        lane.run("upload", grant=WRITE["upload"])
    assert not lane.store.load().get("published")


@pytest.mark.parametrize("bad", ["   ", "null"])
def test_invalid_checkpoint_stops_before_restore(case, tmp_path, bad):
    s3, _, state = case
    assert send(case) == "READBACK_VERIFIED"
    loc = backup.location(*DEST, NAME)
    (state / (NAME + ".pin")).write_bytes(backup.canonical(dict(location=loc, version=bad)))
    target = tmp_path / "restore"
    with pytest.raises(ValueError):
        backup.restore(s3, *DEST, state, NAME, target)
    assert not (target / NAME).exists()
    assert not target.exists(), "Invalid local checkpoint must stop before staging"
