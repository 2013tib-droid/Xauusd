"""Uji untuk briefing pra-entry (xauusd.brief, xauusd.macro, xauusd.brief_html)."""

from __future__ import annotations

import pandas as pd
import pytest

from xauusd import brief_html
from xauusd.brief import _blackout_status, build, contract_spec, drop_forming_bar
from xauusd.data import synthetic
from xauusd.engine import CONTRACT_SIZE, Backtest, Config, ideal_lot, size_position
from xauusd.macro import assess, conflicts, parse_macro
from xauusd.strategies import Breakout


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
