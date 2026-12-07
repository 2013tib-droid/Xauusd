"""(6) Amandemen 01: USD 100 @ 10 oz/lot setara rasio dengan USD 1.000 @ 100 oz/lot; tabel modal minimum."""
from dataclasses import replace

import numpy as np
import pytest

from xauusd.smallcap import BASE_RATES, POLICIES
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate
from xauusd.smallcap.simulate import simulate
from xauusd.smallcap.spec import Stress, required_equity, stress_set
from xauusd.smallcap.synthetic import make_units
from xauusd.smallcap.units import to_arrays

from _helpers import U, sim1

BIG = replace(ILLUSTRATIVE_SPEC, commission_per_lot_side=3.5, financing_per_lot_night=2.0)
# Setara rasio hanya jika biaya PER LOT ikut diskalakan dengan ukuran kontrak.
SMALL = replace(BIG, contract_size=10.0, commission_per_lot_side=0.35, financing_per_lot_night=0.2)


def _compare(a, b, ka, kb):
    assert np.array_equal(a["executed"], b["executed"])
    for r in ("MIN_LOT", "MARGIN", "RUINED"):
        assert np.array_equal(a["skips"][r], b["skips"][r])
    np.testing.assert_allclose(a["terminal"] / ka, b["terminal"] / kb, rtol=1e-9, atol=1e-12)
    np.testing.assert_allclose(a["max_dd"], b["max_dd"], rtol=1e-9, atol=1e-12)
    assert np.array_equal(a["hit50"], b["hit50"]) and np.array_equal(a["ruin"], b["ruin"])
    assert np.array_equal(a["max_streak"], b["max_streak"])


@pytest.mark.parametrize("seed", [1, 2, 3, 11, 42])
def test_chronological_and_bootstrap_paths_equivalent(seed):
    units = make_units(n=240, seed=seed, stop_mean=4.0, stop_sd=2.0)
    arr = to_arrays(units)
    rng = np.random.Generator(np.random.PCG64(seed))
    idx = rng.integers(0, len(units), size=(100, len(units)))
    for rate in BASE_RATES:
        for policy in POLICIES:
            for st in stress_set():
                a = simulate(arr, idx, SMALL, rate, policy, st, 100.0)
                b = simulate(arr, idx, BIG, rate, policy, st, 1000.0)
                _compare(a, b, 100.0, 1000.0)


def test_report_level_equivalence_including_probabilities():
    units = make_units(n=300, seed=9)
    a = evaluate(units, SMALL, paths=300, synthetic=True, initial_equity=100.0)
    b = evaluate(units, BIG, paths=300, synthetic=True, initial_equity=1000.0)
    for x, y in zip(a["arms"], b["arms"]):
        cx, cy = x["chronological"], y["chronological"]
        assert (cx["status"], cx["executed"], cx["skips"]) == (cy["status"], cy["executed"], cy["skips"])
        assert cx["terminal_equity"] / 100 == pytest.approx(cy["terminal_equity"] / 1000, rel=1e-9)
        for s in x.get("bootstrap", {}):
            for k in ("p_hit_50pct_loss", "p_ruin", "p_end_above_initial"):
                assert x["bootstrap"][s][k]["p"] == y["bootstrap"][s][k]["p"]


def test_unscaled_per_lot_cost_breaks_equivalence():
    # INFO: kesetaraan bersyarat. Akun cent dengan komisi per lot yang TIDAK diskalakan tidak setara.
    units = make_units(n=240, seed=4)
    arr = to_arrays(units)
    idx = np.arange(len(units))[None, :]
    a = simulate(arr, idx, replace(BIG, contract_size=10.0), 0.03, "fixed", Stress(), 100.0)
    b = simulate(arr, idx, BIG, 0.03, "fixed", Stress(), 1000.0)
    assert a["terminal"][0] / 100 != pytest.approx(b["terminal"][0] / 1000, rel=1e-6)


AMENDMENT_TABLE = {  # risiko: (standar SL12, standar SL21, cent SL12, cent SL21) — nilai tercetak di amandemen 01
    0.005: (2460, 4260, 24.60, 42.60), 0.01: (1230, 2130, 12.30, 21.30), 0.02: (615, 1065, 6.15, 10.65),
    0.03: (410, 710, 4.10, 7.10), 0.05: (246, 426, 2.46, 4.26), 0.07: (176, 304, 1.76, 3.04),
}


@pytest.mark.parametrize("rate", sorted(AMENDMENT_TABLE))
def test_amendment_min_capital_table(rate):
    std, cent = ILLUSTRATIVE_SPEC, replace(ILLUSTRATIVE_SPEC, contract_size=1.0)
    got = (required_equity(std, 12, 0.30, rate), required_equity(std, 21, 0.30, rate),
           required_equity(cent, 12, 0.30, rate), required_equity(cent, 21, 0.30, rate))
    exp = AMENDMENT_TABLE[rate]
    assert round(got[0]) == exp[0] and round(got[1]) == exp[1]
    assert round(got[2], 2) == pytest.approx(exp[2]) and round(got[3], 2) == pytest.approx(exp[3])


@pytest.mark.parametrize("rate", BASE_RATES)
def test_required_equity_consistent_with_simulator_boundary(rate):
    # Dengan stop di sisi eksekusi, biaya pulang-pergi simulator = 1/2 spread entry + 2 x slippage.
    spec = replace(ILLUSTRATIVE_SPEC, slippage=0.05, commission_per_lot_side=0.0)
    u = U(entry=2000.0, stop=1988.0, spread=0.2, exit_mid=2030.0)
    need = required_equity(spec, 12.0, 0.1 + 2 * 0.05, rate)
    assert sim1([u], spec, rate, eq=need * (1 + 1e-6))["executed"][0] == 1
    assert sim1([u], spec, rate, eq=need * (1 - 1e-6))["skips"]["MIN_LOT"][0] == 1
