"""IQA: kebenaran agregasi M1/M5/M15 terhadap referensi independen.

Ekspektasi dihitung oleh ``_reference.reference_bars`` (iterasi grid UTC),
bukan oleh fungsi yang diuji.
"""
import random
from datetime import timedelta

import pytest
from _reference import (MIN, grid_floor, m1_csv, project, random_m1, random_ticks,
                        reference_bars, tick_csv)
from _iqa_common import START

from tools.phase02b_int.adapters import read_source
from tools.phase02b_int.aggregate import aggregate

TICK_KEYS = ["bar_start_utc", "bar_end_utc", "available_at_utc", "timeframe_minutes",
             "observed_m1_count", "expected_m1_count", "grid_complete", "is_complete",
             "tick_count", "tick_volume", "trade_volume", "constituents",
             *(f"{s}_{k}" for s in ("bid", "ask") for k in ("open", "high", "low", "close")),
             *(f"spread_{k}" for k in ("open", "close", "min", "max", "mean", "median"))]


def load_ticks(tmp_path, receipt, ticks, name="t.csv"):
    path = tmp_path / name
    path.write_text(tick_csv(ticks))
    rows, dups = read_source(path, receipt(path, "jforex", "dukascopy", "tick"))
    assert dups == 0 and rows
    return rows


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("frame", [1, 5, 15])
def test_tick_aggregation_matches_reference(tmp_path, receipt, seed, frame):
    # 2 jam melintasi tengah malam UTC; batas interval disisipi tick end-1ms dan end.
    origin = START - timedelta(hours=1)
    rows = load_ticks(tmp_path, receipt, random_ticks(seed, origin, 120))
    rng = random.Random(1000 + seed)
    start = origin + timedelta(milliseconds=rng.choice([0, 0, 1, 30_000, 7 * 60_000 + 1]))
    as_of = origin + timedelta(minutes=rng.randint(30, 120), milliseconds=rng.choice([0, 1, 59_999]))
    got = aggregate(rows, "tick", start, as_of, frame)
    want = reference_bars(rows, "tick", start, as_of, frame)
    assert [project(b, TICK_KEYS) for b in got] == want


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("frame", [1, 5, 15])
def test_m1_aggregation_matches_reference(tmp_path, receipt, seed, frame):
    origin = START - timedelta(minutes=47)
    path = tmp_path / "m1.csv"
    path.write_text(m1_csv(random_m1(seed, origin, 150, gap_prob=0.12)))
    rows, _ = read_source(path, receipt(path, "paired-m1-csv"))
    assert rows
    rng = random.Random(2000 + seed)
    start = origin + rng.choice([0, 1, 13]) * MIN
    as_of = origin + rng.randint(20, 150) * MIN + rng.choice([timedelta(0), timedelta(seconds=30)])
    keys = [k for k in TICK_KEYS if not k.startswith("spread_")]
    got = aggregate(rows, "m1", start, as_of, frame)
    want = reference_bars(rows, "m1", start, as_of, frame)
    assert [project(b, keys) for b in got] == [project(b, keys) for b in want]
    assert all(b[f"spread_{k}"] is None for b in got for k in ("open", "close", "mean"))


@pytest.mark.parametrize("seed", range(4))
def test_tick_m15_equals_tick_m1_reaggregated(tmp_path, receipt, seed):
    """Jalur tick→M15 langsung harus sama dengan tick→M1→M15 untuk harga dan hitungan."""
    rows = load_ticks(tmp_path, receipt, random_ticks(seed, START, 90))
    end = START + 90 * MIN
    m1 = aggregate(rows, "tick", START, end, 1)
    m15 = aggregate(rows, "tick", START, end, 15)
    for bar in m15:
        parts = [b for b in m1 if bar["bar_start_utc"] <= b["bar_start_utc"] < bar["bar_end_utc"]]
        for side in ("bid", "ask"):
            assert bar[f"{side}_open"] == parts[0][f"{side}_open"]
            assert bar[f"{side}_close"] == parts[-1][f"{side}_close"]
            assert bar[f"{side}_high"] == max(p[f"{side}_high"] for p in parts)
            assert bar[f"{side}_low"] == min(p[f"{side}_low"] for p in parts)
        assert bar["tick_count"] == sum(p["tick_count"] for p in parts)
        assert bar["observed_m1_count"] == len(parts)
        assert bar["spread_min"] == min(p["spread_min"] for p in parts)
        assert bar["spread_max"] == max(p["spread_max"] for p in parts)
        assert bar["constituents"] == [c for p in parts for c in p["constituents"]]


@pytest.mark.parametrize("seed", range(3))
def test_cutoff_prefix_invariance_every_minute(tmp_path, receipt, seed):
    """Tidak ada lookahead: hasil per cutoff = prefix hasil penuh, di setiap menit."""
    rows = load_ticks(tmp_path, receipt, random_ticks(seed, START, 60))
    full_end = START + 60 * MIN
    for frame in (1, 5, 15):
        full = aggregate(rows, "tick", START, full_end, frame)
        for k in range(1, 61):
            cut = START + k * MIN
            for jitter in (timedelta(0), timedelta(milliseconds=-1)):
                got = aggregate(rows, "tick", START, cut + jitter, frame)
                assert got == [b for b in full if b["bar_end_utc"] <= cut + jitter]
                assert all(b["available_at_utc"] <= cut + jitter for b in got)


def test_future_rows_cannot_change_closed_bars(tmp_path, receipt):
    ticks = random_ticks(3, START, 30)
    rows = load_ticks(tmp_path, receipt, ticks)
    cut = START + 15 * MIN
    base = aggregate(rows, "tick", START, cut, 15)
    from decimal import Decimal
    poison = ticks + [(int((cut + timedelta(minutes=40)).timestamp() * 1000),
                       Decimal("9999.00"), Decimal("9999.10"))]
    poisoned = load_ticks(tmp_path, receipt, poison, name="p.csv")
    again = aggregate(poisoned, "tick", START, cut, 15)
    strip = lambda bars: [{k: v for k, v in b.items() if k != "constituents"} for b in bars]
    assert strip(again) == strip(base)
    # Tick tepat di as_of (end eksklusif) tidak boleh masuk.
    edge = [r for r in rows if r["timestamp_utc"] < cut][-1]
    assert all(c[1] <= edge["source_sequence"] for c in base[0]["constituents"])


def test_m1_row_ending_after_cutoff_is_excluded(tmp_path, receipt):
    path = tmp_path / "m1.csv"
    path.write_text(m1_csv(random_m1(0, START, 16, gap_prob=0)))
    rows, _ = read_source(path, receipt(path, "paired-m1-csv"))
    # as_of 00:14:30 → bar M1 00:14 belum close, jadi bar M15 00:00 tidak boleh terbit.
    assert aggregate(rows, "m1", START, START + timedelta(minutes=14, seconds=30), 15) == []
    m1 = aggregate(rows, "m1", START, START + timedelta(minutes=14, seconds=30), 1)
    assert [b["bar_start_utc"] for b in m1] == [START + j * MIN for j in range(14)]


def test_incomplete_leading_interval_is_dropped_not_padded(tmp_path, receipt):
    rows = load_ticks(tmp_path, receipt, random_ticks(5, START, 45, gap_prob=0))
    bars = aggregate(rows, "tick", START + timedelta(minutes=7, seconds=30), START + 45 * MIN, 15)
    assert [b["bar_start_utc"] for b in bars] == [START + 15 * MIN, START + 30 * MIN]
    with pytest.raises(ValueError, match="minute-aligned"):
        aggregate([], "m1", START + timedelta(seconds=1), START + 15 * MIN, 15)


def test_partial_bar_flags_and_no_synthetic_fill(tmp_path, receipt):
    rows = load_ticks(tmp_path, receipt, random_ticks(9, START, 15, gap_prob=0.4))
    observed = {grid_floor(r["timestamp_utc"], 1) for r in rows}
    bar, = aggregate(rows, "tick", START, START + 15 * MIN, 15)
    assert bar["observed_m1_count"] == len(observed) < 15
    assert bar["grid_complete"] is False and bar["is_complete"] is False
    assert bar["tick_volume"] is None and bar["trade_volume"] is None
    m1 = aggregate(rows, "tick", START, START + 15 * MIN, 1)
    assert {b["bar_start_utc"] for b in m1} == observed  # tak ada menit yang dikarang


def test_complete_grid_is_never_claimed_complete(tmp_path, receipt):
    rows = load_ticks(tmp_path, receipt, random_ticks(2, START, 15, gap_prob=0))
    bar, = aggregate(rows, "tick", START, START + 15 * MIN, 15)
    assert bar["grid_complete"] is True and bar["is_complete"] is None
    assert bar["expected_tick_count"] is None


@pytest.mark.parametrize("frame", [2, 30, 60, 240])
def test_unsupported_frames_rejected(frame):
    with pytest.raises(ValueError):
        aggregate([], "tick", START, START + 240 * MIN, frame)


def test_non_increasing_input_rejected(tmp_path, receipt):
    rows = load_ticks(tmp_path, receipt, random_ticks(1, START, 5, gap_prob=0))
    assert len(rows) > 2
    with pytest.raises(ValueError, match="non-increasing"):
        aggregate(rows[::-1], "tick", START, START + 5 * MIN, 1)
