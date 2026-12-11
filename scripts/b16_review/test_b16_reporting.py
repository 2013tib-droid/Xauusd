"""B16 butir 2, 3 dan 4: MED-2 (stress kronologis), MED-4 (jalur < floor), probe P4 yang diperbarui,
dan fuzz P1 yang dibatasi ke spec sah. Probe untuk N04 dan N06.

Harapan MED-2 dihitung tangan; harapan MED-4 dihitung ulang dengan blok bootstrap dan oracle akun
milik peninjau (b16_oracle.py), bukan dengan simulate.py.
"""
from dataclasses import replace
from unittest.mock import patch

import numpy as np
import pytest

import xauusd.smallcap.run as run_mod
from xauusd.smallcap import SEED
from xauusd.smallcap.run import ILLUSTRATIVE_SPEC, evaluate, to_markdown
from xauusd.smallcap.spec import Stress, stress_set
from xauusd.smallcap.synthetic import make_units

import b16_oracle as orc
from b16_fixtures import QSPEC, manifest, mk

STRESS_NAMES = ["spread_x1.5", "slippage_x2", "commission_x1.5", "leverage_x0.5", "joint"]


def _qualified_eval(units, spec, paths=8):
    # Kontrol mekanika sintetis dengan gerbang operasional diisolasi.
    with patch("xauusd.smallcap.run._require_historical_qualification"):
        return evaluate(units, spec, paths=paths, units_qualified=True, manifest=manifest(units, spec))


def _arm(rep, rate, policy="fixed"):
    return next(a for a in rep["arms"] if a["base_rate"] == rate and a["policy"] == policy)


# --- MED-2 / N04 -------------------------------------------------------------------------------

def test_med2_chronological_stress_hand_numbers_for_not_evaluable_arm():
    # Satu unit long (arm otomatis NOT EVALUABLE). Spec: slip 0,05, komisi 2/lot/sisi, leverage 1:50.
    # base:            ask+slip 2000,15; 3,20/oz -> 320 + 4 = 324/lot; 7/3,24 -> 0,02 lot; margin 80 <= 100
    #                  exit 2004,35 -> +8,40 - 0,08 komisi = 108,32
    # spread_x1.5:     entry 2000,20; 3,25 -> 329/lot -> 0,02; exit 2004,30 -> +8,20 - 0,08 = 108,12
    # slippage_x2:     entry 2000,20; 3,30 -> 334/lot -> 0,02; exit 2004,30 -> +8,20 - 0,08 = 108,12
    # commission_x1.5: 3/lot/sisi -> 326/lot -> 0,02; +8,40 - 0,12 = 108,28
    # leverage_x0.5:   1:25 -> margin 0,02 x 100 x 2000 / 25 = 160 > 100 -> skip MARGIN, ekuitas 100
    # joint:           0,02 lot (7/3,39), margin 160 > 100 -> skip MARGIN, ekuitas 100
    spec = replace(QSPEC, leverage=50, commission_per_lot_side=2.0)
    rep = _qualified_eval([mk()], spec)
    arm = _arm(rep, 0.07)
    assert arm["chronological"]["status"] == "NOT EVALUABLE"
    assert arm["chronological"]["terminal_equity"] == pytest.approx(108.32)
    cs = arm["chronological_stress"]
    assert sorted(cs) == sorted(STRESS_NAMES)
    want = {"spread_x1.5": 108.12, "slippage_x2": 108.12, "commission_x1.5": 108.28,
            "leverage_x0.5": 100.0, "joint": 100.0}
    for name, eq in want.items():
        assert cs[name]["terminal_equity"] == pytest.approx(eq), name
    for name in ("leverage_x0.5", "joint"):
        assert cs[name]["skips"]["MARGIN"] == 1 and cs[name]["executed"] == 0
    assert "Stress kronologis" in to_markdown(rep)


def test_med2_every_arm_has_all_five_stresses_matching_oracle():
    units = make_units(n=60, seed=11)
    rep = evaluate(units, ILLUSTRATIVE_SPEC, paths=4, synthetic=True)
    stresses = {s.name: s for s in stress_set()}
    for arm in rep["arms"]:
        assert sorted(arm["chronological_stress"]) == sorted(STRESS_NAMES)
        for name, c in arm["chronological_stress"].items():
            o = orc.run_path(units, ILLUSTRATIVE_SPEC, arm["base_rate"], arm["policy"], stresses[name])
            assert c["executed"] == o["executed"] and c["skips"] == o["skips"], (arm["base_rate"], name)
            assert c["terminal_equity"] == pytest.approx(o["terminal"], abs=1e-9)


def test_NEW_censored_chronological_stress_is_visible_in_markdown():
    # Long TARGET, adverse mid 1997,12, spread 0,2, stop bid 1997. Base: bid 1997,02 > stop (resolved).
    # spread x1,5: bid 1997,12 - 0,15 = 1996,97 <= stop -> lintasan censored. JSON menandainya; tabel
    # Markdown "Stress kronologis" harus ikut menandainya, kalau tidak ekuitas akhir di sel itu terbaca
    # seolah pasti.
    spec = replace(QSPEC, leverage=500)
    rep = _qualified_eval([mk(adverse=1997.12)], spec)
    arm = _arm(rep, 0.07)
    assert arm["chronological_stress"]["spread_x1.5"]["censored"] is True
    assert arm["chronological"]["censored"] is False
    md = to_markdown(rep)
    section = md.split("## Stress kronologis", 1)[1]
    row = next(line for line in section.splitlines() if line.startswith("| 7% | fixed |"))
    spread_cell = row.split("|")[3]
    assert "cens" in spread_cell.lower(), f"sel spread_x1.5 tanpa penanda censored: {spread_cell!r}"


# --- MED-4 / N06 -------------------------------------------------------------------------------

@pytest.mark.parametrize("rate,policy", [(0.02, "fixed"), (0.02, "adaptive")])
def test_med4_under_floor_counts_match_independent_recount(rate, policy):
    units = make_units()
    paths = 120
    rep = evaluate(units, ILLUSTRATIVE_SPEC, paths=paths, synthetic=True)
    arm = _arm(rep, rate, policy)
    chrono = orc.run_path(units, ILLUSTRATIVE_SPEC, rate, policy, Stress())
    executed_idx = [i for i, lot in enumerate(chrono["lots"]) if lot > 0]
    assert arm["chronological"]["executed"] == len(executed_idx)
    segs = [units[i].segment for i in executed_idx]
    rows = orc.reference_blocks(segs, paths, 5, SEED)
    for st in stress_set():
        got = arm["bootstrap"][st.name]
        closed = [orc.run_path([units[executed_idx[j]] for j in row], ILLUSTRATIVE_SPEC, rate, policy, st)["executed"]
                  for row in rows]
        under = sum(c < 30 for c in closed)
        assert got["floor_closed_trades"] == 30
        assert got["paths_under_floor"] == under, st.name
        assert got["share_paths_under_floor"] == pytest.approx(under / paths)
        cpp = got["closed_trades_per_path"]
        assert (cpp["min"], cpp["max"]) == (min(closed), max(closed))
        assert cpp["p50"] == pytest.approx(float(np.percentile(closed, 50)))
    # Kontrol bahwa probe ini bermakna: di arm 2% memang ada jalur < floor.
    assert arm["bootstrap"]["base"]["paths_under_floor"] > 0


def test_med4_bootstrap_probabilities_match_independent_recount():
    # Sekalian memeriksa P(hit 50%) dan persentil ekuitas akhir jalur bootstrap dengan oracle.
    units = make_units()
    paths = 80
    rep = evaluate(units, ILLUSTRATIVE_SPEC, paths=paths, synthetic=True)
    arm = _arm(rep, 0.05, "adaptive")
    chrono = orc.run_path(units, ILLUSTRATIVE_SPEC, 0.05, "adaptive", Stress())
    idx = [i for i, lot in enumerate(chrono["lots"]) if lot > 0]
    rows = orc.reference_blocks([units[i].segment for i in idx], paths, 5, SEED)
    res = [orc.run_path([units[idx[j]] for j in row], ILLUSTRATIVE_SPEC, 0.05, "adaptive", Stress()) for row in rows]
    b = arm["bootstrap"]["base"]
    assert b["p_hit_50pct_loss"]["p"] == pytest.approx(np.mean([r["hit50"] for r in res]))
    assert b["p_ruin"]["p"] == pytest.approx(np.mean([r["ruin"] for r in res]))
    assert b["terminal_equity"]["p50"] == pytest.approx(float(np.percentile([r["terminal"] for r in res], 50)))
    assert b["max_drawdown_mtm"]["p95"] == pytest.approx(float(np.percentile([r["max_dd"] for r in res], 95)))


# --- pengganti probe P4 yang usang (butir 3) ---------------------------------------------------

def test_p4_updated_common_draws_from_executed_trades(monkeypatch):
    # Probe P4 lama menganggap panggilan simulate pertama per arm = satu-satunya panggilan kronologis.
    # Sesudah MED-2 ada 6 panggilan kronologis (base + 5 stress). Di sini panggilan dipisah menurut
    # bentuk indeks: P = 1 kronologis, P = paths bootstrap. Sifat yang diuji sama dengan P4 asli.
    paths = 40
    calls = []
    real = run_mod.simulate

    def spy(arr, idx, spec, rate, policy, stress, initial_equity=100.0):
        calls.append((rate, policy, stress.name, idx.copy()))
        return real(arr, idx, spec, rate, policy, stress, initial_equity)

    monkeypatch.setattr(run_mod, "simulate", spy)
    units = make_units()
    rep = evaluate(units, ILLUSTRATIVE_SPEC, paths=paths, synthetic=True)
    segs = np.array([u.segment for u in units])
    names = [s.name for s in stress_set()]
    n_boot_arms = 0
    for arm in rep["arms"]:
        key = (arm["base_rate"], arm["policy"])
        mine = [c for c in calls if c[:2] == key]
        chrono = [c for c in mine if c[3].shape[0] == 1]
        boots = [c for c in mine if c[3].shape[0] == paths]
        assert [c[2] for c in chrono] == names
        if "bootstrap" not in arm:
            assert not boots
            continue
        n_boot_arms += 1
        assert [c[2] for c in boots] == names
        first = boots[0][3]
        assert all(np.array_equal(first, c[3]) for c in boots)
        assert first.shape == (paths, arm["chronological"]["executed"])
        executed = {i for i, lot in enumerate(orc.run_path(units, ILLUSTRATIVE_SPEC, key[0], key[1], Stress())["lots"])
                    if lot > 0}
        assert set(np.unique(first).tolist()) <= executed
        blocks = first[:, : (first.shape[1] // 5) * 5].reshape(paths, -1, 5)
        assert np.all(segs[blocks] == segs[blocks[..., :1]])
    assert n_boot_arms >= 6


# --- pengganti fuzz P1 untuk spec sah (butir 3, LOW-2) -----------------------------------------

def test_p1_fuzz_valid_specs_only():
    # Fuzz P1 asli membangkitkan spec min_lot 1,0 dengan max_lot 0,5 (tidak sah). Versi ini memakai
    # max_lot >= min_lot sehingga tetap lolos bila LOW-2 diperbaiki (spec seperti itu ditolak).
    from xauusd.smallcap.simulate import simulate
    from xauusd.smallcap.units import to_arrays
    rng = np.random.Generator(np.random.PCG64(16))
    grids = [(0.01, 0.01), (0.1, 0.01), (0.1, 0.1), (1.0, 0.01)]
    hit = 0
    for _ in range(1500):
        side = int(rng.choice([1, -1]))
        entry = float(np.round(rng.uniform(1500, 3500), 2))
        dist = float(np.round(rng.uniform(0.3, 40), 2))
        stop = round(entry - side * dist, 2)
        win = rng.random() < 0.5
        u = mk(side=side, entry=entry, stop=stop, exit_mid=round(entry + side * dist * 1.5, 2) if win else stop,
               reason="TARGET" if win else "STOP", spread=float(np.round(rng.uniform(0, 0.5), 2)))
        min_lot, step = grids[rng.integers(len(grids))]
        spec = replace(ILLUSTRATIVE_SPEC, contract_size=float(rng.choice([1, 10, 100])), min_lot=min_lot,
                       lot_step=step, max_lot=max(min_lot, float(rng.choice([0.5, 50, 100]))),
                       leverage=float(rng.choice([100, 500, 2000])),
                       commission_per_lot_side=float(np.round(rng.uniform(0, 5), 2)),
                       slippage=float(np.round(rng.uniform(0, 0.3), 2)))
        rate = float(rng.choice([0.005, 0.01, 0.02, 0.03, 0.05, 0.07]))
        eq = float(np.round(rng.uniform(20, 5000), 2))
        r = simulate(to_arrays([u]), np.zeros((1, 1), int), spec, rate, "fixed", Stress(), eq)
        o = orc.run_path([u], spec, rate, "fixed", Stress(), eq)
        assert r["lots"][0, 0] == pytest.approx(o["lots"][0], abs=1e-12)
        assert {k: int(v[0]) for k, v in r["skips"].items()} == o["skips"]
        assert r["terminal"][0] == pytest.approx(o["terminal"], abs=1e-9)
        hit += o["executed"]
    assert 150 < hit < 1350
