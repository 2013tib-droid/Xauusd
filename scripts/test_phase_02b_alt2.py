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


@pytest.fixture
def diagnostic_archive(tmp_path, monkeypatch):
    import json
    from scripts import audit_phase_02b_alt2q as diagnostic

    def build(m1, m5):
        header = "time,open,high,low,close,tick_volume,spread,real_volume\n"
        archive = tmp_path / "C.zip"
        with zipfile.ZipFile(archive, "w") as stream:
            for timeframe in ("m1", "m5", "m10", "m15", "m30", "h1"):
                rows = m1 if timeframe == "m1" else m5
                stream.writestr(f"xauusd_{timeframe}.csv", header + "\n".join(rows) + "\n")
        manifest = tmp_path / "manifest.json"
        manifest.write_text(json.dumps([{"file": archive.name,
                                         "bytes": archive.stat().st_size,
                                         "sha256": diagnostic.checksum(archive)}]))
        monkeypatch.setattr(diagnostic, "MANIFEST", manifest)
        return archive, tmp_path / "diagnostics"

    return build


def candle(minute, price=100, auxiliary=("1", "0", "0")):
    return ",".join([f"2024-01-01 00:{minute:02d}:00", *[str(price)] * 4, *auxiliary])


@pytest.mark.parametrize(("prices", "minutes", "count", "longest"), [
    ([100, 100, 101], [0, 1, 2], 1, 1),
    ([100, 101, 101, 101, 102], [0, 1, 2, 3, 4], 2, 2),
    ([100, 100, 100, 100, 100], [0, 1, 3, 4, 5], 3, 2),
    ([100, 100, 100, 101], [0, 1, 2, 3], 2, 2),
    ([100, 101, 101, 101], [0, 1, 2, 3], 2, 2),
], ids=["single", "multiple", "separated-by-gap", "leading", "trailing"])
def test_diagnostic_carry_runs(diagnostic_archive, prices, minutes, count, longest):
    import json
    from scripts.audit_phase_02b_alt2q import run

    archive, output = diagnostic_archive(
        [candle(minute, price) for minute, price in zip(minutes, prices)], [candle(0)])
    run(archive, output)
    results = json.loads((output / "diagnostic_summary.json").read_text())
    assert results["flat_equal_prior_close_consecutive_m1"] == count
    assert results["longest_consecutive_carry_candidate_run"] == longest


@pytest.mark.parametrize("field", ["tick_volume", "spread", "real_volume"])
@pytest.mark.parametrize("value", ["NaN", "inf", "-inf", "", "bad"])
def test_diagnostic_rejects_invalid_auxiliary(diagnostic_archive, field, value):
    from scripts.audit_phase_02b_alt2q import run

    auxiliary = dict(tick_volume="1", spread="0", real_volume="0")
    auxiliary[field] = value
    archive, output = diagnostic_archive([candle(0, auxiliary=auxiliary.values())], [candle(0)])
    with pytest.raises(ValueError, match=field):
        run(archive, output)
    assert not output.exists()


@pytest.mark.parametrize(("m5", "problem"), [
    ([candle(0, -100)], "invalid_ohlc"),
    ([candle(0).replace("00:00:00", "invalid")], "timestamp_invalid"),
    ([candle(0), candle(0)], "identical_duplicate_rows"),
    ([candle(0), candle(0, 103)], "conflicting_timestamps"),
    ([candle(1)], "timestamp_misaligned"),
    ([candle(0, auxiliary=("bad", "0", "0"))], "tick_volume"),
])
def test_diagnostic_rejects_bad_native_m5(diagnostic_archive, m5, problem):
    from scripts.audit_phase_02b_alt2q import run

    archive, output = diagnostic_archive([candle(i, 100 + i) for i in range(5)], m5)
    with pytest.raises(ValueError, match=problem):
        run(archive, output)
    assert not output.exists()


def test_connection_retry_and_atomic_cache_replacement(tmp_path):
    body = b"sample"
    entry = {"file": "a.csv", "bytes": len(body), "url": "https://example.test/a",
             "sha256": hashlib.sha256(body).hexdigest()}
    target = tmp_path / entry["file"]
    target.write_bytes(b"broken")
    attempts = []
    delays = []

    class Observed(Response):
        def read(self, size):
            assert target.read_bytes() == b"broken"
            return super().read(min(size, 2))

    def opener(request, timeout):
        attempts.append(request)
        if len(attempts) == 1:
            raise ConnectionResetError
        return Observed(body)

    assert acquire(entry, tmp_path, len(body), opener=opener, sleep=delays.append) == 0
    assert attempts == [entry["url"]] * 2
    assert delays == [1]
    assert target.read_bytes() == body
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("failure", ["budget", "checksum"])
def test_failed_refresh_keeps_existing_cache_and_cleans_temp(tmp_path, failure):
    body = b"sample"
    entry = {"file": "a.csv", "bytes": len(body), "url": "https://example.test/a",
             "sha256": hashlib.sha256(body).hexdigest()}
    target = tmp_path / entry["file"]
    target.write_bytes(b"broken")

    def opener(request, timeout):
        assert target.read_bytes() == b"broken"
        return Response(b"sam" if failure == "budget" else b"swamp!")

    with pytest.raises(ValueError, match=failure):
        acquire(entry, tmp_path, len(body), opener=opener, sleep=lambda _: None)
    assert target.read_bytes() == b"broken"
    assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize("fault", [None, "etag", "range"])
def test_multiple_interruptions_never_publish_partial(tmp_path, fault):
    from http.client import IncompleteRead

    body = b"sample"
    etag = '"pinned"'
    target = tmp_path / "a.csv"
    entry = {"file": target.name, "bytes": len(body), "url": "https://example.test/a",
             "sha256": hashlib.sha256(body).hexdigest(), "strong_etag": etag}
    offsets = iter([0, 2, 4])
    delays = []

    class Interrupted(Response):
        def read(self, size):
            assert not target.exists()
            raise IncompleteRead(self.getvalue()[:2], size - 2)

    def opener(request, timeout):
        assert not target.exists()
        offset = next(offsets)
        reply = Interrupted(body[offset:]) if offset < 4 else Response(body[offset:])
        reply.headers = {"ETag": etag}
        if offset:
            assert request.get_header("Range") == f"bytes={offset}-"
            assert request.get_header("If-range") == etag
            reply.status = 206
            reply.headers["Content-Range"] = f"bytes {offset}-5/6"
        if offset == 4 and fault == "etag":
            reply.headers["ETag"] = '"changed"'
        if offset == 4 and fault == "range":
            reply.headers["Content-Range"] = "bytes 4-5/7"
        return reply

    if fault:
        with pytest.raises(ValueError, match="identity mismatch"):
            acquire(entry, tmp_path, len(body), opener=opener, sleep=delays.append)
        assert not list(tmp_path.iterdir())
    else:
        assert acquire(entry, tmp_path, len(body), opener=opener, sleep=delays.append) == 0
        assert target.read_bytes() == body
        assert list(tmp_path.iterdir()) == [target]
    assert list(offsets) == []
    assert delays == [1, 2]
