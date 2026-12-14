"""(2) Margin dan stop-out dihitung di harga mark terburuk yang bisa dieksekusi, termasuk biaya tutup."""
from dataclasses import replace

import pytest

from xauusd.smallcap.run import ILLUSTRATIVE_SPEC
from xauusd.smallcap.spec import Stress

from _helpers import U, sim1
from _oracle import margin_level_at_mark, size_lots, trade

SPEC = replace(ILLUSTRATIVE_SPEC, slippage=0.05, commission_per_lot_side=0.0)


def test_stop_out_equity_is_worst_executable_mark_including_close_costs():
    spec = replace(SPEC, leverage=21, stop_out_level=99, commission_per_lot_side=2.0,
                   financing_per_lot_night=1.5)
    gap = U(stop=1997.0, exit_mid=1960.0, reason="STOP", adverse=1960.0, nights=2)
    r = sim1([gap, U(i=1)], spec, 0.05)
    n, *_ , entry = size_lots(100.0, 100.0, gap, spec, 0.05, "fixed", Stress())
    lots = n * spec.lot_step
    _, worst, _ = trade(100.0, gap, spec, 0.05, Stress(), lots, entry)
    assert r["stop_out"][0] and r["ruin"][0]
    assert r["terminal"][0] == pytest.approx(worst)  # mark terburuk, komisi dua sisi, financing
    assert r["skips"]["RUINED"][0] == 1


def test_negative_equity_after_gap_is_ruin_not_clamped():
    spec = replace(SPEC, leverage=2000, stop_out_level=0)
    gap = U(stop=1997.0, exit_mid=1800.0, reason="STOP", adverse=1800.0)
    r = sim1([gap], spec, 0.07)
    assert r["terminal"][0] < 0 and r["ruin"][0] and r["hit50"][0]


def _short_near_threshold():
    # Short 0,02 lot (2 oz) pada leverage 1:40, stop-out 50%. Entry bid 1999,90 - slip 0,05 = 1999,85.
    # Gap naik: mid 2024,55 -> ask + slip 2024,70. Ekuitas di mark terburuk 100 - 2 x 24,85 = 50,30.
    # Margin pada harga entry 2000 = 100 -> level 50,3% (> 50, tidak stop-out).
    # Margin dinilai ulang di mark 2024,70 = 101,235 -> level 49,69% (<= 50) -> broker melikuidasi.
    spec = replace(SPEC, leverage=40, stop_out_level=50)
    u = U(side=-1, entry=2000.0, stop=2003.0, exit_mid=2024.55, reason="STOP", adverse=2024.55)
    return spec, u


def test_short_margin_level_uses_margin_revalued_at_mark():
    spec, u = _short_near_threshold()
    n, *_ , entry = size_lots(100.0, 100.0, u, spec, 0.07, "fixed", Stress())
    lots = n * spec.lot_step
    assert lots == pytest.approx(0.02)
    _, worst, adv_ask = trade(100.0, u, spec, 0.07, Stress(), lots, entry)
    lvl = margin_level_at_mark(worst, lots, spec, Stress(), adv_ask)
    assert worst == pytest.approx(50.3) and lvl < 50 < worst / 100 * 100
    r = sim1([u, U(i=1)], spec, 0.07)
    # Preregistrasi: "Calculate margin and stop-out on executable bid/ask marks". Harus stop-out.
    assert r["stop_out"][0], "margin stop-out dinilai pada harga entry, bukan mark: optimistis untuk short"


def test_long_margin_at_entry_is_conservative_direction():
    # Untuk long, harga mark < entry -> margin pada mark lebih kecil -> level lebih tinggi.
    # Memakai margin entry di sini tidak pernah lebih optimis dari spesifikasi.
    spec = replace(SPEC, leverage=40, stop_out_level=50)
    u = U(side=1, entry=2000.0, stop=1997.0, exit_mid=1975.65, reason="STOP", adverse=1975.65)
    n, *_ , entry = size_lots(100.0, 100.0, u, spec, 0.07, "fixed", Stress())
    lots = n * spec.lot_step
    _, worst, adv_bid = trade(100.0, u, spec, 0.07, Stress(), lots, entry)
    lvl_mark = margin_level_at_mark(worst, lots, spec, Stress(), adv_bid)
    lvl_entry = worst / (lots * spec.contract_size * u.entry_mid / spec.leverage) * 100
    assert lvl_mark >= lvl_entry
    assert bool(sim1([u], spec, 0.07)["stop_out"][0]) == (lvl_entry <= 50)


def test_margin_skip_and_leverage_stress():
    # 0,01 lot x 100 oz x 2000 / 25 = 80 USD margin <= 100 -> lolos; leverage x0,5 -> 160 > 100 -> skip MARGIN.
    spec = replace(SPEC, leverage=25)
    assert sim1([U()], spec, 0.05)["executed"][0] == 1
    r = sim1([U()], spec, 0.05, stress=Stress("lev", leverage=0.5))
    assert r["skips"]["MARGIN"][0] == 1 and r["executed"][0] == 0


def test_hit50_counts_intra_trade_worst_mark_scaled():
    for eq0 in (100.0, 250.0, 1000.0):
        u = U(stop=2000.0 - 0.6 * eq0 / 100 * 10, exit_mid=2010.0, adverse=2000.0 - 0.55 * eq0 / 100 * 10 - 1)
        r = sim1([u], SPEC, 0.9, eq=eq0)
        n, *_ , entry = size_lots(eq0, eq0, u, SPEC, 0.9, "fixed", Stress())
        _, worst, _ = trade(eq0, u, SPEC, 0.9, Stress(), n * SPEC.lot_step, entry)
        assert bool(r["hit50"][0]) == (worst <= 0.5 * eq0)
