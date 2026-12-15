"""Independent P7-01 regression. No live client."""
from unittest.mock import Mock

import pytest

from scripts.low_storage import owner_backup as b
from scripts.low_storage.test_owner_backup import DATA, DEST, NAME, case, send  # noqa: F401


@pytest.mark.parametrize("bad", ["null", " \u2003\t", False])
def test_reject_then_retry_same_target(case, tmp_path, bad):
    s3, src, state = case
    s3.version = "V+/=opaque.0"
    assert send(case) == "READBACK_VERIFIED"
    pin = state / (NAME + ".pin")
    saved = pin.read_bytes()
    invalid = b.canonical(dict(location=b.location(*DEST, NAME), version=bad))
    pin.write_bytes(invalid)
    target = tmp_path / "new"
    remote = Mock(spec_set=s3)
    with pytest.raises(ValueError, match="Invalid checkpoint"):
        b.restore(remote, *DEST, state, NAME, target)
    with pytest.raises(ValueError, match="Invalid checkpoint"):
        send((remote, src, state))
    assert not remote.mock_calls and not target.exists()
    assert pin.read_bytes() == invalid and (src / NAME).read_bytes() == DATA
    pin.write_bytes(saved)
    assert send(case) == "ALREADY_VERIFIED" and s3.puts == 1
    assert b.restore(s3, *DEST, state, NAME, target) == "RESTORE_SHA256_VERIFIED"
    assert (target / NAME).read_bytes() == DATA and pin.read_bytes() == saved


def test_same_size_corruption(case, tmp_path):
    s3, src, state = case
    send(case)
    s3.data = DATA[:-1] + b"!"
    target = tmp_path / "new"
    with pytest.raises(ValueError):
        b.restore(s3, *DEST, state, NAME, target)
    assert not (target / NAME).exists()
    assert (target / (NAME + ".partial")).read_bytes() == s3.data
    assert (src / NAME).read_bytes() == DATA
    with pytest.raises(FileExistsError):
        b.restore(s3, *DEST, state, NAME, target)
