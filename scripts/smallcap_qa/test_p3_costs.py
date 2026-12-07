"""(3) Spread sekali lewat fill bid/ask, komisi dua sisi, slippage masuk+keluar, financing, dan stress."""
from dataclasses import replace

import numpy as np
import pytest

from xauusd.smallcap.run import ILLUSTRATIVE_SPEC
from xauusd.smallcap.spec import Stress, stress_set

from _helpers import U, sim1
from _oracle import size_lots, trade


def test_zero_move_trade_costs_exactly_one_spread():
    spec = replace(ILLUSTRATIVE_SPEC, slippage=0.0, commission_per_lot_side=0.0)
    for side in (1, -1):
        u = U(side=side, entry=2000.0, stop=2000.0 - side * 1.0, exit_mid=2000.0, reason="TIME", spread=0.4)
        r = sim1([u], spec, 0.07)
        oz = r["lots"][0, 0] * 100
        assert oz > 0
        assert r["terminal"][0] == pytest.approx(100 - 0.4 * oz)  # 1x spread, bukan 2x


def test_commission_slippage_financing_against_oracle_fuzz():
    rng = np.random.Generator(np.random.PCG64(3))
    for _ in range(2000):
        side = int(rng.choice([1, -1]))
        entry = float(np.round(rng.uniform(1800, 3000), 2))
        dist = float(np.round(rng.uniform(0.3, 15), 2))
        stop = round(entry - side * dist, 2)
        exit_mid = round(entry + side * float(rng.uniform(-dist + 0.2, 3 * dist)), 2)
        adverse = min(entry, exit_mid) if side == 1 else max(entry, exit_mid)
        u = U(side, entry, stop, exit_mid, "TIME", adverse=adverse, spread=float(np.round(rng.uniform(0, 0.8), 2)),
              nights=int(rng.integers(0, 4)))
        spec = replace(ILLUSTRATIVE_SPEC, commission_per_lot_side=float(np.round(rng.uniform(0, 6), 2)),
                       slippage=float(np.round(rng.uniform(0, 0.3), 2)),
                       financing_per_lot_night=float(np.round(rng.uniform(-5, 20), 2)), stop_out_level=0,
                       leverage=5000)
        stress = stress_set()[int(rng.integers(6))]
        eq = float(np.round(rng.uniform(100, 3000), 2))
        r = sim1([u], spec, 0.07, stress=stress, eq=eq)
        n, ratio, *_ , ent = size_lots(eq, eq, u, spec, 0.07, "fixed", stress)
        lots = r["lots"][0, 0]
        if lots == 0:
            continue
        final, worst, _ = trade(eq, u, spec, 0.07, stress, lots, ent)
        if not r["stop_out"][0]:
            assert r["terminal"][0] == pytest.approx(final, abs=1e-6)
        assert r["min_equity"][0] == pytest.approx(min(eq, worst, final), abs=1e-6)


def test_each_stress_multiplier_moves_the_right_cost_only():
    spec = replace(ILLUSTRATIVE_SPEC, commission_per_lot_side=3.0, slippage=0.1, stop_out_level=0, leverage=5000)
    u = U(entry=2000.0, stop=1990.0, exit_mid=2005.0, spread=0.3)
    base = sim1([u], spec, 0.07, eq=1000.0)
    oz = base["lots"][0, 0] * 100
    lots = base["lots"][0, 0]
    assert lots > 0
    pnl = {s.name: sim1([u], spec, 0.07, stress=s, eq=1000.0)["terminal"][0] - 1000 for s in stress_set()}
    lots_of = {s.name: sim1([u], spec, 0.07, stress=s, eq=1000.0)["lots"][0, 0] for s in stress_set()}
    # Dengan lot yang sama, selisih P&L harus persis kenaikan biaya masing-masing.
    if lots_of["spread_x1.5"] == lots:
        assert pnl["base"] - pnl["spread_x1.5"] == pytest.approx(0.5 * 0.3 * oz)
    if lots_of["slippage_x2"] == lots:
        assert pnl["base"] - pnl["slippage_x2"] == pytest.approx(2 * 0.1 * oz)
    if lots_of["commission_x1.5"] == lots:
        assert pnl["base"] - pnl["commission_x1.5"] == pytest.approx(0.5 * 2 * 3.0 * lots)
    assert pnl["leverage_x0.5"] == pytest.approx(pnl["base"])  # leverage hanya memengaruhi margin
    assert set(lots_of.values()) == {lots}  # pastikan cabang di atas benar-benar diuji


def test_planned_risk_includes_costs_but_not_financing():
    # INFO: risiko rencana memuat spread, slippage dua sisi, komisi dua sisi; financing tidak ikut.
    spec = replace(ILLUSTRATIVE_SPEC, financing_per_lot_night=50.0, slippage=0.0)
    u = U(stop=1997.0, exit_mid=1997.0 - 0.1, reason="STOP", nights=3)
    r = sim1([u], spec, 0.07)
    planned = r["planned_pct"][0, 0]
    realized = (100 - r["terminal"][0])
    assert planned <= 7.0
    assert realized > planned  # kerugian bisa melampaui anggaran karena financing
