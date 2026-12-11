"""Pengujian Q12. Seluruh harga, profil, dan klaim provenance bersifat sintetis."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pytest

from test_phase04_bridge import QUOTES, T0, _account, _convert
from test_q3_independent import SPEC, opportunity
from xauusd import forward
from xauusd.phase04.bridge import count_nights
from xauusd.research.market import Quote
from xauusd.smallcap import run as smallcap_run
from xauusd.smallcap.bootstrap import block_indices, probability
from xauusd.smallcap.kelayakan import CAPITAL_LADDER, evaluate_profile
from xauusd.smallcap.run import evaluate
from xauusd.smallcap.simulate import simulate
from xauusd.smallcap.spec import Stress
from xauusd.smallcap.units import to_arrays, units_digest


RATES = (0.005, 0.01, 0.02, 0.03, 0.05, 0.07)


@pytest.mark.parametrize("contract", [100, 10, 1], ids=["Standard", "Micro", "Cent"])
@pytest.mark.parametrize("equity", CAPITAL_LADDER)
def test_matriks_sintetis(contract, equity):
    spec = replace(SPEC, contract_size=contract, commission_per_lot_side=0,
                   slippage=0, max_lot=0.0995)
    profile = evaluate_profile("sintetis", spec.to_dict(), equity, [12, 21], .30, 2000)
    assert profile["qualified"] is False
    for row in profile["rows"]:
        stop, rate = row["stop_usd_per_oz"], row["rate"]
        assert rate in RATES
        cost = (Decimal(stop) + Decimal(".30")) * contract
        budget = Decimal(equity) * Decimal(str(rate))
        expected = min(99, int(budget // (cost * Decimal(".001"))))
        expected = 0 if expected < 10 else expected / 1000
        assert row["lots"] == expected
        assert row["required_equity_usd"] == pytest.approx(float(cost * Decimal(".01") / Decimal(str(rate))))
        unit = opportunity(stop, -1, entry_spread=.6, exit_spread=.6,
                           adverse_spread=.6, favorable_spread=.6)
        for policy in ("fixed", "adaptive"):
            result = simulate(to_arrays([unit]), np.array([[0]]), spec, rate, policy, Stress(), equity)
            assert result["lots"][0, 0] == expected
            assert result["terminal"][0] == pytest.approx(equity - 1.6 * contract * expected)


@pytest.mark.parametrize("financing", [-10, 10])
def test_biaya_stress_dan_gap(financing):
    spec = replace(SPEC, leverage=200, financing_per_lot_night=financing)
    unit = opportunity(2, -7, nights=3, carry_nights=1, exit_reason="STOP")
    stress = Stress(spread=1.5, slippage=2, commission=1.5, leverage=.5)
    arr = to_arrays([unit])
    cost = Fraction("2.275") * 100 + 15 + max(financing, 0)
    lot = (Fraction(7) // (cost / 1000)) / 1000
    result = simulate(arr, np.array([[0]]), spec, .07, "fixed", stress)
    assert result["lots"][0, 0] == lot
    assert result["terminal"][0] == pytest.approx(100 - (735 + 15 + 3 * financing) * lot)
    assert result["loss_pct"][0, 0] > 7
    assert bool(result["censored"][0]) == (financing > 0)
    too_little_margin = simulate(arr, np.array([[0]]), replace(spec, leverage=10), .07, "fixed", stress)
    assert too_little_margin["skips"]["MARGIN"][0] == 1


def test_ruin_dan_monte_carlo():
    unit = opportunity(2, -70, exit_reason="STOP")
    spec = replace(SPEC, leverage=100, stop_out_level=30)
    segments = [0] * 3 + [1] * 4
    indices = block_indices(segments, 10_000)
    assert np.array_equal(indices, block_indices(segments, 10_000))
    for start in (0, 5):
        lo = np.where(indices[:, start] < 3, 0, 3)
        length = np.where(lo == 0, 3, 4)
        for offset in range(min(5, 7 - start)):
            assert np.all(indices[:, start + offset] == lo + (indices[:, start] - lo + offset) % length)
    result = simulate(to_arrays([unit] * 7), indices, spec, .05, "adaptive", Stress())
    assert np.all(result["ruin"] & result["hit50"] & result["stop_out"])
    assert np.all(result["skips"]["RUINED"] == 6)
    p = probability(result["ruin"], result["censored"])
    assert p["bound_low"] == p["bound_high"] == 1
    assert .999 < p["wilson95"][0] < 1


def test_bridge_offset_waktu_dan_quote_masa_depan():
    base, ledger = _convert(_account())
    account = _account()
    offset = timezone(timedelta(hours=7))
    for event in account.events:
        for key in ("observed_at", "signal_timestamp"):
            if key in event:
                event[key] = datetime.fromisoformat(event[key]).astimezone(offset).isoformat()
    future = Quote(T0 + timedelta(minutes=31), 80, 120)
    units, actual = _convert(account, [*QUOTES, future])
    assert units == base
    assert actual.sources == ledger.sources
    wed = datetime(2026, 12, 9, 22, tzinfo=timezone.utc)
    assert count_nights(wed - timedelta(seconds=1), wed, rollover_hour_utc=22, triple_weekday=2) == 3
    assert count_nights(wed, wed + timedelta(seconds=1), rollover_hour_utc=22, triple_weekday=2) == 0


@pytest.mark.parametrize("metadata", [None, {"jendela": "HOLDOUT"},
                                     {"jendela": "DEVELOPMENT", "sha256": "0" * 64}])
def test_forward_api_fail_closed(metadata):
    with pytest.raises(forward.JurnalError):
        forward.evaluasi([], strategi="trend", tahap="demo", acuan={"data": metadata}, equity_awal=100)


@pytest.mark.parametrize("gerbang_03c_dibuka", [False, True])
def test_manifest_yang_dibuat_sendiri_ditolak(monkeypatch, gerbang_03c_dibuka):
    if gerbang_03c_dibuka:
        monkeypatch.setattr(smallcap_run, "qualification_gate", lambda _: None)
    units = [opportunity(12, 1)]
    spec = replace(SPEC, qualified=True, source="klaim sintetis", effective_date="2026-12-01")
    declaration = dict(units_sha256=units_digest(units), spec_sha256=spec.digest(),
                       data_source="fixture sintetis", reviewer="pemanggil",
                       reviewer_independent=True, reviewed_at="2026-12-01",
                       effective_date="2026-12-01", phase04_authorization="klaim sintetis")
    with pytest.raises(PermissionError, match="BLOCKED"):
        evaluate(units, spec, units_qualified=True, manifest=declaration, paths=1)


def test_tangga_modal_pada_ambang_eksak():
    profile = dict(contract_size=1, min_lot=.01, lot_step=.001,
                   commission_per_lot_side=0, financing_per_lot_night=0)
    result = evaluate_profile("sintetis", profile, 100, [49.7], .3)
    row = next(r for r in result["rows"] if r["rate"] == .005)
    assert row["min_lot_fits"]
    assert row["smallest_ladder_rung"] == 100


def test_jurnal_short_dan_loss_diselesaikan_di_minggu_berikutnya():
    friday = datetime(2026, 12, 4, 15)
    monday = datetime(2026, 12, 7, 15)
    trade = forward.Trade(
        baris=2, waktu=friday, sesi="london", strategi="trend",
        arah=-1, bias_h4="bearish", bias_h1="bearish", entry=2000,
        sl=2003, tp=1994, lot=.01, risiko_usd=4, hasil_r=-4, checklist=True,
        trade_id="short", exit_time=monday, exit_fill=2015.5,
        commission_usd=.75, financing_usd=-.25,
        planned_execution_cost_usd=.75, planned_financing_usd=.25,
    )
    long = replace(
        trade, baris=3, waktu=monday + timedelta(minutes=1), arah=1,
        sl=1997, tp=2006, trade_id="long", exit_time=monday + timedelta(minutes=20),
        exit_fill=2006.5, commission_usd=.75, financing_usd=.75, hasil_r=1.25,
    )
    forward.audit([trade, long], tahap="demo", equity_awal=400)
    assert "§3.4 entry sesudah −2R hari itu" in long.pelanggaran
    assert "§3.4 entry sesudah −4R minggu itu" in long.pelanggaran
    metrics = forward.metrik([trade, long])
    assert metrics["pnl_usd"] == -11
    assert metrics["total_r"] == -2.75


def test_cli_non_sintetis_ditolak_sebelum_membaca_input(monkeypatch, tmp_path):
    def forbidden_read(_):
        pytest.fail("CLI membaca unit sebelum kualifikasi historis")

    monkeypatch.setattr(smallcap_run, "load_csv", forbidden_read)
    out = tmp_path / "out"
    with pytest.raises(PermissionError, match="BLOCKED"):
        smallcap_run.main(["--units", "fixture.csv", "--spec", "fixture.json",
                           "--manifest", "manifest.json", "--out", str(out)])
    assert not out.exists()


@pytest.mark.parametrize(("move", "second_lot"), [(10.299999, 0), (10.3, .01), (10.300001, .01)])
def test_compounding_di_ambang_lot_minimum(move, second_lot):
    spec = replace(SPEC, commission_per_lot_side=0)
    spread = dict(entry_spread=.2, exit_spread=.2, adverse_spread=.2, favorable_spread=.2)
    win = opportunity(1.8, move, **spread)
    next_trade = opportunity(2, 1, **spread)
    # Satu oz. P&L: 10,30 - 0,20 spread round trip - 0,10 slip = 10,00.
    # Saldo 110 x 2% = 2,20. Biaya stop: 2,00 + 0,10 entry spread + 0,10 slip.
    result = simulate(to_arrays([win, next_trade]), np.array([[0, 1]]), spec, .02, "fixed", Stress())
    assert result["lots"][0].tolist() == [.01, second_lot]
