"""(5) Interval Wilson 95% dan batas probabilitas untuk jalur censored."""
from dataclasses import replace
import math

import numpy as np
import pytest

from xauusd.smallcap.bootstrap import probability, wilson
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate
from xauusd.smallcap.spec import Stress
from xauusd.smallcap.synthetic import make_units

from _helpers import U, sim1

Z = 1.959963984540054  # norm.ppf(0.975)


def wilson_ref(k, n):
    # Akar dari (k/n - p)^2 = z^2 p (1-p) / n, diselesaikan sebagai kuadrat a p^2 + b p + c = 0.
    ph = k / n
    a = 1 + Z * Z / n
    b = -(2 * ph + Z * Z / n)
    c = ph * ph
    disc = math.sqrt(max(b * b - 4 * a * c, 0.0))
    return ((-b - disc) / (2 * a), (-b + disc) / (2 * a))


def test_z_is_two_sided_95():
    assert 0.5 * math.erfc(-Z / math.sqrt(2)) == pytest.approx(0.975, abs=1e-12)


@pytest.mark.parametrize("k,n", [(0, 10), (10, 10), (1, 1), (0, 1), (5, 10), (3, 10_000), (9997, 10_000),
                                 (5000, 10_000), (1, 2000), (17, 300)])
def test_wilson_matches_quadratic_reference(k, n):
    assert wilson(k, n) == pytest.approx(wilson_ref(k, n), abs=1e-12)
    lo, hi = wilson(k, n)
    # INFO: untuk k = n, batas atas bisa 0,9999999999999999 < p = 1 (pembulatan float); toleransi 1e-12.
    assert 0 <= lo <= k / n + 1e-12 and k / n <= hi + 1e-12 and hi <= 1


def test_wilson_upper_never_below_point_estimate_exact():
    # Tanpa toleransi: batas atas interval tidak boleh di bawah estimasi titiknya sendiri.
    bad = [(k, n) for n in range(1, 200) for k in range(n + 1) if wilson(k, n)[1] < k / n or wilson(k, n)[0] > k / n]
    assert not bad, bad[:10]


def test_known_values():
    assert wilson(0, 10)[1] == pytest.approx(0.27753, abs=1e-5)
    assert wilson(10, 10)[0] == pytest.approx(0.72247, abs=1e-5)


def test_bounds_are_ordered_and_degenerate_without_censoring():
    rng = np.random.Generator(np.random.PCG64(5))
    for _ in range(500):
        n = int(rng.integers(1, 400))
        hit = rng.random(n) < rng.random()
        cens = rng.random(n) < rng.random() * 0.3
        p = probability(hit, cens)
        assert p["bound_low"] <= p["p"] <= p["bound_high"]
        assert p["bound_low_wilson95"] <= p["bound_low"] + 1e-12 and p["bound_high"] <= p["bound_high_wilson95"] + 1e-12
        assert p["bound_low"] == np.sum(hit & ~cens) / n and p["bound_high"] == np.sum(hit | cens) / n
        q = probability(hit, np.zeros(n, bool))
        assert q["bound_low"] == q["p"] == q["bound_high"]
    allc = probability(np.zeros(7, bool), np.ones(7, bool))
    assert (allc["bound_low"], allc["bound_high"]) == (0.0, 1.0)


def test_censoring_triggers_only_when_widened_quote_reaches_stop():
    # long, stop bid 1997,00; adverse mid 1997,15, spread 0,2 -> bid 1997,05 (tidak kena)
    u = U(stop=1997.0, adverse=1997.15, exit_mid=2004.5, spread=0.2)
    spec = ILLUSTRATIVE_SPEC
    assert not sim1([u], spec, 0.05)["censored"][0]
    # x1,5: bid 1997,15 - 0,15 = 1997,00 = stop -> sentuh dihitung kena -> censored
    assert sim1([u], spec, 0.05, stress=Stress("s", spread=1.5))["censored"][0]
    # trade yang aslinya STOP tidak pernah censored karena spread
    st = U(stop=1997.0, adverse=1996.0, exit_mid=1996.9, reason="STOP")
    assert not sim1([st], spec, 0.05, stress=Stress("s", spread=3.0))["censored"][0]


def test_upstream_censored_flag_only_counts_when_executed():
    spec = ILLUSTRATIVE_SPEC
    assert sim1([U(censored=True)], spec, 0.05)["censored"][0]
    assert not sim1([U(censored=True)], spec, 0.005)["censored"][0]  # skip MIN_LOT -> tidak memengaruhi jalur


def test_report_probabilities_carry_bounds_for_every_stress():
    rep = evaluate(make_units(), ILLUSTRATIVE_SPEC, paths=200, synthetic=True)
    seen = 0
    for arm in rep["arms"]:
        for name, b in arm.get("bootstrap", {}).items():
            seen += 1
            for key in ("p_hit_50pct_loss", "p_ruin", "p_end_above_initial"):
                p = b[key]
                assert p["bound_low"] <= p["p"] <= p["bound_high"]
                lo, hi = p["wilson95"]
                assert lo <= p["p"] + 1e-12 and p["p"] <= hi + 1e-12
            if b["censored_paths"] == 0:
                assert b["p_ruin"]["bound_low"] == b["p_ruin"]["bound_high"]
    assert seen >= 6
