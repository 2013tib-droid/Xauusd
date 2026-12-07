"""Simulator akun USD 100 (RQ-01): mekanika diuji dengan angka yang dihitung tangan."""

from dataclasses import replace

import numpy as np
import pytest

from xauusd.smallcap import BASE_RATES, INITIAL_EQUITY
from xauusd.smallcap.bootstrap import block_indices, probability, wilson
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate
from xauusd.smallcap.simulate import drawdown_multiplier, simulate
from xauusd.smallcap.spec import BrokerSpec, Stress, max_stop_at_min_lot, required_equity, stress_set
from xauusd.smallcap.synthetic import make_units
from xauusd.smallcap.units import Unit, to_arrays, validate_stream

SPEC = replace(ILLUSTRATIVE_SPEC, slippage=0.05, commission_per_lot_side=0.0, leverage=500)
BASE = Stress()


def unit(i=0, side=1, entry=2000.0, stop=1997.0, exit_mid=2004.5, reason="TARGET",
         adverse=None, favorable=None, spread=0.2, segment=0, **kw):
    adverse = (min(entry, exit_mid) if side == 1 else max(entry, exit_mid)) if adverse is None else adverse
    favorable = (max(entry, exit_mid) if side == 1 else min(entry, exit_mid)) if favorable is None else favorable
    return Unit(segment=segment, opened=f"2030-01-01T{i:02d}:00:00+00:00",
                closed=f"2030-01-01T{i:02d}:30:00+00:00", side=side, entry_mid=entry,
                entry_spread=spread, stop=stop, exit_mid=exit_mid, exit_spread=spread,
                exit_reason=reason, adverse_mid=adverse, adverse_spread=spread,
                favorable_mid=favorable, favorable_spread=spread, **kw)


def run(units, rate, policy="fixed", spec=SPEC, stress=BASE):
    arr = to_arrays(units)
    return simulate(arr, np.arange(len(units))[None, :], spec, rate, policy, stress)


def test_preregistration_table_is_reproduced():
    expected = [0.20, 0.70, 1.70, 2.70, 4.70, 6.70]
    got = [max_stop_at_min_lot(SPEC, INITIAL_EQUITY, r, 0.30) for r in BASE_RATES]
    assert got == pytest.approx(expected)


def test_hand_computed_long_target():
    # entry ask 2000.10 + slip 0.05 = 2000.15; risk/oz = 3.15 + 0.05 slip keluar = 3.20
    # 5% x 100 = 5.00 -> floor(5 / 3.20) = 1 step = 0.01 lot.
    # exit bid 2004.40 - 0.05 = 2004.35 -> P&L = 4.20 x 1 oz.
    r = run([unit()], 0.05)
    assert r["lots"][0, 0] == pytest.approx(0.01)
    assert r["terminal"][0] == pytest.approx(104.20)
    assert r["planned_pct"][0, 0] == pytest.approx(3.20)


def test_hand_computed_short_stop_with_commission():
    spec = replace(SPEC, commission_per_lot_side=3.5)
    # short: entry bid 1999.90 - 0.05 = 1999.85; stop (ask) 2002 -> 2.15 + 0.05 = 2.20/oz
    # per lot 220 + 7 komisi = 227 -> 7% x 100 = 7 -> 3 step = 0.03 lot (risiko 6.81).
    # exit ask: mid 2001.9 + 0.1 + 0.05 = 2002.05 -> -2.20 x 3 oz - 0.21 komisi = -6.81.
    u = unit(side=-1, stop=2002.0, exit_mid=2001.9, reason="STOP")
    r = run([u], 0.07, spec=spec)
    assert r["lots"][0, 0] == pytest.approx(0.03)
    assert r["terminal"][0] == pytest.approx(100 - 6.81)


def test_min_lot_is_skipped_never_enlarged():
    r = run([unit(stop=1990.0)], 0.01)  # butuh > 10 USD untuk 0.01 lot, anggaran 1 USD
    assert r["skips"]["MIN_LOT"][0] == 1
    assert r["executed"][0] == 0
    assert r["terminal"][0] == INITIAL_EQUITY
    assert np.isnan(r["planned_pct"][0, 0])


def test_planned_risk_never_exceeds_budget():
    units = make_units(n=200, seed=3)
    for rate in BASE_RATES:
        for policy in ("fixed", "adaptive"):
            r = run(units, rate, policy)
            p = r["planned_pct"][0]
            assert np.all(p[~np.isnan(p)] <= rate * 100 + 1e-9)


def test_drawdown_multiplier_boundaries():
    dd = np.array([0.0, 0.0999, 0.10, 0.1999, 0.20, 0.9])
    assert drawdown_multiplier(dd).tolist() == [1, 1, 0.75, 0.75, 0.5, 0.5]


def test_adaptive_cuts_size_after_drawdown():
    losses = [unit(i, stop=1999.0, exit_mid=1999.1, reason="STOP") for i in range(6)]
    probe = unit(6, stop=1999.0, exit_mid=2001.0)
    f = run(losses + [probe], 0.07, "fixed")
    a = run(losses + [probe], 0.07, "adaptive")
    assert a["lots"][0, 6] < f["lots"][0, 6]


def test_margin_skip_and_stop_out():
    spec = replace(SPEC, leverage=50)  # 0.01 lot x 100 oz x 2000 / 50 = 40 USD margin
    tight = replace(spec, leverage=10)  # 200 USD margin > 100 ekuitas
    assert run([unit()], 0.05, spec=tight)["skips"]["MARGIN"][0] == 1
    # Gap: mark adverse 1960 jauh di bawah stop -> ekuitas 100 - 40.15 = 59.85, level 150%.
    # Leverage 1:21 -> margin 95.24, level ~63% <= 99% -> likuidasi paksa, akun berhenti.
    so = replace(spec, stop_out_level=99)
    gap = unit(stop=1997.0, exit_mid=1960.0, reason="STOP", adverse=1960.0)
    r = run([gap, unit(1)], 0.05, spec=so)
    assert not r["stop_out"][0]  # level 59.85/40 = 150% > 99%
    big = replace(spec, leverage=21)  # margin 95.24 -> level ~63%
    r = run([gap, unit(1)], 0.05, spec=replace(big, stop_out_level=99))
    assert r["stop_out"][0] and r["ruin"][0]
    assert r["skips"]["RUINED"][0] == 1


def test_half_capital_crossing_counts_intra_trade():
    # Turun ke < 50 USD di tengah trade lalu pulih: tetap terhitung kena 50%.
    u = unit(stop=1960.0, exit_mid=2010.0, adverse=1949.0)
    r = run([u], 0.50)
    assert r["hit50"][0]
    assert r["terminal"][0] > INITIAL_EQUITY


def test_flat_trade_breaks_losing_streak():
    lose = lambda i: unit(i, stop=1999.0, exit_mid=1999.1, reason="STOP")
    flat_exit = 2000.0 + 0.1 + 0.05 + 0.1 + 0.05  # tepat impas setelah spread dan slippage
    seq = [lose(0), lose(1), unit(2, stop=1999.0, exit_mid=flat_exit, reason="TIME"), lose(3)]
    r = run(seq, 0.05)
    assert r["max_streak"][0] == 2


def test_block_bootstrap_is_contiguous_within_segment_and_deterministic():
    seg = np.array([0] * 7 + [1] * 4 + [2] * 9)
    idx = block_indices(seg, 500, 5, 20261207)
    assert idx.shape == (500, 20)
    assert np.array_equal(idx, block_indices(seg, 500, 5, 20261207))
    blocks = idx[:, :20].reshape(500, 4, 5)
    assert np.all(seg[blocks] == seg[blocks[..., :1]])  # satu blok satu segmen
    start = {0: 0, 1: 7, 2: 11}
    length = {0: 7, 1: 4, 2: 9}
    for b in blocks.reshape(-1, 5)[:300]:
        s = seg[b[0]]
        local = b - start[s]
        assert np.all(local == (local[0] + np.arange(5)) % length[s])


def test_wilson_and_censoring_bounds():
    lo, hi = wilson(5, 10)
    assert (lo, hi) == pytest.approx((0.2366, 0.7634), abs=1e-4)
    hit = np.array([True, False, False, True])
    cens = np.array([False, True, False, True])
    p = probability(hit, cens)
    assert (p["bound_low"], p["p"], p["bound_high"]) == (0.25, 0.5, 0.75)


def test_spread_stress_marks_unresolved_stop_as_censored():
    # Mark adverse bid 1997.05 tidak menyentuh stop 1997; dengan spread x1.5 bid 1997.025
    # masih belum, x3 menjadi 1996.95 -> stop mungkin kena: censored, bukan ditebak.
    u = unit(stop=1997.0, adverse=1997.15, exit_mid=2004.5)
    assert not run([u], 0.05)["censored"][0]
    assert run([u], 0.05, stress=Stress("x3", spread=3.0))["censored"][0]


def test_stress_set_matches_preregistration():
    names = [s.name for s in stress_set()]
    assert names == ["base", "spread_x1.5", "slippage_x2", "commission_x1.5", "leverage_x0.5", "joint"]
    joint = stress_set()[-1]
    assert (joint.spread, joint.slippage, joint.commission, joint.leverage) == (1.5, 2.0, 1.5, 0.5)


def test_unqualified_input_is_refused_outside_synthetic_mode():
    units = make_units(n=60)
    with pytest.raises(PermissionError):
        evaluate(units, SPEC, paths=10)
    with pytest.raises(PermissionError):
        evaluate(units, replace(SPEC, qualified=True), paths=10, units_qualified=False)
    rep = evaluate(units, SPEC, paths=20, synthetic=True)
    assert rep["label"].startswith("SYNTHETIC")
    assert len(rep["arms"]) == 12


def test_under_floor_arm_is_not_evaluable_and_has_no_inference():
    rep = evaluate(make_units(n=300), SPEC, paths=20, synthetic=True)
    low = [a for a in rep["arms"] if a["base_rate"] == 0.005]
    for a in low:
        assert a["chronological"]["status"] == "NOT EVALUABLE"
        assert "bootstrap" not in a and "win_rate" not in a["chronological"]


def test_stream_validation_rejects_overlap_and_bad_stop():
    a = unit(0)
    b = replace(unit(0), opened="2030-01-01T00:10:00+00:00", closed="2030-01-01T00:40:00+00:00")
    with pytest.raises(ValueError):
        validate_stream([a, b])
    with pytest.raises(ValueError):
        unit(stop=2001.0).validate()


def test_spec_rejects_inconsistent_lot_grid():
    with pytest.raises(ValueError):
        BrokerSpec(100, 0.015, 0.01, 50, 500, 20, 0, 0)


def test_spec_refuses_unknown_costs_from_mt5_draft():
    with pytest.raises(ValueError, match="belum diketahui"):
        BrokerSpec(100, 0.01, 0.01, 50, 1000, 20, None, None)


def test_smaller_contract_equals_larger_capital():
    # Amandemen 01: akun cent/micro = kontrak lebih kecil. 100 USD dengan 10 oz/lot harus
    # setara persis (dalam rasio) dengan 1.000 USD dengan 100 oz/lot.
    units = make_units(n=200, seed=11)
    arr = to_arrays(units)
    idx = np.arange(len(units))[None, :]
    small = simulate(arr, idx, replace(SPEC, contract_size=10), 0.02, "adaptive", BASE, 100.0)
    big = simulate(arr, idx, SPEC, 0.02, "adaptive", BASE, 1000.0)
    assert small["executed"][0] == big["executed"][0] > 0
    assert small["terminal"][0] / 100 == pytest.approx(big["terminal"][0] / 1000)
    assert small["max_dd"][0] == pytest.approx(big["max_dd"][0])


def test_required_equity_matches_trading_plan_stops():
    # TRADING_PLAN §3.2: SL wajar 12–21 USD/oz. Akun standar 0,01 lot = 1 oz.
    assert required_equity(SPEC, 15.0, 0.30, 0.01) == pytest.approx(1530.0)
    assert required_equity(SPEC, 21.0, 0.30, 0.07) == pytest.approx(304.2857, abs=1e-3)
    cent = replace(SPEC, contract_size=1)  # ilustrasi: 0,01 lot = 0,01 oz
    assert required_equity(cent, 15.0, 0.30, 0.01) == pytest.approx(15.30)


def test_half_capital_threshold_scales_with_initial_equity():
    u = unit(stop=1960.0, exit_mid=2010.0, adverse=1949.0)
    arr = to_arrays([u])
    # 5% dari 1.000 -> 0,01 lot. Mark likuidasi: bid 1948,90 - slippage 0,05 = 1948,85;
    # entry 2000,15 -> rugi 51,30 per oz -> 948,70: bukan kehilangan 50%.
    r = simulate(arr, np.zeros((1, 1), int), SPEC, 0.05, "fixed", BASE, 1000.0)
    assert r["lots"][0, 0] == pytest.approx(0.01)
    assert r["min_equity"][0] == pytest.approx(948.70)
    assert not r["hit50"][0]
    # Trade yang sama di modal 100 USD melewati ambang 50 USD.
    assert simulate(arr, np.zeros((1, 1), int), SPEC, 0.50, "fixed", BASE, 100.0)["hit50"][0]
