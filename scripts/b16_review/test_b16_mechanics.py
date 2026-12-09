"""B16 butir 2 dan 5: angka tangan, MED-1 (margin di mark), M13 (urutan HWM), MED-3 (berhingga).

Semua angka harapan dihitung tangan di komentar dari konvensi docs/SMALL_CAPITAL_SIMULATOR.md, dan
dicocokkan juga dengan oracle peninjau (b16_oracle.py), bukan dengan tes penulis.
"""
from dataclasses import replace
import json
import math

import numpy as np
import pytest

from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate, main
from xauusd.smallcap.simulate import simulate
from xauusd.smallcap.spec import BrokerSpec, Stress
from xauusd.smallcap.synthetic import make_units
from xauusd.smallcap.units import FIELDS, load_csv, to_arrays, validate_stream, write_csv

import b16_oracle as orc
from b16_fixtures import mk

BASE = Stress()
SPEC = replace(ILLUSTRATIVE_SPEC, slippage=0.05, commission_per_lot_side=0.0, leverage=500)


def sim(units, spec, rate, policy="fixed", stress=BASE, eq=100.0):
    r = simulate(to_arrays(units), np.arange(len(units))[None, :], spec, rate, policy, stress, eq)
    return {k: (v[0] if not isinstance(v, dict) else {a: b[0] for a, b in v.items()}) for k, v in r.items()}


# --- butir 5: angka tangan ---------------------------------------------------------------------

def test_hand_long_target_104_20():
    # ask 2000,10 + slip 0,05 = 2000,15; risiko/oz 2000,15 - 1997 + 0,05 = 3,20 -> 320/lot
    # anggaran 5% x 100 = 5 -> floor(5/3,20) = 1 step = 0,01 lot = 1 oz
    # exit bid 2004,40 - 0,05 = 2004,35 -> +4,20 -> 104,20; risiko rencana 3,20%
    u = mk()
    r = sim([u], SPEC, 0.05)
    assert r["lots"][0] == pytest.approx(0.01)
    assert r["terminal"] == pytest.approx(104.20, abs=1e-9)
    assert r["planned_pct"][0] == pytest.approx(3.20)
    assert orc.run_path([u], SPEC, 0.05, "fixed", BASE)["terminal"] == pytest.approx(104.20, abs=1e-9)


def test_hand_short_stop_commission_minus_6_81():
    # bid 1999,90 - 0,05 = 1999,85; stop ask 2002 -> 2,15 + 0,05 = 2,20/oz -> 220 + 2 x 3,5 = 227/lot
    # anggaran 7 -> floor(7/2,27) = 3 step = 0,03 lot; exit ask 2002,00 + 0,05 = 2002,05
    # P&L = -2,20 x 3 - 0,03 x 7 = -6,60 - 0,21 = -6,81 -> 93,19; risiko rencana 6,81%
    spec = replace(SPEC, commission_per_lot_side=3.5)
    u = mk(side=-1, stop=2002.0, exit_mid=2001.9, reason="STOP")
    r = sim([u], spec, 0.07)
    assert r["lots"][0] == pytest.approx(0.03)
    assert r["terminal"] == pytest.approx(93.19, abs=1e-9)
    assert r["planned_pct"][0] == pytest.approx(6.81)
    assert r["losses"] == 1 and not r["stop_out"]


# --- MED-1: margin stop-out di harga mark ------------------------------------------------------

def _margin_spec(so):
    return BrokerSpec(contract_size=100, min_lot=0.01, lot_step=0.01, max_lot=50, leverage=50,
                      stop_out_level=so, commission_per_lot_side=0.0, slippage=0.0)


def test_med1_short_margin_revalued_at_mark():
    # short 2000, spread 0, slip 0, stop ask 2003 -> 300/lot; 7% x 100 = 7 -> 0,02 lot (2 oz)
    # margin entry 2 x 2000 / 50 = 80 (<= 100, masuk). Gap: ask terburuk 2028 -> ekuitas 100 - 56 = 44
    # level margin entry 44/80 = 55,00%; margin di mark 2 x 2028 / 50 = 81,12 -> level 54,24%
    # stop-out 54,5%: dengan margin di mark -> STOP-OUT (dengan margin entry tidak).
    u = mk(side=-1, stop=2003.0, exit_mid=2028.0, adverse=2028.0, reason="STOP", spread=0.0)
    r = sim([u], _margin_spec(54.5), 0.07)
    o = orc.run_path([u], _margin_spec(54.5), 0.07, "fixed", BASE)
    assert r["lots"][0] == pytest.approx(0.02)
    assert o["stop_out"] and r["stop_out"] and r["ruin"]
    assert r["terminal"] == pytest.approx(44.0) and r["hit50"]


def test_med1_short_no_stop_out_just_above_level():
    u = mk(side=-1, stop=2003.0, exit_mid=2028.0, adverse=2028.0, reason="STOP", spread=0.0)
    r = sim([u], _margin_spec(54.0), 0.07)  # 54,24% > 54%: tidak stop-out
    assert not r["stop_out"] and not r["ruin"]


def test_med1_long_keeps_entry_margin_conservative():
    # long 2000, stop 1997 -> 0,02 lot; gap bid 1972 -> ekuitas 44; level margin entry 55,00%,
    # level di mark 2 x 1972 / 50 = 78,88 -> 55,78%. Dokumen: long memakai margin entry -> stop-out 55,5%.
    u = mk(side=1, stop=1997.0, exit_mid=1972.0, adverse=1972.0, reason="STOP", spread=0.0)
    r = sim([u], _margin_spec(55.5), 0.07)
    assert r["stop_out"] and orc.run_path([u], _margin_spec(55.5), 0.07, "fixed", BASE)["stop_out"]


# --- M13: HWM dinaikkan mark terbaik sebelum mark terburuk --------------------------------------

def test_m13_best_mark_raises_hwm_before_next_adaptive_sizing():
    # Trade 1 long 0,02 lot (risiko 3,20/oz, 7% x 100 -> 2 step). Mark terbaik mid 2015 -> bid-slip
    # 2014,85 -> ekuitas terbaik 100 + 14,70 x 2 = 129,40. Mark terburuk mid 2000 -> 1999,85 -> 99,40.
    # Exit mid 2001 -> 2000,85 -> 101,40. HWM = 129,40; DD = 28/129,40 = 21,6% -> multiplier 0,50.
    # Trade 2: 7% x 101,40 x 0,5 = 3,549 -> floor(3,549/3,20) = 1 step = 0,01 lot.
    # MaxDD MTM = (129,40 - 99,40)/129,40 = 23,18%.
    t1 = mk(i=0, exit_mid=2001.0, favorable=2015.0, adverse=2000.0)
    t2 = mk(i=1)
    r = sim([t1, t2], SPEC, 0.07, "adaptive")
    assert r["lots"][0] == pytest.approx(0.02)
    assert r["lots"][1] == pytest.approx(0.01)
    assert r["max_dd"] == pytest.approx(30.0 / 129.40)
    o = orc.run_path([t1, t2], SPEC, 0.07, "adaptive", BASE)
    assert o["lots"] == pytest.approx([0.02, 0.01]) and o["max_dd"] == pytest.approx(30.0 / 129.40)


def test_dd_multiplier_edges_inclusive():
    # Preregistrasi: 0,75 dari 10% INKLUSIF, 0,50 di 20% atau lebih.
    from xauusd.smallcap.simulate import drawdown_multiplier
    assert list(drawdown_multiplier(np.array([0.0999999, 0.10, 0.1999999, 0.20, 0.9]))) == \
        [1.0, 0.75, 0.75, 0.50, 0.50]


# --- ambang 50% (amandemen 01 §4) dan mark terburuk intra-trade ------------------------------

def _flat_spec():
    return BrokerSpec(contract_size=100, min_lot=0.01, lot_step=0.01, max_lot=50, leverage=500,
                      stop_out_level=20, commission_per_lot_side=0.0, slippage=0.0)


def test_half_capital_threshold_scales_with_initial_equity():
    # Modal 1.000, 7%: risiko 3,00/oz -> 300/lot -> 70/3 -> 23 step = 0,23 lot = 23 oz; margin 92.
    # Gap menembus stop: mark terburuk 1975 -> ekuitas 1000 - 25 x 23 = 425 <= 500 (= 50% modal), lalu
    # fill STOP 1990 -> 1000 - 10 x 23 = 770 (> 500). Hanya mark terburuk yang melewati ambang, dan
    # ambang tetap USD 50 tidak akan kena. Level margin 425/92 = 462% > 20%: bukan stop-out.
    u = mk(stop=1997.0, exit_mid=1990.0, adverse=1975.0, reason="STOP", spread=0.0)
    r = sim([u], _flat_spec(), 0.07, eq=1000.0)
    assert r["lots"][0] == pytest.approx(0.23) and r["terminal"] == pytest.approx(770.0)
    assert r["min_equity"] == pytest.approx(425.0)
    assert r["hit50"] and not r["ruin"]


def test_half_capital_counts_intra_trade_worst_mark():
    # Modal 100, 7%, 0,02 lot. Gap menembus stop: mark terburuk 1972 (ekuitas 44 <= 50), lalu fill STOP
    # di 1990 (ekuitas 100 - 10 x 2 = 80). Preregistrasi: "first observed liquidation equity <= USD 50",
    # termasuk di tengah trade -> kena 50%. Leverage 500: margin 8, level 44/8 = 550% -> bukan stop-out.
    u = mk(stop=1997.0, exit_mid=1990.0, adverse=1972.0, reason="STOP", spread=0.0)
    r = sim([u], _flat_spec(), 0.07)
    assert r["terminal"] == pytest.approx(80.0) and r["min_equity"] == pytest.approx(44.0)
    assert r["hit50"] and not r["ruin"] and not r["censored"]


def test_stress_spread_reaching_stop_is_censored_in_json():
    # Long TARGET, adverse mid 1997,12, spread 0,2, stop bid 1997. Base: bid 1997,02 > stop.
    # spread x1,5: bid 1997,12 - 0,15 = 1996,97 <= stop -> censored; base tidak.
    u = mk(adverse=1997.12)
    assert not sim([u], SPEC, 0.07)["censored"]
    assert sim([u], SPEC, 0.07, stress=Stress("spread_x1.5", spread=1.5))["censored"]


# --- MED-3: nilai tak berhingga ---------------------------------------------------------------

PRICE = ["entry_mid", "entry_spread", "stop", "exit_mid", "exit_spread", "adverse_mid", "adverse_spread",
         "favorable_mid", "favorable_spread"]


@pytest.mark.parametrize("field", PRICE)
@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_med3_unit_non_finite_rejected(field, bad):
    with pytest.raises(ValueError):
        validate_stream([replace(mk(), **{field: bad})])


@pytest.mark.parametrize("field", PRICE)
@pytest.mark.parametrize("text", ["nan", "NaN", "inf", "-Infinity"])
def test_med3_csv_text_non_finite_rejected_with_line(tmp_path, field, text):
    units = [mk(i=0), mk(i=1)]
    write_csv(units, tmp_path / "u.csv")
    lines = (tmp_path / "u.csv").read_text(encoding="utf-8").splitlines()
    cols = lines[2].split(",")
    cols[FIELDS.index(field)] = text
    lines[2] = ",".join(cols)
    (tmp_path / "u.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="baris 3"):
        load_csv(tmp_path / "u.csv")


@pytest.mark.parametrize("field", ["contract_size", "leverage", "slippage", "commission_per_lot_side",
                                   "financing_per_lot_night", "stop_out_level"])
def test_med3_spec_json_nan_rejected(tmp_path, field):
    d = dict(ILLUSTRATIVE_SPEC.to_dict(), **{field: float("nan")})
    (tmp_path / "s.json").write_text(json.dumps(d), encoding="utf-8")  # json menulis literal NaN
    with pytest.raises(ValueError):
        BrokerSpec.load(tmp_path / "s.json")


# --- temuan baru (GAGAL di 933cce5 = temuan terbuka) ------------------------------------------

@pytest.mark.parametrize("ie", [float("nan"), 0.0, -100.0])
def test_NEW_initial_equity_must_be_positive_finite(ie):
    # --initial-equity diteruskan tanpa validasi. NaN menghasilkan ekuitas akhir NaN dengan ruin=False
    # (kelas cacat yang sama dengan MED-3, lewat pintu lain); 0 dan negatif menghasilkan "ruin" palsu.
    with pytest.raises((ValueError, SystemExit)):
        evaluate(make_units(n=40), ILLUSTRATIVE_SPEC, paths=4, synthetic=True, initial_equity=ie)


def test_NEW_cli_initial_equity_nan_rejected(tmp_path):
    with pytest.raises((ValueError, SystemExit)):
        main(["--synthetic", "--initial-equity", "nan", "--paths", "4", "--out", str(tmp_path / "o")])
    assert not (tmp_path / "o" / "smallcap.json").exists()
