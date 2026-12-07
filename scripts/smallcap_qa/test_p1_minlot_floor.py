"""(1) Skip lot minimum dan pembulatan lot ke bawah — dibandingkan dengan oracle pecahan eksak."""
from dataclasses import replace
from fractions import Fraction

import numpy as np
import pytest

from xauusd.smallcap.run import ILLUSTRATIVE_SPEC
from xauusd.smallcap.spec import BrokerSpec, Stress

from _helpers import U, sim1
from _oracle import size_lots

GRIDS = [(0.01, 0.01), (0.1, 0.01), (0.1, 0.1), (1.0, 0.01)]  # (min_lot, lot_step)


def _random_case(rng):
    side = int(rng.choice([1, -1]))
    entry = float(np.round(rng.uniform(1500, 3500), 2))
    dist = float(np.round(rng.uniform(0.05, 40), 2))
    stop = round(entry - side * dist, 2)
    win = rng.random() < 0.5
    exit_mid = round(entry + side * dist * 1.5, 2) if win else stop
    spread = float(np.round(rng.uniform(0, 1.0), 2))
    min_lot, step = GRIDS[rng.integers(len(GRIDS))]
    spec = replace(ILLUSTRATIVE_SPEC, contract_size=float(rng.choice([1, 10, 100])), min_lot=min_lot,
                   lot_step=step, max_lot=float(rng.choice([0.5, 50, 100])), leverage=float(rng.choice([100, 500, 2000])),
                   commission_per_lot_side=float(np.round(rng.uniform(0, 5), 2)),
                   slippage=float(np.round(rng.uniform(0, 0.3), 2)))
    rate = float(rng.choice([0.005, 0.01, 0.02, 0.03, 0.05, 0.07]))
    eq = float(np.round(rng.uniform(20, 5000), 2))
    u = U(side, entry, stop, exit_mid, "TARGET" if win else "STOP", spread=spread)
    return u, spec, rate, eq


def test_lots_are_floor_of_budget_and_never_exceed_it():
    rng = np.random.Generator(np.random.PCG64(1))
    mismatches, over_budget, executed = [], [], 0
    for k in range(3000):
        u, spec, rate, eq = _random_case(rng)
        r = sim1([u], spec, rate, eq=eq)
        n_or, ratio, budget, risk_lot, _ = size_lots(eq, eq, u, spec, rate, "fixed", Stress())
        min_steps = round(spec.min_lot / spec.lot_step)
        got_lots = r["lots"][0, 0]
        exp_lots = n_or * spec.lot_step if n_or >= min_steps else 0.0
        # Toleransi epsilon 1e-9 penulis: rasio yang berjarak < 1e-9 dari bilangan bulat boleh dibulatkan naik.
        near_int = abs(ratio - round(ratio)) < Fraction(1, 10**8)
        if not np.isclose(got_lots, exp_lots, rtol=0, atol=1e-12) and not near_int:
            mismatches.append((k, got_lots, exp_lots))
        if got_lots > 0 and got_lots * risk_lot > budget * (1 + 1e-9):
            over_budget.append((k, got_lots * risk_lot, budget))
        if got_lots > 0:
            assert abs(got_lots / spec.lot_step - round(got_lots / spec.lot_step)) < 1e-6
        if not near_int:
            executed += exp_lots > 0
            assert r["skips"]["MIN_LOT"][0] + r["skips"]["MARGIN"][0] + r["executed"][0] == 1
            assert (r["skips"]["MIN_LOT"][0] == 1) == (exp_lots == 0)
    assert not mismatches, mismatches[:5]
    assert not over_budget, over_budget[:5]
    assert 300 < executed < 2700  # fuzz benar-benar mengenai kedua cabang


def test_skip_is_not_a_zero_trade_and_does_not_touch_state():
    spec = ILLUSTRATIVE_SPEC
    units = [U(stop=1990.0, exit_mid=1990.0, reason="STOP", i=0), U(i=1)]
    r = sim1(units, spec, 0.01)  # anggaran 1 USD, butuh > 10 USD -> keduanya skip
    assert r["skips"]["MIN_LOT"][0] == 2 and r["executed"][0] == 0
    assert r["terminal"][0] == 100.0
    assert r["wins"][0] + r["losses"][0] == r["executed"][0]
    assert r["max_streak"][0] == 0
    assert np.isnan(r["planned_pct"][0, 0]) and r["lots"][0, 0] == 0


def test_min_lot_above_step_skips_partial_sizes():
    # Grid akun cent tipikal: min 0,10 lot, step 0,01. Anggaran untuk 0,05 lot harus skip MIN_LOT,
    # bukan dinaikkan ke 0,10 dan bukan diambil 0,05.
    spec = replace(ILLUSTRATIVE_SPEC, min_lot=0.1, lot_step=0.01, contract_size=1.0)
    u = U(stop=1997.0)  # risiko/oz 3,20 -> 0,032 USD per step; 7% x 100 = 7 -> 218 step
    assert sim1([u], spec, 0.07)["lots"][0, 0] == pytest.approx(2.18)
    tiny = replace(spec, contract_size=100.0)  # 3,20 per step; 7 USD -> 2 step < 10 -> skip
    r = sim1([u], tiny, 0.07)
    assert r["skips"]["MIN_LOT"][0] == 1 and r["lots"][0, 0] == 0


def test_min_lot_checked_before_margin():
    # Urutan evaluasi preregistrasi: minimum-lot, lalu margin. Kasus yang memenuhi keduanya harus MIN_LOT.
    spec = replace(ILLUSTRATIVE_SPEC, min_lot=0.1, lot_step=0.01, leverage=1.0)
    r = sim1([U(stop=1997.0)], spec, 0.07)
    assert r["skips"]["MIN_LOT"][0] == 1 and r["skips"]["MARGIN"][0] == 0


def test_max_lot_cap_floors_not_rounds():
    spec = replace(ILLUSTRATIVE_SPEC, max_lot=0.055, lot_step=0.01)  # max bukan kelipatan step
    r = sim1([U(stop=1999.0)], spec, 0.07, eq=10_000.0)
    assert r["lots"][0, 0] == pytest.approx(0.05)


def test_spec_rejects_max_lot_below_min_lot():
    # Spec yang membuat semua peluang ter-skip MIN_LOT secara diam-diam harus ditolak saat dimuat.
    with pytest.raises(ValueError):
        BrokerSpec(contract_size=100, min_lot=0.1, lot_step=0.01, max_lot=0.05, leverage=500,
                   stop_out_level=20, commission_per_lot_side=0, slippage=0)


def test_epsilon_in_floor_is_bounded():
    # INFO: floor(x + 1e-9) bisa membulatkan naik rasio 0,9999999995 -> 1 step. Ukur dampaknya.
    spec = replace(ILLUSTRATIVE_SPEC, slippage=0.0, commission_per_lot_side=0.0)
    u = U(entry=2000.0, stop=1997.0, spread=0.0)  # risiko 3,00/oz -> 3,00 per step
    eq = 3.0 * (1 - 5e-10) / 0.05
    r = sim1([u], spec, 0.05, eq=eq)
    budget = 0.05 * eq
    if r["lots"][0, 0] > 0:
        overshoot = r["lots"][0, 0] * 300 / budget - 1
        assert overshoot < 1e-8  # dampak relatif terbatas di orde 1e-9
