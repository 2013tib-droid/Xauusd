import hashlib
import io
import zipfile

import pandas as pd
import pytest

from scripts.audit_phase_02b_alt2 import OHLC, audit, read_archive, resample
from scripts.download_phase_02b_alt2 import acquire


class Response(io.BytesIO):
    status = 200


def test_acquisition_checksum_budget_and_cache(tmp_path):
    body = b"sample"
    entry = {"file": "a.csv", "bytes": len(body), "url": "https://example.test/a",
             "sha256": hashlib.sha256(body).hexdigest()}
    def open_body(*args, **kwargs):
        return Response(body)

    with pytest.raises(ValueError, match="budget"):
        acquire(entry, tmp_path, len(body) - 1, opener=open_body)
    with pytest.raises(ValueError, match="checksum"):
        acquire(dict(entry, sha256="0" * 64), tmp_path, len(body), opener=open_body)
    assert not list(tmp_path.iterdir())
    assert acquire(entry, tmp_path, len(body), opener=open_body) == 0
    assert acquire(entry, tmp_path, 0, opener=None) == 0


def test_interruption_retries_and_removes_partial(tmp_path):
    class Interrupted(Response):
        def read(self, size):
            if self.tell():
                raise TimeoutError
            return super().read(1)

    body = b"sample"
    entry = {"file": "a.csv", "bytes": len(body), "url": "https://example.test/a",
             "sha256": hashlib.sha256(body).hexdigest()}
    responses = iter([Interrupted(body), Response(body)])
    delays = []
    assert acquire(entry, tmp_path, 7, opener=lambda *a, **k: next(responses),
                   sleep=delays.append) == 0
    assert delays == [1]
    assert [path.name for path in tmp_path.iterdir()] == ["a.csv"]


def test_malformed_archive(tmp_path):
    path = tmp_path / "bad.zip"
    path.write_bytes(b"truncated")
    with pytest.raises(zipfile.BadZipFile):
        read_archive(path)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("../escape.csv", "bad")
    with pytest.raises(ValueError, match="ZIP members"):
        read_archive(path)


def test_conflicts_and_half_open_resampling():
    starts = pd.date_range("2023-03-01", periods=6, freq="min", tz="UTC")
    stamps = pd.Series(starts.insert(1, starts[0]))
    prices = pd.DataFrame([[2., 2., 2., 2.]] * 7, columns=OHLC)
    prices.iloc[1] = [3., 3., 3., 3.]
    metrics, clean = audit(stamps, prices, 1)
    assert metrics["conflicting_timestamps"] == 1
    clean = clean.iloc[2:]
    assert resample(clean, 5, starts[4]).empty
    bars = resample(clean, 5, starts[5])
    assert list(bars.index) == [starts[0]]
    assert bars.iloc[0].incomplete
    assert bars.iloc[0].available_at == starts[5]
