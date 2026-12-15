"""MAS-D: adaptor dataset ternormalisasi -> walk_forward.Input (fixture sintetis saja)."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from xauusd.research.market import Candle, Quote
from xauusd.research.phase03c.protocol import HOLDOUT_START, Blocked
from xauusd.research.phase03c.walk_forward import Input
from xauusd.research.phase03c.walk_forward_registry import scenario_inputs
from xauusd.research.synthetic import SCENARIOS, START
from xauusd.riset import masukan as MS

UTC = timezone.utc
ANCHOR = START - timedelta(weeks=120)  # 2023, di jendela validasi, sebelum holdout


def _d(x):
    return Decimal(str(x))


def ke_baris(rows, timeframe):
    """Serialisasi Input sintetis ke bentuk baris skema CANDLE/TICK data_pipeline."""
    lilin, tick = [], []
    for i, r in enumerate(rows):
        e = r.event
        if type(e) is Quote:
            tick.append({"timestamp_utc": e.timestamp, "bid": _d(e.bid), "ask": _d(e.ask),
                         "source_sequence": i, "provider": "SYNTH", "quality_flags": []})
        else:
            tf = int((e.closes_at - e.opens_at).total_seconds() // 60)
            lilin.append({"bar_start_utc": e.opens_at, "bar_end_utc": e.closes_at,
                          "available_at_utc": e.available_at, "timeframe_minutes": tf,
                          **{f"bid_{s}": _d(getattr(e.bid, s)) for s in MS.SISI},
                          **{f"ask_{s}": _d(getattr(e.ask, s)) for s in MS.SISI},
                          "is_complete": e.complete, "quality_flags": []})
    return lilin, tick


@pytest.mark.parametrize("tf", [5, 15])
@pytest.mark.parametrize("scenario", ["bullish_reclaim", "london_expansion"])
@pytest.mark.parametrize("resolution", ["tick", "M1"])
def test_paritas_dengan_input_sintetis(tf, scenario, resolution):
    asli = scenario_inputs(ANCHOR, tf, scenario=scenario, resolution=resolution)
    lilin, tick = ke_baris(asli, tf)
    hasil = MS.ke_input(lilin, tick, tf)
    assert hasil == sorted(asli, key=lambda r: r.order)
    assert MS.digest_masukan(hasil) == MS.digest_masukan(sorted(asli, key=lambda r: r.order))


def test_replay_03c_identik_lewat_adaptor():
    from xauusd.phase04.synthetic import _replay
    from xauusd.research.config import load_config as load_strategy
    from xauusd.research.phase03c.protocol import load_config
    from xauusd.phase04.synthetic import ROOT

    cfg = load_config()
    strat = load_strategy(ROOT / "configs" / cfg["strategy_config"])
    strategy = SCENARIOS["bullish_reclaim"][0]
    asli = scenario_inputs(ANCHOR, 15, scenario="bullish_reclaim")
    lewat = MS.ke_input(*ke_baris(asli, 15), 15)
    a = _replay(strat, cfg["execution"], 15, strategy, asli)
    b = _replay(strat, cfg["execution"], 15, strategy, lewat)
    assert a.trades == b.trades and a.trades
    assert a.events == b.events


def _lilin(start, **kw):
    row = {"bar_start_utc": start, "bar_end_utc": start + timedelta(minutes=15),
           "available_at_utc": start + timedelta(minutes=15), "timeframe_minutes": 15,
           "bid_open": 1800, "bid_high": 1801, "bid_low": 1799, "bid_close": 1800.5,
           "ask_open": 1800.2, "ask_high": 1801.2, "ask_low": 1799.2, "ask_close": 1800.7,
           "is_complete": True, "quality_flags": []}
    row.update(kw)
    return row


T0 = datetime(2023, 3, 1, 10, 0, tzinfo=UTC)


def test_holdout_ditolak_keras():
    with pytest.raises(Blocked, match="FINAL_HOLDOUT_LOCKED"):
        MS.ke_input([_lilin(HOLDOUT_START)], [], 15)
    with pytest.raises(Blocked):
        MS.ke_input([], [{"timestamp_utc": HOLDOUT_START, "bid": 1, "ask": 2, "source_sequence": 0}], 15)
    # Lilin terakhir sebelum holdout yang tersedia tepat di batas juga ditolak (bukan disaring).
    with pytest.raises(Blocked):
        MS.ke_input([_lilin(HOLDOUT_START - timedelta(minutes=15))], [], 15)
    with pytest.raises(Blocked):
        MS.ke_input([_lilin(T0)], [], 15, jendela=(T0, HOLDOUT_START + timedelta(days=1)))


@pytest.mark.parametrize("ubah, pesan", [
    (dict(ask_open=None), "tanpa sisi ask"),
    (dict(ask_low=1798.0), "ask < bid"),
    (dict(bid_high=1790.0), "tidak konsisten"),
    (dict(bid_open=float("nan")), "positif berhingga"),
    (dict(bid_open=True), "bukan angka"),
    (dict(timeframe_minutes=60), "bukan M1"),
    (dict(bar_start_utc=T0.replace(tzinfo=None)), "UTC eksplisit"),
    (dict(bar_start_utc=T0 + timedelta(minutes=5), bar_end_utc=T0 + timedelta(minutes=20),
          available_at_utc=T0 + timedelta(minutes=20)), "interval"),
])
def test_lilin_cacat_ditolak(ubah, pesan):
    with pytest.raises(ValueError, match=pesan):
        MS.ke_input([_lilin(T0, **ubah)], [], 15)


def test_lilin_berflag_tidak_lengkap():
    for flags, complete in (([], True), (["dst_transition"], True), (["calendar_unverified"], False),
                            (["partial_candle"], False)):
        (r,) = MS.ke_input([_lilin(T0, quality_flags=flags)], [], 15)
        assert r.event.complete is complete
    (r,) = MS.ke_input([_lilin(T0, is_complete=None)], [], 15)
    assert r.event.complete is False


def test_tick_urutan_dan_cacat():
    t = T0
    rows = [{"timestamp_utc": t, "bid": 1800.1, "ask": 1800.3, "source_sequence": 9},
            {"timestamp_utc": t, "bid": 1800.0, "ask": 1800.2, "source_sequence": 3}]
    a, b = MS.ke_input([], rows, 5)
    assert (a.event.bid, a.sequence, b.event.bid, b.sequence) == (1800.0, 0, 1800.1, 1)
    with pytest.raises(ValueError, match="ganda"):
        MS.ke_input([], rows + [dict(rows[0])], 5)
    with pytest.raises(ValueError, match="bid > ask"):
        MS.ke_input([], [{"timestamp_utc": t, "bid": 2, "ask": 1, "source_sequence": 0}], 5)
    with pytest.raises(ValueError, match="source_sequence"):
        MS.ke_input([], [{"timestamp_utc": t, "bid": 1, "ask": 2, "source_sequence": "0"}], 5)


def test_jendela_menyaring_menurut_waktu_tersedia():
    rows = [_lilin(T0 + timedelta(minutes=15 * i)) for i in range(4)]
    got = MS.ke_input(rows, [], 15, jendela=(T0 + timedelta(minutes=30), T0 + timedelta(minutes=60)))
    assert [r.available_at for r in got] == [T0 + timedelta(minutes=30), T0 + timedelta(minutes=45)]
    with pytest.raises(ValueError):
        MS.ke_input(rows, [], 7)


def test_digest_peka_perubahan_harga():
    a = MS.ke_input([_lilin(T0)], [], 15)
    b = MS.ke_input([_lilin(T0, bid_close=1800.51)], [], 15)
    assert MS.digest_masukan(a) != MS.digest_masukan(b)
    assert isinstance(a[0], Input) and type(a[0].event) is Candle
