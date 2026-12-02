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


@pytest.mark.parametrize("incomplete_read", [False, True])
def test_short_body_charged_across_retries(tmp_path, incomplete_read):
    from http.client import IncompleteRead

    body = b"sample"
    entry = {"file": "a.csv", "bytes": len(body), "url": "https://example.test/a",
             "sha256": hashlib.sha256(body).hexdigest()}

    def truncated(*args, **kwargs):
        class Truncated(Response):
            def read(self, size):
                raise IncompleteRead(body[:2], 4)
        return Truncated() if incomplete_read else Response(body[:2])

    delays = []
    with pytest.raises(ValueError, match="budget exhausted after interruption"):
        acquire(entry, tmp_path, 9, opener=truncated, sleep=delays.append)
    assert delays == [1]
    assert not list(tmp_path.iterdir())

    responses = iter([truncated(), Response(body)])
    assert acquire(entry, tmp_path, 8, opener=lambda *a, **k: next(responses),
                   sleep=lambda _: None) == 0


def test_partial_http_response_is_rejected_without_resume(tmp_path):
    class Partial(Response):
        status = 206

    entry = {"file": "a.csv", "bytes": 2, "url": "https://example.test/a",
             "sha256": hashlib.sha256(b"ab").hexdigest()}
    with pytest.raises(ValueError, match="HTTP status 206"):
        acquire(entry, tmp_path, 2, opener=lambda *a, **k: Partial(b"ab"))
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("minutes", [5, 15, 60, 240])
def test_alt2_m1_prefix_invariance_and_htf_asof(minutes):
    from xauusd.data_pipeline.validate import asof

    starts = pd.date_range("2024-01-01", periods=minutes * 3 + 1, freq="min", tz="UTC")
    prices = pd.DataFrame({field: range(1, len(starts) + 1) for field in OHLC}, index=starts)
    prices = prices.drop(starts[minutes + 1])
    full = resample(prices, minutes, starts[-1])
    assert full.incomplete.tolist() == [False, True, False]
    for cutoff in (starts[minutes - 1], starts[minutes], starts[2 * minutes], starts[-1]):
        prefix = resample(prices.loc[:cutoff], minutes, cutoff)
        pd.testing.assert_frame_equal(prefix, full.loc[full.available_at <= cutoff])
    records = [{"start": stamp, "available_at_utc": bar.available_at,
                "is_complete": not bar.incomplete} for stamp, bar in full.iterrows()]
    times = [starts[minutes - 1], starts[minutes], starts[2 * minutes], starts[-1]]
    assert list(asof(records, times)) == [None, records[0], records[0], records[2]]


@pytest.mark.parametrize("scenario", ["resume", "wrong_etag", "wrong_range", "restart"])
def test_resume_requires_pinned_validator_and_exact_range(tmp_path, scenario):
    from http.client import IncompleteRead

    body = b"sample"
    etag = '"pinned"'
    entry = {"file": "a.csv", "bytes": len(body), "url": "https://example.test/a",
             "sha256": hashlib.sha256(body).hexdigest(), "strong_etag": etag}

    class Interrupted(Response):
        headers = {"ETag": etag}

        def read(self, size):
            raise IncompleteRead(self.getvalue()[:2], 4)

    def opener(request, timeout):
        if request == entry["url"]:
            return Interrupted(body)
        assert request.get_header("Range") == "bytes=2-"
        assert request.get_header("If-range") == etag
        if scenario == "restart":
            return Response(body)
        reply = Response(body[2:])
        reply.status = 206
        reply.headers = {"ETag": '"different"' if scenario == "wrong_etag" else etag,
                         "Content-Range": "bytes 1-5/6" if scenario == "wrong_range" else "bytes 2-5/6"}
        return reply

    if scenario == "resume":
        assert acquire(entry, tmp_path, 6, opener=opener, sleep=lambda _: None) == 0
        assert (tmp_path / entry["file"]).read_bytes() == body
    else:
        problem = "budget exhausted" if scenario == "restart" else "identity mismatch"
        with pytest.raises(ValueError, match=problem):
            acquire(entry, tmp_path, 6, opener=opener, sleep=lambda _: None)
        assert not list(tmp_path.iterdir())
