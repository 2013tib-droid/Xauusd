import gzip
import json
import zipfile

import pandas as pd

from scripts.audit_phase_02b_alt2 import OHLC
from scripts.audit_phase_02b_ev_r2 import BID, ASK, compare, audit_ev, gaps, verify_resampling


def test_ev_conflict_in_volume_quarantines_whole_minute(tmp_path):
    start = pd.Timestamp("2023-01-02", tz="UTC")
    base = dict(zip([*BID, *ASK, "v"], [1800] * 4 + [1800.5] * 4 + [1]))
    rows = [
        dict(base, ts=int(start.timestamp())),
        dict(base, ts=int(start.timestamp()), v=2),
        dict(base, ts=int(start.timestamp()) + 60),
        dict(base, ts=int(start.timestamp()) + 60),
        dict(base, ts=int(start.timestamp()) + 125),
        dict(base, ts=float(start.timestamp()) + 180.5),
    ]
    path = tmp_path / "ev.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("XAUUSD/2023.json.gz", gzip.compress(json.dumps(rows).encode()))
    metrics, clean = audit_ev(path, 1)
    assert metrics["conflicting_timestamps"] == 1
    assert metrics["identical_duplicate_extras"] == 1
    assert metrics["off_grid"] == 1
    assert metrics["bad_timestamp"] == 1
    assert list(clean.index) == [start + pd.Timedelta(minutes=1)]
    spans = gaps(clean.index, 1)
    assert {span["classification"] for span in spans} == {"UNKNOWN"}
    assert sum(span["unobserved_slots"] for span in spans) == 365 * 24 * 60 - 1


def test_comparison_excludes_nonconsecutive_returns():
    minutes = pd.date_range("2023-01-02", periods=5, freq="min", tz="UTC").delete(2)
    ev = pd.DataFrame({field: [10, 11, 99, 100] for field in OHLC}, index=minutes)
    other = ev + 1
    metrics = compare(ev, other, 1)
    assert metrics["jaccard"] == 1
    assert metrics["adjacent_common_returns"] == 2
    assert metrics["ohlc_mae_usd"] == dict.fromkeys(OHLC, 1)
    assert metrics["utc_day_boundaries"]["first"]["same_utc_minute"] == 1


def test_two_sided_prefix_and_missing_minute():
    minutes = pd.date_range("2023-01-01", periods=720, freq="min", tz="UTC").delete(300)
    frame = pd.DataFrame({field: 1800 for field in [*BID, *ASK]}, index=minutes)
    stats = verify_resampling(frame)
    assert stats["bid"] == stats["ask"]
    for interval in (5, 15, 60, 240):
        assert stats["bid"][str(interval)] == {
            "complete": 720 // interval - 1,
            "incomplete_excluded_by_asof": 1,
        }
