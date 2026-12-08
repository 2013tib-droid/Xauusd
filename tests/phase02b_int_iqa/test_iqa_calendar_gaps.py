"""IQA: celah akhir pekan, libur, maintenance harian, DST sesi, dan candle hilang.

Lapisan INT sengaja calendar-neutral. Tes ini mengunci dua hal: (1) tidak ada
bar yang dikarang di celah, (2) celah terjadwal TIDAK dapat dibedakan dari
data hilang — karena itu kompatibilitas kalender = NOT VERIFIED.
"""
from datetime import UTC, datetime, timedelta

import pytest
from _iqa_common import SHA
from _reference import random_ticks, tick_csv

from tools.phase02b_int.engine import engine_csv
from tools.phase02b_int.publication import build, publish

MIN = timedelta(minutes=1)


def session_ticks(segments, seed=0):
    ticks = []
    for i, (begin, minutes) in enumerate(segments):
        ticks += random_ticks(seed + i, begin, minutes, gap_prob=0)
    return ticks


def tick_inputs(tmp_path, receipt, ticks, name="t.csv"):
    path = tmp_path / name
    path.write_text(tick_csv(ticks))
    return [(path, receipt(path, "jforex", "dukascopy", "tick"))]


FRI = datetime(2024, 1, 5, 20, 0, tzinfo=UTC)   # Jumat
SUN_OPEN = datetime(2024, 1, 7, 23, 0, tzinfo=UTC)  # Minggu (perkiraan pembukaan musim dingin)


def test_weekend_gap_has_no_fabricated_bars_and_counts_as_missing(tmp_path, receipt):
    ticks = session_ticks([(FRI, 60), (SUN_OPEN, 30)])
    inputs = tick_inputs(tmp_path, receipt, ticks)
    start, as_of = FRI, SUN_OPEN + 30 * MIN
    details, output = build(inputs, start, as_of, SHA)
    m15 = [line for line in output["M15.jsonl"].splitlines()]
    assert len(m15) == 4 + 2
    grid = int((as_of - start) / (15 * MIN))
    q = details["quality"]["bars"]["M15"]
    assert q["closed_bars"] == 6 and q["missing_utc_grid_bars"] == grid - 6
    assert q["verified_complete_bars"] == 0
    assert details["transformation"]["calendar"] == "unverified"


def test_weekend_window_refused_by_engine_bridge(tmp_path, receipt):
    ticks = session_ticks([(FRI, 60), (SUN_OPEN, 30)])
    out = publish(tmp_path / "pub", tick_inputs(tmp_path, receipt, ticks),
                  FRI, SUN_OPEN + 30 * MIN, SHA)
    with pytest.raises(ValueError, match="uninterrupted"):
        engine_csv(out, synthetic_fixture=True)


@pytest.mark.parametrize("data_open_minute", [0, 5])
def test_limitation_session_open_bar_indistinguishable_from_outage(tmp_path, receipt,
                                                                    data_open_minute):
    """Maintenance harian 21:00–22:00 UTC (perkiraan). Jika tick pertama datang
    22:05, bar 22:00 ditandai is_complete=False — sama persis dengan outage."""
    open_at = datetime(2024, 1, 9, 22, 0, tzinfo=UTC) + data_open_minute * MIN
    ticks = session_ticks([(datetime(2024, 1, 9, 20, 0, tzinfo=UTC), 60), (open_at, 45 - data_open_minute)])
    details, output = build(tick_inputs(tmp_path, receipt, ticks),
                            datetime(2024, 1, 9, 20, tzinfo=UTC),
                            datetime(2024, 1, 9, 22, 45, tzinfo=UTC), SHA)
    import json
    bars = [json.loads(line) for line in output["M15.jsonl"].splitlines()]
    first_after = next(b for b in bars if b["bar_start_utc"].startswith("2024-01-09T22:00"))
    assert first_after["grid_complete"] is (data_open_minute == 0)
    assert first_after["is_complete"] is (None if data_open_minute == 0 else False)
    assert "quality_flags" not in first_after  # tak ada flag scheduled_closure/session_open


def test_holiday_full_day_absent_is_plain_missing(tmp_path, receipt):
    # 2024-12-25: hari libur; data 24 Des 20:00–21:00 lalu 26 Des 01:00–01:30.
    ticks = session_ticks([(datetime(2024, 12, 24, 20, tzinfo=UTC), 60),
                           (datetime(2024, 12, 26, 1, tzinfo=UTC), 30)])
    start, as_of = datetime(2024, 12, 24, 20, tzinfo=UTC), datetime(2024, 12, 26, 1, 30, tzinfo=UTC)
    details, _ = build(tick_inputs(tmp_path, receipt, ticks), start, as_of, SHA)
    q = details["quality"]["bars"]["M15"]
    assert q["missing_utc_grid_bars"] == int((as_of - start) / (15 * MIN)) - 6


@pytest.mark.parametrize("day", [datetime(2024, 3, 10, 5, tzinfo=UTC),   # DST AS mulai
                                 datetime(2024, 3, 31, 0, tzinfo=UTC),   # DST UE mulai
                                 datetime(2024, 11, 3, 5, tzinfo=UTC)])  # DST AS berakhir
def test_utc_grid_is_dst_invariant(tmp_path, receipt, day):
    ticks = session_ticks([(day, 180)])
    details, output = build(tick_inputs(tmp_path, receipt, ticks), day, day + 180 * MIN, SHA)
    assert details["quality"]["bars"]["M15"] == {
        "closed_bars": 12, "missing_utc_grid_bars": 0, "partial_grid_bars": 0,
        "verified_complete_bars": 0}
    assert details["quality"]["bars"]["M1"]["closed_bars"] == 180


def test_missing_minutes_inside_bar_never_carried_forward(tmp_path, receipt):
    ticks = [t for t in session_ticks([(FRI, 15)])
             if not (FRI + 4 * MIN).timestamp() * 1000 <= t[0] < (FRI + 9 * MIN).timestamp() * 1000]
    _, output = build(tick_inputs(tmp_path, receipt, ticks), FRI, FRI + 15 * MIN, SHA)
    import json
    m1 = [json.loads(line)["bar_start_utc"] for line in output["M1.jsonl"].splitlines()]
    assert len(m1) == 10
    bar = json.loads(output["M15.jsonl"])
    assert bar["observed_m1_count"] == 10 and bar["is_complete"] is False
