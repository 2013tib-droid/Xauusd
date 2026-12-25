"""Uji untuk briefing pra-entry (xauusd.brief, xauusd.macro, xauusd.brief_html)."""

from __future__ import annotations

from datetime import datetime

import numpy as np
import pandas as pd
import pytest

from xauusd import brief as brief_mod
from xauusd import brief_html
from xauusd.brief import _blackout_status, build, contract_spec, drop_forming_bar
from xauusd.data import add_session, synthetic
from xauusd.engine import CONTRACT_SIZE, Backtest, Config, ideal_lot, size_position
from xauusd.forward import Trade, audit, rr_nyata
from xauusd.indicators import atr
from xauusd.macro import assess, conflicts, parse_macro
from xauusd.strategies import Breakout
from xauusd.strategies.base import Strategy


# --------------------------------------------------------------------- makro
def test_parse_macro_reads_symbol_price_and_change():
    r = parse_macro("DXY=99.30:-0.25")
    assert (r.symbol, r.last, r.change_pct) == ("DXY", 99.30, -0.25)
    assert r.inverse is True


def test_parse_macro_rejects_garbage():
    with pytest.raises(ValueError, match="Format makro tidak dikenal"):
        parse_macro("DXY 99.30")


def test_unknown_symbol_falls_back_to_generic_inverse():
    r = parse_macro("XYZ=10:5")
    assert r.kind == "generic" and r.inverse is True


def test_dollar_and_yield_use_different_thresholds():
    """Perubahan 0,5% itu besar untuk DXY tapi biasa saja untuk yield."""
    assert parse_macro("DXY=99:0.5").magnitude == 2
    assert parse_macro("US10Y=4:0.5").magnitude == 0


def test_rising_dollar_pressures_gold():
    assert parse_macro("DXY=99:0.5").gold_score < 0


def test_falling_yield_supports_gold():
    assert parse_macro("US10Y=4:-2.5").gold_score > 0


def test_flat_instrument_contributes_nothing():
    assert parse_macro("DXY=99:0.05").gold_score == 0


def test_opposing_instruments_cancel_out():
    bias = assess([parse_macro("DXY=99:0.5"), parse_macro("US10Y=4:-2.5")])
    assert bias.score == 0 and bias.side == 0


def test_weak_macro_is_not_treated_as_conflict():
    """Noise harian tidak boleh membatalkan setup yang sah."""
    weak = assess([parse_macro("DXY=99:-0.2")])  # skor +1
    assert conflicts(weak, setup_side=-1) is False


def test_strong_opposing_macro_is_a_conflict():
    strong = assess([parse_macro("DXY=99:-0.5"), parse_macro("US10Y=4:-2.5")])
    assert strong.score >= 2
    assert conflicts(strong, setup_side=-1) is True
    assert conflicts(strong, setup_side=1) is False


def test_no_setup_means_no_conflict():
    strong = assess([parse_macro("DXY=99:-0.5")])
    assert conflicts(strong, setup_side=0) is False


# ------------------------------------------------------------------ blackout
CALENDAR = {
    "calendar": [
        {"when_utc": "2026-03-05 13:30", "event": "US CPI"},
        {"when_utc": "2026-03-05 18:00", "event": "FOMC", "before_min": 30, "after_min": 60},
    ]
}


def test_blackout_active_inside_window():
    status = _blackout_status(CALENDAR, pd.Timestamp("2026-03-05 13:20", tz="UTC"))
    assert status["is_blackout"] is True
    assert status["active"][0]["event"] == "US CPI"


def test_blackout_clear_outside_window():
    status = _blackout_status(CALENDAR, pd.Timestamp("2026-03-05 12:00", tz="UTC"))
    assert status["is_blackout"] is False
    assert status["upcoming"][0]["event"] == "US CPI"


def test_custom_window_is_honoured():
    """FOMC pakai 30 menit sebelum, bukan 15 — jadi 17:40 sudah blackout."""
    status = _blackout_status(CALENDAR, pd.Timestamp("2026-03-05 17:40", tz="UTC"))
    assert status["is_blackout"] is True
    assert status["active"][0]["event"] == "FOMC"


def test_blackout_ends_after_window():
    status = _blackout_status(CALENDAR, pd.Timestamp("2026-03-05 13:50", tz="UTC"))
    assert status["is_blackout"] is False


def test_upcoming_events_are_sorted_by_proximity():
    status = _blackout_status(CALENDAR, pd.Timestamp("2026-03-05 10:00", tz="UTC"))
    assert [e["event"] for e in status["upcoming"]] == ["US CPI", "FOMC"]


# --------------------------------------------------------------- bar berjalan
def test_forming_bar_is_dropped():
    df = synthetic(bars=200)
    last = df.index[-1]
    trimmed = drop_forming_bar(df, now=last + pd.Timedelta(minutes=5))
    assert trimmed.index[-1] == df.index[-2]


def test_closed_bar_is_kept():
    df = synthetic(bars=200)
    last = df.index[-1]
    kept = drop_forming_bar(df, now=last + pd.Timedelta(minutes=16))
    assert kept.index[-1] == last


# ------------------------------------------------------------------- sizing
@pytest.mark.parametrize("equity,risk_dist", [(1000, 5.0), (1000, 15.0), (5000, 3.7), (250, 20.0)])
def test_briefing_sizing_matches_backtester(equity, risk_dist):
    """Lot yang kamu lihat sebelum entry harus sama dengan yang diuji backtester."""
    cfg = Config(initial_equity=equity)
    bt = Backtest(synthetic(bars=300), Breakout(), cfg)
    assert bt._size(equity, risk_dist) == size_position(
        equity,
        risk_dist,
        risk_pct=cfg.risk_pct,
        min_lot=cfg.min_lot,
        undersized_policy=cfg.undersized_policy,
        cost_per_lot=cfg.commission_per_lot,
    )


def test_undersized_setup_is_flagged_not_hidden():
    """Setup yang tak terjangkau tetap ditampilkan, tapi ditandai tidak tradable."""
    lot, _ = size_position(1000, 15.0, risk_pct=1.0)
    assert lot == 0.0


# -------------------------------------------------------------------- build
def _brief_at(stamp: str, **kwargs):
    df = synthetic(bars=3000, seed=11).loc[:stamp]
    now = pd.Timestamp(stamp, tz="UTC") + pd.Timedelta(minutes=16)
    return build(df, now=now, **kwargs)


def test_build_reports_signal_on_last_closed_bar():
    b = _brief_at("2026-01-09 13:00")
    assert [s.strategy for s in b.setups] == ["breakout"]
    setup = b.setups[0]
    assert setup.side == -1
    assert setup.rr >= 1.5  # TRADING_PLAN §0: di bawah ini setup dibuang
    assert setup.sl > setup.entry_ref > setup.tp  # SELL: SL di atas, TP di bawah


def test_build_without_signal_returns_no_setup():
    assert _brief_at("2026-01-09 09:00").setups == []


def test_offsession_bar_raises_warning():
    b = _brief_at("2026-01-10 03:00")  # Sabtu
    assert any("luar jam sesi" in w for w in b.warnings)


def test_stale_data_raises_warning():
    df = synthetic(bars=500, seed=11)
    b = build(df, now=df.index[-1] + pd.Timedelta(hours=6))
    assert any("berumur" in w for w in b.warnings)


def test_macro_conflict_surfaces_as_warning():
    b = _brief_at(
        "2026-01-09 13:00",
        macro_readings=[parse_macro("DXY=99:-0.5"), parse_macro("US10Y=4:-2.5")],
    )
    assert any("Konteks melawan" in w for w in b.warnings)


def test_aligned_macro_produces_no_conflict_warning():
    b = _brief_at(
        "2026-01-09 13:00",
        macro_readings=[parse_macro("DXY=99:0.5"), parse_macro("US10Y=4:2.5")],
    )
    assert not any("Konteks melawan" in w for w in b.warnings)


def test_blackout_warning_wins_attention():
    b = _brief_at(
        "2026-01-09 13:00",
        news={"calendar": [{"when_utc": "2026-01-09 13:20", "event": "US CPI"}]},
    )
    assert any("BLACKOUT BERITA aktif" in w for w in b.warnings)


def test_key_levels_are_present():
    b = _brief_at("2026-01-09 13:00")
    assert {"swing_high", "swing_low", "round_above", "round_below"} <= set(b.levels)
    assert b.levels["round_below"] <= b.price <= b.levels["round_above"]


def test_brief_serialises_to_json():
    import json

    payload = json.loads(_brief_at("2026-01-09 13:00").to_json())
    assert payload["setups"][0]["strategy"] == "breakout"
    assert payload["bias"]["h4"] in (-1, 0, 1)


# --------------------------------------------------------------------- HTML
def test_html_renders_verdict_and_numbers():
    html = brief_html.render(_brief_at("2026-01-09 13:00"))
    assert "SELL — breakout" in html
    assert "Briefing XAUUSD M15" in html
    assert "<title>" in html


def test_html_says_no_setup_when_there_is_none():
    html = brief_html.render(_brief_at("2026-01-09 09:00"))
    assert "TIDAK ADA SETUP" in html


def test_headline_html_is_escaped():
    """Judul berita datang dari luar — tidak boleh bisa menyuntikkan markup."""
    b = _brief_at(
        "2026-01-09 13:00",
        news={"headlines": [{"title": "<script>alert(1)</script>", "source": "x"}]},
    )
    html = brief_html.render(b)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_headline_url_must_be_http():
    """URL non-http (mis. javascript:) tidak boleh jadi tautan."""
    b = _brief_at(
        "2026-01-09 13:00",
        news={"headlines": [{"title": "klik", "url": "javascript:alert(1)"}]},
    )
    html = brief_html.render(b)
    assert "javascript:alert(1)" not in html


# ------------------------------------------------- spesifikasi kontrak (§3.2)
SETUP_BAR = "2026-01-09 13:00"  # breakout SELL, jarak SL ~3,63


@pytest.mark.parametrize("equity,risk_dist", [(1000, 5.0), (1000, 15.0), (100, 12.0), (250, 20.0)])
def test_contract_size_default_keeps_standard_behaviour(equity, risk_dist):
    """Parameter baru tidak boleh mengubah hasil pemanggil lama."""
    assert size_position(equity, risk_dist, cost_per_lot=7.0) == size_position(
        equity, risk_dist, cost_per_lot=7.0, contract_size=CONTRACT_SIZE
    )


def test_cent_contract_makes_small_account_fit():
    """$100, SL $15, risiko 1%: standar tak terjangkau, cent (1 oz/lot) muat."""
    assert size_position(100, 15.0, cost_per_lot=7.0) == (0.0, 0.0)
    lot, risk = size_position(100, 15.0, cost_per_lot=0.07, contract_size=1.0)
    assert lot == pytest.approx(0.06)
    assert risk == pytest.approx(0.06 * (15.0 + 0.07))
    assert risk <= 1.0  # risiko 1% dari $100 tidak terlampaui


def test_ideal_lot_is_the_unrounded_size_position_lot():
    raw = ideal_lot(1000, 15.0, 1.0, cost_per_lot=7.0)
    assert raw == pytest.approx(10 / 1507)
    lot, _ = size_position(
        1000, 15.0, cost_per_lot=7.0, min_lot=1e-6, lot_step=1e-6
    )
    assert lot == pytest.approx(raw, abs=1e-6) and lot <= raw


def test_contract_spec_presets_and_overrides():
    std = contract_spec("standard")
    assert (std.contract_size, std.min_lot, std.lot_step) == (100.0, 0.01, 0.01)
    assert std.commission_per_lot == Config.commission_per_lot

    cent = contract_spec("cent")
    assert cent.contract_size == 1.0 and cent.is_preset_cent
    assert cent.commission_per_lot == pytest.approx(0.07)  # diskalakan per oz

    custom = contract_spec("cent", contract_size=0.1, min_lot=0.1, lot_step=0.1, commission_per_lot=0)
    assert (custom.contract_size, custom.min_lot, custom.lot_step) == (0.1, 0.1, 0.1)
    assert custom.commission_per_lot == 0 and not custom.is_preset_cent


@pytest.mark.parametrize(
    "kwargs",
    [
        {"account_type": "mini"},
        {"contract_size": 0},
        {"min_lot": -0.01},
        {"min_lot": 0.015, "lot_step": 0.01},
        {"commission_per_lot": -1},
    ],
)
def test_contract_spec_rejects_bad_values(kwargs):
    with pytest.raises(ValueError):
        contract_spec(**kwargs)


def test_briefing_sizing_goes_through_engine_with_contract():
    """Lot di briefing = size_position dengan spesifikasi kontrak yang sama."""
    contract = contract_spec("cent")
    setup = _brief_at(SETUP_BAR, equity=100, contract=contract).setups[0]
    assert (setup.lot, setup.risk_usd) == size_position(
        100,
        setup.risk_dist,
        min_lot=contract.min_lot,
        lot_step=contract.lot_step,
        cost_per_lot=contract.commission_per_lot + contract.spread * contract.contract_size,
        contract_size=contract.contract_size,
    )


def test_standard_100_usd_setup_is_unaffordable_with_real_min_lot_risk():
    b = _brief_at(SETUP_BAR, equity=100)
    s = b.setups[0]
    assert not s.affordable and not s.tradable and s.lot == 0
    assert s.lot_raw < s.min_lot == 0.01
    _, expected = size_position(
        100, s.risk_dist, risk_pct=0.0, undersized_policy="min", cost_per_lot=7.0 + 0.25 * 100
    )
    assert s.min_lot_risk_usd == pytest.approx(expected)
    assert s.min_lot_risk_pct == pytest.approx(expected / 100 * 100)
    assert s.min_lot_risk_pct > b.risk_pct
    assert any("TIDAK TERJANGKAU" in n for n in s.notes)


def test_forcing_min_lot_does_not_make_setup_affordable():
    """--undersized min tidak boleh mengubah verdikt jadi BUY/SELL (risiko naik)."""
    b = _brief_at(SETUP_BAR, equity=100, undersized="min")
    s = b.setups[0]
    assert s.lot == 0.01 and not s.affordable and not s.tradable
    html = brief_html.render(b)
    assert "TIDAK TERJANGKAU" in html
    assert "SELL — breakout" not in html


def test_cent_100_usd_setup_is_affordable():
    b = _brief_at(SETUP_BAR, equity=100, contract=contract_spec("cent"))
    s = b.setups[0]
    assert s.affordable and s.tradable and s.lot >= s.min_lot
    assert s.risk_usd / b.equity * 100 <= b.risk_pct
    assert any("ILUSTRASI" in w for w in b.warnings)


def test_cent_with_broker_contract_size_drops_illustration_warning():
    b = _brief_at(SETUP_BAR, equity=100, contract=contract_spec("cent", contract_size=1.0))
    assert not any("ILUSTRASI" in w for w in b.warnings)


def test_html_shows_affordability_numbers():
    b = _brief_at(SETUP_BAR, equity=100)
    s = b.setups[0]
    html = brief_html.render(b)
    for label in ("Lot dihitung", "Lot minimum", "Terjangkau", "Risiko di min lot", "Akun & kontrak"):
        assert label in html
    assert "ADA SETUP, TAPI TIDAK TERJANGKAU" in html
    assert f"{s.lot_raw:.4f}" in html
    assert f"{s.min_lot_risk_pct:.2f}%" in html


def test_html_cent_account_is_labelled():
    b = _brief_at(SETUP_BAR, equity=100, contract=contract_spec("cent"))
    html = brief_html.render(b)
    assert "Cent / micro" in html and "USC" in html
    assert "SELL — breakout" in html


def test_json_carries_contract_and_affordability():
    import json

    b = _brief_at(SETUP_BAR, equity=100, contract=contract_spec("cent"))
    payload = json.loads(b.to_json())
    assert payload["account"]["contract"]["contract_size"] == 1.0
    assert payload["setups"][0]["affordable"] is True


def test_now_cli_applies_contract_options(tmp_path, capsys):
    from xauusd import now as now_cli

    df = synthetic(bars=3000, seed=11).loc[:SETUP_BAR]
    csv = tmp_path / "m15.csv"
    df.rename_axis("datetime").to_csv(csv)
    out = tmp_path / "b.html"
    stamp = (pd.Timestamp(SETUP_BAR) + pd.Timedelta(minutes=16)).isoformat()
    base = ["--data", str(csv), "--now", stamp, "--equity", "100", "--out", str(out)]

    assert now_cli.main(base) == 0
    assert "TIDAK TERJANGKAU" in capsys.readouterr().out

    assert now_cli.main(base + ["--account-type", "cent", "--contract-size", "1"]) == 0
    printed = capsys.readouterr().out
    assert "Akun cent: 1 oz/lot" in printed and "TIDAK TERJANGKAU" not in printed
    assert "Cent / micro" in out.read_text(encoding="utf-8")

    assert now_cli.main(base + ["--min-lot", "0.015"]) == 2


def test_briefing_budgets_spread_so_real_risk_stays_within_target():
    """Finalisasi D: close M15 = bid; entry BUY di ask. Spread wajib masuk anggaran."""
    contract = contract_spec()
    assert contract.spread == 0.25 and contract.cost_per_lot == pytest.approx(7.0 + 25.0)
    for equity in (1000, 2500, 10_000):
        for s in _brief_at(SETUP_BAR, equity=equity).setups:
            if s.lot:
                real = s.lot * (s.risk_dist * 100 + 7.0 + 0.25 * 100)
                assert real <= equity * 1.0 / 100 + 1e-9
    # SL 9,8 pada USD 1.000: tanpa spread 0,01 lot "muat" (9,87), padahal risiko riil
    # BUY = 9,8 + 0,25 spread + komisi = 10,12 > 10. Dengan spread: tidak terjangkau.
    assert size_position(1000, 9.8, cost_per_lot=7.0)[0] == 0.01
    assert size_position(1000, 9.8, cost_per_lot=contract.cost_per_lot) == (0.0, 0.0)
    with pytest.raises(ValueError):
        contract_spec(spread=-0.1)
    assert "spread" in contract_spec(spread=0.4).overridden


# ------------------------------- entry, TP dan RR dari harga eksekusi (syarat IQA 3 di #209)
class _Tetap(Strategy):
    """Strategi palsu: satu setup di bar terakhir (atau `bar`), harga ditentukan tes."""

    def __init__(self, side, sl, tp, tp_rr=np.nan, tp_level=np.nan, bar=-1):
        self.bar = bar
        self.nilai = dict(side=side, sl=sl, tp=tp, tp_rr=tp_rr, tp_level=tp_level)

    def generate(self, df):
        sig = self.empty_signals(df).assign(tp_rr=np.nan, tp_level=np.nan)
        for kolom, nilai in self.nilai.items():
            sig.loc[df.index[self.bar], kolom] = nilai
        return sig


def _setup(monkeypatch, *args, close=4000.0, spread=0.25, equity=10_000, name="smc", **kwargs):
    monkeypatch.setitem(brief_mod.REGISTRY, name, lambda: _Tetap(*args, **kwargs))
    df = synthetic(bars=200, seed=11)
    df.loc[df.index[-1], ["open", "high", "low", "close"]] = close
    b = build(df, strategies=[name], equity=equity, contract=contract_spec(spread=spread),
              now=df.index[-1] + pd.Timedelta(minutes=16))
    return b, b.setups[0]


def _jurnal(s) -> Trade:
    """Setup briefing ditulis ke jurnal dengan harga dua desimal, seperti yang terlihat di halaman."""
    return Trade(baris=1, waktu=datetime(2026, 1, 7, 20, 0), sesi="ny", strategi=s.strategy, arah=s.side,
                 bias_h4="bull", bias_h1="bull", entry=float(f"{s.entry_ref:.2f}"), sl=float(f"{s.sl:.2f}"),
                 tp=float(f"{s.tp:.2f}"), lot=max(s.lot, 0.01), risiko_usd=1e6, hasil_r=0.0, checklist=True)


def test_contoh_iqa_smc_buy_ditandai_lewati(monkeypatch):
    """SL $10, spread 0,25: briefing lama menulis RR 1,50, nyatanya 14,75 / 10,25 = 1,44."""
    b, s = _setup(monkeypatch, 1, 3990.0, 4015.0)
    assert (s.entry_ref, s.tp, s.risk_dist) == (4000.25, 4015.0, 10.25)
    assert s.rr == pytest.approx(14.75 / 10.25)
    assert s.affordable and not s.rr_ok and not s.tradable
    assert any("LEWATI" in n and "1.44" in n for n in s.notes)
    html = brief_html.render(b)
    assert "TIDAK SAH DARI HARGA ENTRY — LEWATI" in html and "1.44 — lewati" in html
    assert "BUY — smc" not in html
    # SELL masuk di bid, jadi cermin setup yang sama tetap sah.
    b, s = _setup(monkeypatch, -1, 4010.0, 3985.0)
    assert (s.entry_ref, s.rr, s.rr_ok, s.tradable) == (4000.0, 1.5, True, True)
    assert "SELL — smc" in brief_html.render(b)


def test_batas_rr_tepat_dan_satu_sen_di_bawahnya(monkeypatch):
    """Entry 4000,25 dan jarak SL 10,25: TP tepat 1,5R = 4015,625, jadi 4015,63 lolos dan 4015,62 tidak."""
    assert _setup(monkeypatch, 1, 3990.0, 4015.63)[1].rr_ok
    assert not _setup(monkeypatch, 1, 3990.0, 4015.62)[1].rr_ok
    assert _setup(monkeypatch, 1, 3990.25, 4015.25)[1].rr == 1.5
    # TP level dibulatkan mendekat ke entry, tidak pernah menjauh sampai jadi lolos.
    s = _setup(monkeypatch, 1, 3990.0, 4015.628)[1]
    assert s.tp == 4015.62 and not s.rr_ok


def test_tp_kelipatan_rr_mengikuti_entry(monkeypatch):
    b, s = _setup(monkeypatch, 1, 3990.0, 4015.0, tp_rr=1.5, name="breakout")
    assert (s.entry_ref, s.tp) == (4000.25, 4015.63) and s.rr >= 1.5 and s.tradable
    assert "BUY — breakout" in brief_html.render(b)
    # Swing yang lebih jauh tetap dipakai, yang lebih dekat tidak.
    assert _setup(monkeypatch, 1, 3990.0, 4015.0, tp_rr=1.5, tp_level=4030.0, name="trend")[1].tp == 4030.0
    assert _setup(monkeypatch, 1, 3990.0, 4015.0, tp_rr=1.5, tp_level=4010.0, name="trend")[1].tp == 4015.63


def test_sl_yang_sudah_tersentuh_spread_ditandai_lewati(monkeypatch):
    b, s = _setup(monkeypatch, -1, 4000.4, 3990.0, spread=0.5)
    assert not s.rr_ok and not s.tradable and any("SL sudah tersentuh" in n for n in s.notes)
    assert "SL sudah tersentuh" in brief_html.render(b)


@pytest.mark.parametrize("side,sl,tp", [(1, 3990.0, 4030.0), (-1, 4010.0, 3970.0)])
def test_spread_dianggarkan_sekali_di_sizing(monkeypatch, side, sl, tp):
    """Lot sama dengan sebelum perbaikan: jarak close-SL ditambah spread dan komisi, tidak dua kali."""
    _, s = _setup(monkeypatch, side, sl, tp)
    assert (s.lot, s.risk_usd) == pytest.approx(size_position(10_000, 10.0, cost_per_lot=7.0 + 25.0))


@pytest.mark.parametrize("spread", [0.0, 0.25, 0.375, 1.0])
def test_rr_briefing_sama_dengan_forward(monkeypatch, spread):
    """Syarat IQA 3: RR di briefing = RR yang dihitung forward.py dari harga yang tertulis di halaman."""
    rng = np.random.default_rng(20261224)
    lewati = 0
    for _ in range(60):
        side = int(rng.choice([-1, 1]))
        jarak = rng.uniform(2, 15)
        close = round(rng.uniform(1800, 4500), 2)
        rr = np.nan if rng.random() < 0.6 else 1.5
        _, s = _setup(monkeypatch, side, close - side * jarak, close + side * jarak * rng.uniform(1.5, 1.7),
                      tp_rr=rr, close=close, spread=spread)
        t = _jurnal(s)
        assert rr_nyata(t) == pytest.approx(s.rr, abs=1e-6)
        audit([t], tahap="demo")
        assert any(p.startswith("§5 RR") for p in t.pelanggaran) == (not s.rr_ok)
        assert s.rr_ok or np.isnan(rr)
        lewati += not s.rr_ok
    assert lewati > 0 or spread == 0


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("jarak_tp,tp_rr,jarak_level", [
    (15.0, np.nan, np.nan),   # smc 1,5R dari close: BUY gagal sesudah spread, SELL lolos
    (16.0, np.nan, np.nan),
    (15.0, 1.5, np.nan),      # breakout
    (15.0, 1.5, 30.0),        # trend dengan swing yang lebih jauh
])
def test_briefing_sama_dengan_engine(monkeypatch, side, jarak_tp, tp_rr, jarak_level):
    """Bila bar berikutnya dibuka tepat di close, engine memakai entry, TP dan putusan RR yang sama."""
    close = 4000.0
    argumen = (side, close - side * 10, close + side * jarak_tp, tp_rr, close + side * jarak_level)
    _, s = _setup(monkeypatch, *argumen, close=close)

    df = synthetic(bars=200, seed=11).loc[:"2026-01-06 13:15"]  # 20:15 WIB, sesi NY
    df.iloc[-2:, df.columns.get_indexer(["open", "high", "low", "close"])] = close
    trades = Backtest(df, _Tetap(*argumen, bar=-2), Config(initial_equity=10_000)).run().trades
    assert bool(trades) == s.rr_ok
    for t in trades:
        assert t.entry == pytest.approx(s.entry_ref) and t.tp == pytest.approx(s.tp, abs=0.01)


def test_setup_buy_breakout_dan_trend_punya_rr_nyata_minimal_satu_setengah():
    """Sebelum perbaikan, hampir semua setup BUY breakout dan trend punya RR nyata di bawah 1,5."""
    df = synthetic(bars=9000, seed=5).round(2)
    siap = add_session(df)
    siap["atr"] = atr(siap, 14)
    buy = 0
    for name in ("breakout", "trend"):
        for i in np.flatnonzero(brief_mod.REGISTRY[name]().generate(siap)["side"].to_numpy() == 1)[:6]:
            s = build(df.iloc[: i + 1], strategies=[name], now=df.index[i]).setups[0]
            assert s.entry_ref == pytest.approx(df["close"].iat[i] + 0.25)
            assert s.rr_ok and rr_nyata(_jurnal(s)) >= 1.5 - 1e-9
            buy += 1
    assert buy >= 6


# ------------------------------------- petunjuk saat entry (syarat K2 review #216, keputusan owner 25 Des)
def _sekitar_4000() -> pd.DataFrame:
    """Data yang harganya digeser supaya bar sinyal (bar ke-2 dari akhir) close di 4.000 dengan ATR wajar."""
    df = synthetic(bars=200, seed=11).loc[:"2026-01-06 13:15"]  # bar entry 20:15 WIB, sesi NY
    kolom = ["open", "high", "low", "close"]
    df[kolom] += 4000.0 - df["close"].iat[-2]
    return df


def _entry_manual(monkeypatch, name, side, tp_level=np.nan, equity=10_000):
    argumen = (side, 4000.0 - side * 10, 4000.0 + side * 15, 1.5, tp_level)
    strategi = lambda bar: type("_Gap", (_Tetap,), {"entry_gap_limited": True})(*argumen, bar=bar)  # noqa: E731
    monkeypatch.setitem(brief_mod.REGISTRY, name, lambda: strategi(-1))
    df = _sekitar_4000()
    b = build(df.iloc[:-1], strategies=[name], equity=equity, now=df.index[-1] + pd.Timedelta(minutes=1))

    def engine(bid):
        nyata = df.copy()
        nyata.iloc[-1, nyata.columns.get_indexer(["open", "high", "low", "close"])] = bid
        return Backtest(nyata, strategi(-2), Config(initial_equity=equity)).run().trades

    return b, b.setups[0], engine


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("name,swing", [("breakout", np.nan), ("trend", 16.0), ("trend", 30.0)])
def test_petunjuk_entry_sama_dengan_backtester(monkeypatch, name, swing, side):
    """Di seluruh rentang bid engine masuk dengan TP yang sama; satu sen di luarnya, engine melewati."""
    b, s, engine = _entry_manual(monkeypatch, name, side, 4000.0 + side * swing)
    batas = 0.3 * b.atr14
    assert 0.1 < batas and s.bid_min == pytest.approx(4000 - batas, abs=0.01)
    assert s.bid_max == pytest.approx(4000 + batas, abs=0.01)
    assert not engine(round(s.bid_min - 0.01, 2)) and not engine(round(s.bid_max + 0.01, 2))
    for bid in (s.bid_min, 3999.9, 4000.0, 4000.1, s.bid_max):
        (t,) = engine(bid)
        entry = round(bid + (0.25 if side > 0 else 0), 2)
        # TP dihitung seperti yang diminta petunjuk: 1,5 x jarak entry-SL, dibulatkan menjauh ke 0,01.
        tp = brief_mod._sen(entry + side * 1.5 * side * (entry - s.sl), side)
        if np.isfinite(swing):
            tp = side * max(side * tp, side * (4000.0 + side * swing))
        assert t.entry == pytest.approx(entry) and t.tp == pytest.approx(tp, abs=0.01 + 1e-9)
        manual = _jurnal(s)
        manual.entry, manual.tp = entry, tp
        audit([manual], tahap="demo")
        assert not any(p.startswith(("§3.4", "§5 RR")) for p in manual.pelanggaran)
    teks = " ".join(s.entry_rules)
    assert f"{s.bid_min:,.2f} dan {s.bid_max:,.2f}" in teks and "TP dari harga entry nyata" in teks
    assert ("entry + 1.5 × (entry − SL)" if side > 0 else "entry − 1.5 × (SL − entry)") in teks
    assert ("swing" in teks) == np.isfinite(swing)


@pytest.mark.parametrize("side", [1, -1])
def test_lot_petunjuk_aman_sampai_batas_terjauh(monkeypatch, side):
    b, s, _ = _entry_manual(monkeypatch, "breakout", side, equity=100_000)
    lot = float(next(r for r in s.entry_rules if "lot, bukan" in r).split("pakai ")[1].split(" lot")[0])
    entry = s.bid_max + 0.25 if side > 0 else s.bid_min
    per_lot = side * (entry - s.sl) * 100 + 7 + (25 if side < 0 else 0)
    assert lot < s.lot and lot * per_lot <= 1000 + 1e-6 < s.lot * per_lot
    assert (lot + 0.01) * per_lot > 1000


def test_petunjuk_entry_smc_dan_setup_lewati(monkeypatch):
    s = _setup(monkeypatch, 1, 3990.0, 4030.0)[1]
    assert s.bid_min is None and s.bid_max is None and len(s.entry_rules) == 1
    assert "level tetap" in s.entry_rules[0] and "RR" in s.entry_rules[0]
    b, s = _setup(monkeypatch, 1, 3990.0, 4015.0)  # RR nyata 1,44
    assert not s.rr_ok and s.entry_rules == [] and "<li>" not in brief_html.render(b)
    assert _setup(monkeypatch, 1, 3990.0, 4030.0, equity=100)[1].entry_rules == []  # tidak terjangkau


def test_petunjuk_entry_tampil_di_html_terminal_dan_json(monkeypatch, tmp_path, capsys):
    import html as html_mod
    import json

    from xauusd import now as now_cli

    b, s, _ = _entry_manual(monkeypatch, "breakout", 1, equity=100_000)
    halaman = html_mod.unescape(brief_html.render(b))
    assert len(s.entry_rules) == 3 and all(r in halaman for r in s.entry_rules)
    assert json.loads(b.to_json())["setups"][0]["entry_rules"] == s.entry_rules

    df = _sekitar_4000().iloc[:-1]
    df.rename_axis("datetime").to_csv(tmp_path / "m15.csv")
    stamp = (df.index[-1] + pd.Timedelta(minutes=16)).isoformat()
    assert now_cli.main(["--data", str(tmp_path / "m15.csv"), "--now", stamp, "--strategy", "breakout",
                         "--equity", "100000", "--out", str(tmp_path / "b.html")]) == 0
    printed = capsys.readouterr().out
    assert all(r in printed for r in s.entry_rules)
