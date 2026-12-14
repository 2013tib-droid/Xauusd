"""Simulator akun USD 100 (RQ-01): mekanika diuji dengan angka yang dihitung tangan."""

from dataclasses import replace
from unittest.mock import patch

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


# --- Perbaikan temuan QA lintas-agen (HIGH-1, MED-1..MED-5) -----------------------------------

import json
import math

from xauusd.smallcap import MIN_CLOSED_TRADES
from xauusd.smallcap import run as run_mod
from xauusd.smallcap.qualification import verify_manifest
from xauusd.smallcap.synthetic import SyntheticStream, verify_synthetic
from xauusd.smallcap.units import load_csv, units_digest, write_csv


def _market_like(n=60):
    """Aliran bertanggal 2024 yang bukan keluaran generator sintetis."""
    out = []
    for i in range(n):
        s = 1 if i % 2 else -1
        win = i % 3 != 0
        out.append(replace(unit(side=s, entry=2300.0, stop=2300.0 - s * 3.0,
                                exit_mid=2300.0 + s * (4.5 if win else -3.0),
                                reason="TARGET" if win else "STOP", segment=i // 20),
                           opened=f"2024-03-{i // 20 + 1:02d}T{i % 20:02d}:00:00+00:00",
                           closed=f"2024-03-{i // 20 + 1:02d}T{i % 20:02d}:30:00+00:00"))
    return out


def test_high1_synthetic_mode_refuses_foreign_stream():
    with pytest.raises(PermissionError):
        evaluate(_market_like(), SPEC, paths=10, synthetic=True)
    with pytest.raises(PermissionError):  # isi sintetis asli, tetapi kehilangan bukti asal
        evaluate(list(make_units(n=60)), SPEC, paths=10, synthetic=True)


def test_high1_tampered_or_forged_synthetic_stream_is_refused():
    s = make_units(n=60)
    swapped = list(s)
    swapped[5] = replace(s[5], exit_mid=s[5].exit_mid + s[5].side * 10)
    with pytest.raises(PermissionError):  # isi diubah, hash lama dibawa
        verify_synthetic(SyntheticStream(swapped, s.params, s.digest))
    forged = _market_like()
    with pytest.raises(PermissionError):  # hash dihitung ulang, tetapi tak bisa dibangkitkan ulang
        verify_synthetic(SyntheticStream(forged, s.params, units_digest(forged)))
    assert verify_synthetic(s)["units_sha256"] == units_digest(s)


def test_high1_cli_refuses_units_with_synthetic(tmp_path):
    write_csv(_market_like(), tmp_path / "u.csv")
    with pytest.raises(SystemExit):
        run_mod.main(["--synthetic", "--units", str(tmp_path / "u.csv"), "--paths", "10",
                      "--out", str(tmp_path / "o")])
    assert not (tmp_path / "o").exists()


def test_med1_short_stop_out_uses_margin_at_mark():
    # Short 0,02 lot, 1:40, stop-out 50%. Ekuitas di ask+slip 2024,70 = 50,30.
    # Margin entry 100 -> level 50,3% (lolos); margin di mark 101,235 -> 49,69% -> stop-out.
    spec = replace(SPEC, leverage=40, stop_out_level=50)
    u = unit(side=-1, entry=2000.0, stop=2003.0, exit_mid=2024.55, reason="STOP", adverse=2024.55)
    r = run([u, unit(i=1)], 0.07, spec=spec)
    assert r["lots"][0, 0] == pytest.approx(0.02)
    assert r["stop_out"][0] and r["terminal"][0] == pytest.approx(50.30)
    # Tepat di atas ambang tetap tidak stop-out (gap lebih kecil).
    u2 = replace(u, exit_mid=2024.0, adverse_mid=2024.0)
    assert not run([u2], 0.07, spec=spec)["stop_out"][0]


def test_med1_long_keeps_entry_margin_conservative():
    # Long: margin di mark lebih kecil; simulator tetap memakai margin entry (level lebih rendah).
    spec = replace(SPEC, leverage=40, stop_out_level=50)
    u = unit(side=1, entry=2000.0, stop=1997.0, exit_mid=1975.0, reason="STOP", adverse=1975.0)
    r = run([u], 0.07, spec=spec)
    worst = 100 + (1975.0 - 0.1 - 0.05 - (2000.0 + 0.1 + 0.05)) * 2
    assert r["stop_out"][0] == (worst / (0.02 * 100 * 2000.0 / 40) * 100 <= 50)


def test_med2_chronological_streams_are_stressed_for_every_arm():
    rep = evaluate(make_units(), SPEC, paths=20, synthetic=True)
    names = [s.name for s in stress_set()[1:]]
    for a in rep["arms"]:
        cs = a["chronological_stress"]
        assert list(cs) == names
        for n in names:
            assert cs[n]["opportunities"] == 300 and "skips" in cs[n] and "terminal_equity" in cs[n]
    # Arm NOT EVALUABLE tetap punya angka stress deskriptif, tanpa metrik inferensial.
    low = next(a for a in rep["arms"] if a["chronological"]["status"] == "NOT EVALUABLE")
    assert all("win_rate" not in c for c in low["chronological_stress"].values()
               if c["status"] == "NOT EVALUABLE")


def test_med2_stressed_chronology_matches_direct_simulation():
    units = make_units(n=120, seed=3)
    rep = evaluate(units, SPEC, paths=10, synthetic=True)
    arr = to_arrays(units)
    for a in rep["arms"][:4]:
        for st in stress_set()[1:]:
            r = simulate(arr, np.arange(len(units))[None, :], SPEC, a["base_rate"], a["policy"], st)
            c = a["chronological_stress"][st.name]
            assert c["executed"] == int(r["executed"][0])
            assert c["terminal_equity"] == pytest.approx(float(r["terminal"][0]))
            assert c["skips"] == {k: int(v[0]) for k, v in r["skips"].items()}


def test_med2_bootstrap_still_uses_common_draws_from_executed_trades(monkeypatch):
    captured = []
    real = run_mod.simulate

    def spy(arr, idx, spec, rate, policy, stress, initial_equity=100.0):
        captured.append((rate, policy, stress.name, idx.copy()))
        return real(arr, idx, spec, rate, policy, stress, initial_equity)

    monkeypatch.setattr(run_mod, "simulate", spy)
    units = make_units()
    rep = evaluate(units, SPEC, paths=50, synthetic=True)
    for a in rep["arms"]:
        if "bootstrap" not in a:
            continue
        calls = [c for c in captured if c[:2] == (a["base_rate"], a["policy"])]
        chrono = [c for c in calls if c[3].shape[0] == 1]
        boots = [c for c in calls if c[3].shape[0] == 50]
        assert [c[2] for c in chrono] == [s.name for s in stress_set()]
        assert [c[2] for c in boots] == [s.name for s in stress_set()]
        assert all(np.array_equal(boots[0][3], c[3]) for c in boots)
        assert boots[0][3].shape == (50, a["chronological"]["executed"])
        r = real(to_arrays(units), chrono[0][3], SPEC, a["base_rate"], a["policy"], BASE)
        assert set(np.unique(boots[0][3]).tolist()) <= set(np.flatnonzero(r["lots"][0] > 0).tolist())


@pytest.mark.parametrize("field", ["entry_mid", "entry_spread", "stop", "exit_mid", "exit_spread",
                                   "adverse_mid", "adverse_spread", "favorable_mid", "favorable_spread"])
@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_med3_non_finite_values_are_rejected(field, bad):
    with pytest.raises(ValueError):
        validate_stream([replace(unit(), **{field: bad})])


def test_med3_csv_with_nan_text_is_rejected(tmp_path):
    p = tmp_path / "u.csv"
    write_csv([unit(), unit(i=1)], p)
    text = p.read_text(encoding="utf-8").splitlines()
    cols = text[0].split(",")
    row = text[2].split(",")
    row[cols.index("exit_mid")] = "nan"
    p.write_text("\n".join([text[0], text[1], ",".join(row)]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="baris 3"):
        load_csv(p)


def test_med3_spec_rejects_non_finite():
    with pytest.raises(ValueError):
        replace(SPEC, slippage=math.nan)
    with pytest.raises(ValueError):
        replace(SPEC, leverage=math.inf)


def test_med4_bootstrap_reports_closed_trades_per_path():
    units = make_units()
    rep = evaluate(units, SPEC, paths=500, synthetic=True)
    arm = next(a for a in rep["arms"] if a["base_rate"] == 0.02 and a["policy"] == "fixed")
    arr = to_arrays(units)
    _, executed_idx = run_mod.chronological(arr, SPEC, 0.02, "fixed", BASE)
    idx = executed_idx[block_indices(arr["segment"][executed_idx], 500)]
    for st in stress_set():
        b = arm["bootstrap"][st.name]
        closed = simulate(arr, idx, SPEC, 0.02, "fixed", st)["executed"]
        assert b["floor_closed_trades"] == MIN_CLOSED_TRADES
        assert b["paths_under_floor"] == int(np.sum(closed < MIN_CLOSED_TRADES))
        assert b["share_paths_under_floor"] == pytest.approx(np.mean(closed < MIN_CLOSED_TRADES))
        assert b["closed_trades_per_path"]["min"] == int(closed.min())
        assert b["closed_trades_per_path"]["max"] <= arm["chronological"]["executed"]
    # Di data sintetis bawaan, arm 2% memang punya jalur di bawah floor: angka ini harus terlihat.
    assert arm["bootstrap"]["base"]["paths_under_floor"] > 0
    assert "bootstrap_trim" in rep


def _qualified(tmp_path=None):
    spec = replace(SPEC, qualified=True, source="uji", effective_date="2026-12-01")
    units = _market_like()
    manifest = {"units_sha256": units_digest(units), "spec_sha256": spec.digest(), "data_source": "uji",
                "reviewer": "peninjau uji", "reviewer_independent": True, "reviewed_at": "2026-12-02",
                "effective_date": "2026-12-02", "phase04_authorization": "keputusan uji"}
    return spec, units, manifest


def test_med5_qualified_path_requires_bound_manifest():
    spec, units, manifest = _qualified()
    with pytest.raises(PermissionError):  # flag saja tidak cukup
        evaluate(units, spec, paths=10, units_qualified=True)
    # Kontrol mekanika sintetis dengan gerbang operasional diisolasi.
    with patch("xauusd.smallcap.run._require_historical_qualification"):
        rep = evaluate(units, spec, paths=10, units_qualified=True, manifest=manifest)
    assert rep["label"] == "QUALIFIED INPUT" and rep["qualification"]["reviewer"] == "peninjau uji"
    other = list(units)
    other[0] = replace(units[0], exit_mid=units[0].exit_mid + 0.01)
    with pytest.raises(PermissionError, match="units_sha256"):
        evaluate(other, spec, paths=10, units_qualified=True, manifest=manifest)
    with pytest.raises(PermissionError, match="spec_sha256"):
        evaluate(units, replace(spec, leverage=1000), paths=10, units_qualified=True, manifest=manifest)
    for k, v in [("reviewer_independent", False), ("reviewer", " "), ("reviewed_at", "kemarin"),
                 ("phase04_authorization", ""), ("units_sha256", "abc")]:
        with pytest.raises(PermissionError):
            verify_manifest({**manifest, k: v}, units, spec)


def test_med5_spec_qualified_needs_source_and_effective_date(tmp_path):
    spec, units, manifest = _qualified()
    with pytest.raises(PermissionError, match="effective_date"):
        evaluate(units, replace(spec, effective_date=""), paths=10, units_qualified=True, manifest=manifest)
    raw = dict(spec.to_dict(), source="")
    (tmp_path / "s.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="source"):
        BrokerSpec.load(tmp_path / "s.json")


def test_med5_cli_requires_manifest(tmp_path):
    spec, units, manifest = _qualified()
    (tmp_path / "s.json").write_text(json.dumps(spec.to_dict()), encoding="utf-8")
    write_csv(units, tmp_path / "u.csv")
    with pytest.raises(SystemExit):
        run_mod.main(["--units", str(tmp_path / "u.csv"), "--spec", str(tmp_path / "s.json"),
                      "--paths", "10", "--out", str(tmp_path / "o")])
    (tmp_path / "m.json").write_text(json.dumps(manifest), encoding="utf-8")
    # Kontrol mekanika sintetis dengan gerbang operasional diisolasi.
    with patch("xauusd.smallcap.run._require_historical_qualification"):
        run_mod.main(["--units", str(tmp_path / "u.csv"), "--spec", str(tmp_path / "s.json"),
                      "--manifest", str(tmp_path / "m.json"), "--paths", "10", "--out", str(tmp_path / "o")])
    rep = json.loads((tmp_path / "o" / "smallcap.json").read_text(encoding="utf-8"))
    assert rep["label"] == "QUALIFIED INPUT" and rep["qualification"]["units_sha256"] == manifest["units_sha256"]


def test_low4_wilson_is_exact_at_the_edges():
    for n in (3, 10, 13, 10_000):
        assert wilson(0, n)[0] == 0.0 and wilson(n, n)[1] == 1.0


def test_low1_stop_inside_entry_spread_and_negative_nights_rejected():
    with pytest.raises(ValueError):
        unit(stop=1999.95).validate()  # bid entry 1999,90 sudah di bawah stop
    with pytest.raises(ValueError):
        unit(nights=-1).validate()


# --- Mutan yang lolos dari tes penulis di uji mutasi (M02, M05, M08, M09, M10, M13) ------------
# Lihat reports/XAUUSD_SMALLCAP_SIMULATOR_QA_RESOLUTION.md, bagian "Uji mutasi". Tes ini hanya
# mengunci perilaku yang sudah ada dan terdokumentasi; logika simulator tidak diubah.

from xauusd.smallcap import SEED


def test_m02_min_lot_is_checked_before_margin():
    # Anggaran 1 USD tidak cukup untuk 0,01 lot (stop 10 USD/oz) DAN margin 0,01 lot di 1:10
    # (200 USD) melebihi ekuitas. Preregistrasi: lot dihitung dulu, jadi alasannya MIN_LOT.
    r = run([unit(stop=1990.0)], 0.01, spec=replace(SPEC, leverage=10))
    assert r["skips"]["MIN_LOT"][0] == 1
    assert r["skips"]["MARGIN"][0] == 0
    assert r["executed"][0] == 0


def test_m05_half_capital_threshold_is_half_of_initial_equity_not_50_usd():
    # Modal 1.000, risiko 50%: 500 / 40,20 per oz -> 12 oz (0,12 lot), margin 48 USD.
    # Mark terburuk bid 1948,90 - 0,05 = 1948,85 -> rugi 51,30 x 12 = 615,60 -> ekuitas 384,40:
    # di bawah 500 (50% modal awal), jauh di atas 50 USD.
    u = unit(stop=1960.0, exit_mid=2010.0, adverse=1949.0)
    r = simulate(to_arrays([u]), np.zeros((1, 1), int), SPEC, 0.50, "fixed", BASE, 1000.0)
    assert r["lots"][0, 0] == pytest.approx(0.12)
    assert r["min_equity"][0] == pytest.approx(384.40)
    assert r["hit50"][0] and not r["stop_out"][0]


def test_m08_commission_is_charged_on_both_sides_in_sizing():
    # Long biasa: 3,20 USD/oz -> 320 per lot + komisi 2 x 20 = 360 per lot = 3,60 per step.
    # Anggaran 7% x 100 = 7 -> 1 step (dengan komisi satu sisi: 3,40 per step -> 2 step).
    spec = replace(SPEC, commission_per_lot_side=20.0)
    r = run([unit()], 0.07, spec=spec)
    assert r["lots"][0, 0] == pytest.approx(0.01)
    assert r["planned_pct"][0, 0] == pytest.approx(3.60)
    assert r["terminal"][0] == pytest.approx(100 + 4.20 - 0.40)
    # Kasus short tangan di atas: risiko rencana 0,03 x (220 + 7) = 6,81, bukan 0,03 x 223,5.
    r = run([unit(side=-1, stop=2002.0, exit_mid=2001.9, reason="STOP")], 0.07,
            spec=replace(SPEC, commission_per_lot_side=3.5))
    assert r["planned_pct"][0, 0] == pytest.approx(6.81)


def test_m09_bootstrap_uses_preregistered_seed():
    # Preregistrasi: PCG64 seed 20261207. Dengan satu segmen, posisi awal tiap blok sama
    # dengan draw `integers(0, n)` dari generator ber-seed itu. Tes membandingkan dengan
    # generator NumPy yang sama di proses ini, bukan dengan angka yang dibekukan (aliran
    # PCG64 -> integers tidak dijamin stabil lintas versi NumPy).
    assert SEED == 20261207
    n, paths, block = 23, 40, 5
    idx = block_indices(np.zeros(n, int), paths)
    first = np.random.Generator(np.random.PCG64(20261207)).integers(0, n, size=(paths, -(-n // block)))
    assert np.array_equal(idx[:, ::block], first)


def test_m10_leverage_stress_halves_leverage_in_margin_check():
    # 1:25 -> margin 0,01 lot = 80 USD (masuk). Stress leverage x0,5 -> 1:12,5 -> 160 USD > 100.
    spec = replace(SPEC, leverage=25)
    assert run([unit()], 0.05, spec=spec)["executed"][0] == 1
    lev = next(s for s in stress_set() if s.name == "leverage_x0.5")
    r = run([unit()], 0.05, spec=spec, stress=lev)
    assert r["skips"]["MARGIN"][0] == 1 and r["executed"][0] == 0


def test_m13_hwm_is_raised_by_best_mark_before_worst_mark():
    # Tafsiran terdokumentasi (docs/SMALL_CAPITAL_SIMULATOR.md, "Batas yang disengaja"; diterima
    # QA lintas-agen sebagai INFO-6): di dalam satu trade HWM dinaikkan dulu oleh mark terbaik,
    # lalu mark terburuk dinilai terhadap HWM itu.
    # Long 7% x 100 = 7 / 3,20 -> 0,02 lot (2 oz). Entry ask+slip 2000,15.
    # Mark terbaik bid 2011,90 - 0,05 = 2011,85 -> 123,40; terburuk 1997,85 -> 95,40;
    # exit 2000,35 -> 100,40.
    swing = unit(0, stop=1997.0, exit_mid=2000.5, reason="TIME", adverse=1998.0, favorable=2012.0)
    probe = unit(1)
    f = run([swing, probe], 0.07, "fixed")
    a = run([swing, probe], 0.07, "adaptive")
    assert f["lots"][0, 0] == pytest.approx(0.02) and a["lots"][0, 0] == pytest.approx(0.02)
    assert a["terminal"][0] != f["terminal"][0]  # ukuran trade kedua memang berbeda
    # Drawdown MTM dari HWM 123,40 (bukan dari 100): (123,40 - 95,40) / 123,40.
    assert f["max_dd"][0] == pytest.approx((123.40 - 95.40) / 123.40)
    # Sizing trade kedua: fixed 100,40 x 7% = 7,028 -> 2 step. Adaptive: DD dari HWM 123,40 =
    # 18,6% -> x0,75 -> 5,271 -> 1 step. Kalau HWM tidak dinaikkan mark terbaik, DD = 0 -> 2 step.
    assert f["lots"][0, 1] == pytest.approx(0.02)
    assert a["lots"][0, 1] == pytest.approx(0.01)


# --- B16 perbaikan: MED-A (reset per fold), MED-B (skip hulu), LOW-A/B/C, LOW-1b, LOW-2 -------------

QSPEC = replace(SPEC, qualified=True, source="uji", effective_date="2026-12-01")


def _q(units, spec=QSPEC, paths=10, **kw):
    """Evaluasi lewat jalur qualified dengan manifest uji yang terikat ke `units`."""
    manifest = {"units_sha256": units_digest(units), "spec_sha256": spec.digest(), "data_source": "uji",
                "reviewer": "peninjau uji", "reviewer_independent": True, "reviewed_at": "2026-12-02",
                "effective_date": "2026-12-02", "phase04_authorization": "keputusan uji"}
    # Kontrol mekanika sintetis dengan gerbang operasional diisolasi.
    with patch("xauusd.smallcap.run._require_historical_qualification"):
        return evaluate(units, spec, paths=paths, units_qualified=True, manifest=manifest, **kw)


def _arm_of(rep, rate, policy="fixed"):
    return next(a for a in rep["arms"] if a["base_rate"] == rate and a["policy"] == policy)


def _loss(i, **kw):
    # Long kena stop: mid exit 1997,1 -> bid 1997,0 = stop (menyentuh, LOW-1b).
    return unit(i, stop=1997.0, exit_mid=1997.1, reason="STOP", **kw)


def skip(i, reason, signal=True, minute=10, **kw):
    t = f"2030-01-01T{i:02d}:{minute:02d}:00+00:00"
    nan = math.nan
    e, sp, st = (2000.0, 0.2, 1997.0) if signal else (nan, nan, nan)
    base = dict(segment=0, opened=t, closed=t, side=1, entry_mid=e, entry_spread=sp, stop=st, exit_mid=nan,
                exit_spread=nan, exit_reason="SKIPPED", adverse_mid=nan, adverse_spread=nan, favorable_mid=nan,
                favorable_spread=nan, skip_reason=reason)
    base.update(kw)
    return Unit(**base)


def test_meda_fold_scoring_resets_account_hand_numbers():
    # 7% fixed, 0,02 lot (7 / 3,20 = 2,19 step).
    # Fold 0: kalah 2 x (1996,95 - 2000,15) = -6,40 -> 93,60.
    # Fold 1 akun baru: menang 2 x (2004,35 - 2000,15) = +8,40 -> 108,40.
    # Kontinuitas: 93,60 x 7% = 6,552 / 3,20 = 2,05 -> 0,02 lot -> 93,60 + 8,40 = 102,00.
    units = [_loss(0, fold=0, segment=0), unit(1, fold=1, segment=1)]
    a = _arm_of(_q(units), 0.07)
    f0, f1 = a["fold_scoring"]
    assert (f0["fold"], f1["fold"]) == (0, 1)
    assert f0["chronological"]["terminal_equity"] == pytest.approx(93.60)
    assert f1["chronological"]["terminal_equity"] == pytest.approx(108.40)
    assert a["simulation"] == "continuity"
    assert a["chronological"]["terminal_equity"] == pytest.approx(102.00)
    s = a["fold_summary"]
    assert (s["folds"], s["folds_evaluated"], s["folds_not_evaluable"], s["executed"]) == (2, 0, 2, 2)
    assert "TIDAK DIHITUNG" in s["cross_fold_probability"]


def test_meda_ruin_in_one_fold_does_not_carry_into_next_fold():
    # Fold 0: gap ke 1940 -> mark terburuk 100 + 2 x (1939,85 - 2000,15) = -20,60 -> ruin.
    gap = unit(0, stop=1997.0, exit_mid=1940.0, reason="STOP", fold=0, segment=0)
    units = [gap, unit(1, fold=1, segment=1)]
    a = _arm_of(_q(units), 0.07)
    f0, f1 = (f["chronological"] for f in a["fold_scoring"])
    assert f0["ruin"] and f0["stop_out"]
    assert not f1["ruin"] and f1["executed"] == 1 and f1["terminal_equity"] == pytest.approx(108.40)
    c = a["chronological"]  # kontinuitas: akun mati, peluang fold 1 tercatat RUINED
    assert c["ruin"] and c["skips"]["RUINED"] == 1 and c["executed"] == 1


def test_meda_fold_bootstrap_uses_only_that_folds_trades_and_fresh_account():
    units = make_units(n=300, folds=2)
    rep = evaluate(units, ILLUSTRATIVE_SPEC, paths=30, synthetic=True)
    assert rep["folds"] == [0, 1]
    a = _arm_of(rep, 0.05)
    for f in a["fold_scoring"]:
        sub = [u for u in units if u.fold == f["fold"]]
        arr = to_arrays(sub)
        chrono, ex = run_mod.chronological(arr, ILLUSTRATIVE_SPEC, 0.05, "fixed", BASE)
        assert f["chronological"] == chrono and chrono["opportunities"] == 150
        local = block_indices(arr["segment"][ex], 30)
        assert f["bootstrap"] == run_mod.monte_carlo(arr, ILLUSTRATIVE_SPEC, 0.05, "fixed", ex[local])
    # Fold 1 dimulai dari modal awal, kontinuitas membawa ekuitas fold 0.
    assert a["fold_scoring"][1]["chronological"]["terminal_equity"] != a["chronological"]["terminal_equity"]
    assert a["fold_summary"]["opportunities"] == 300


def test_meda_single_fold_equals_continuity():
    rep = evaluate(make_units(n=120), ILLUSTRATIVE_SPEC, paths=8, synthetic=True)
    for a in rep["arms"]:
        (f,) = a["fold_scoring"]
        assert f["chronological"] == a["chronological"]
        assert f.get("bootstrap") == a.get("bootstrap")


def test_meda_fold_and_segment_validation():
    with pytest.raises(ValueError, match="fold"):
        validate_stream([unit(0, fold=1, segment=0), unit(1, fold=0, segment=1)])
    with pytest.raises(ValueError, match="segmen menyeberang"):
        validate_stream([unit(0, fold=0, segment=0), unit(1, fold=1, segment=0)])
    for bad in (-1, True, 1.0):
        with pytest.raises(ValueError, match="fold"):
            unit(fold=bad).validate()


def test_meda_csv_without_fold_column_is_refused(tmp_path):
    p = tmp_path / "u.csv"
    write_csv([unit(0), unit(1)], p)
    lines = p.read_text(encoding="utf-8").splitlines()
    cut = [",".join(line.split(",")[:-2]) for line in lines]  # buang fold dan skip_reason
    p.write_text("\n".join(cut) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="kolom unit hilang"):
        load_csv(p)


def test_meda_continuity_is_labelled_in_json_and_markdown():
    rep = _q([_loss(0, fold=0, segment=0), unit(1, fold=1, segment=1)])
    assert "TIDAK dipakai untuk seleksi, DSR/PBO" in rep["continuity"]
    assert "akun baru" in rep["scoring"]
    md = run_mod.to_markdown(rep)
    assert "## Skor per fold" in md and "## Simulasi kontinuitas (`continuity`)" in md
    assert "TIDAK dipakai untuk seleksi" in md
    assert md.index("## Skor per fold") < md.index("## Simulasi kontinuitas")


def test_medb_upstream_skip_in_denominator_never_executed():
    with_skip = [unit(0), skip(0, "BLACKOUT"), unit(1)]
    a = _arm_of(_q(with_skip), 0.07)["chronological"]
    b = _arm_of(_q([unit(0), unit(1)]), 0.07)["chronological"]
    assert (a["opportunities"], a["executed"]) == (3, 2)
    assert a["upstream_skips"] == {"BLACKOUT": 1, "EXPOSURE_CAP": 0, "MISSING_EVIDENCE": 0}
    assert a["skip_rates"]["BLACKOUT"] == pytest.approx(1 / 3)
    assert a["skip_rates"]["MIN_LOT"] == 0
    assert set(a["skips"]) == {"MIN_LOT", "MARGIN", "RUINED"}
    assert a["terminal_equity"] == pytest.approx(b["terminal_equity"])
    assert a["max_drawdown_mtm"] == pytest.approx(b["max_drawdown_mtm"])


def test_medb_upstream_skip_does_not_break_losing_streak_and_may_sit_inside_open_trade():
    # EXPOSURE_CAP di menit 10, di dalam posisi unit 0 (00:00-00:30): sah untuk unit skip.
    units = [_loss(0), skip(0, "EXPOSURE_CAP"), _loss(1)]
    validate_stream(units)
    c = _arm_of(_q(units), 0.07)["chronological"]
    assert c["longest_losing_streak"] == 2 and c["upstream_skips"]["EXPOSURE_CAP"] == 1


def test_medb_upstream_reason_precedes_ruined():
    gap = unit(0, stop=1997.0, exit_mid=1940.0, reason="STOP")
    c = _arm_of(_q([gap, skip(0, "BLACKOUT", minute=45), unit(1)]), 0.07)["chronological"]
    assert c["upstream_skips"]["BLACKOUT"] == 1 and c["skips"]["RUINED"] == 1 and c["opportunities"] == 3


def test_medb_skip_unit_validation():
    skip(0, "MISSING_EVIDENCE", signal=False).validate()  # harga sinyal boleh kosong semua
    bad = [
        skip(0, "NEWS"),                                   # alasan tidak dikenal
        skip(0, "BLACKOUT", exit_mid=2001.0),              # skip dengan harga eksekusi
        skip(0, "BLACKOUT", exit_reason="TARGET"),
        skip(0, "BLACKOUT", stop=math.nan),                # harga sinyal sebagian
        skip(0, "BLACKOUT", censored=True),
        skip(0, "BLACKOUT", closed="2030-01-01T00:20:00+00:00"),
        skip(0, "BLACKOUT", stop=2001.0),                  # stop di sisi yang salah
        replace(unit(0), exit_reason="SKIPPED"),          # SKIPPED tanpa skip_reason
    ]
    for u in bad:
        with pytest.raises(ValueError):
            u.validate()


def test_medb_simulate_refuses_upstream_skip_units():
    arr = to_arrays([unit(0), skip(0, "BLACKOUT")])
    with pytest.raises(ValueError, match="skip hulu"):
        simulate(arr, np.arange(2)[None, :], SPEC, 0.07, "fixed", BASE)


def test_medb_csv_round_trip_and_empty_cell_only_for_skip_units(tmp_path):
    units = [unit(0), skip(0, "MISSING_EVIDENCE", signal=False), unit(1)]
    p = tmp_path / "u.csv"
    write_csv(units, p)
    back = load_csv(p)
    validate_stream(back)
    assert units_digest(back) == units_digest(units)
    write_csv([unit(0)], p)
    lines = p.read_text(encoding="utf-8").splitlines()
    cols = lines[1].split(",")
    cols[lines[0].split(",").index("exit_mid")] = ""
    p.write_text(lines[0] + "\n" + ",".join(cols) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        validate_stream(load_csv(p))


def test_medb_markdown_shows_upstream_skips():
    md = run_mod.to_markdown(_q([unit(0), skip(0, "BLACKOUT"), unit(1)]))
    assert "Skip hulu BLACKOUT/EXPOSURE_CAP/MISSING_EVIDENCE" in md
    assert "| 7% | fixed | NOT EVALUABLE | 2/3 | 1 / 0 / 0 |" in md


def test_low1b_stop_exit_must_touch_stop_and_generator_complies():
    with pytest.raises(ValueError, match="STOP"):
        unit(stop=1990.0, exit_mid=1995.0, reason="STOP", adverse=1995.0).validate()
    stops = [u for u in make_units() if u.exit_reason == "STOP"]
    assert stops and all(u.side * (u.adverse_mid - u.side * 0.5 * u.adverse_spread - u.stop) <= 1e-9 for u in stops)


def test_low2_spec_rejects_max_lot_below_min_lot():
    with pytest.raises(ValueError, match="max_lot"):
        replace(SPEC, min_lot=0.1, max_lot=0.05)


def test_lowa_qualified_must_be_boolean_true(tmp_path):
    for flag in ("false", "no", 1, "true"):
        assert replace(QSPEC, qualified=flag).qualification_problems()
    raw = dict(QSPEC.to_dict(), qualified="true")
    (tmp_path / "s.json").write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="boolean"):
        BrokerSpec.load(tmp_path / "s.json")


@pytest.mark.parametrize("ie", [math.nan, math.inf, 0.0, -100.0, True])
def test_lowb_initial_equity_must_be_positive_finite(ie, tmp_path):
    with pytest.raises(ValueError, match="initial_equity"):
        evaluate(make_units(n=40), ILLUSTRATIVE_SPEC, paths=4, synthetic=True, initial_equity=ie)
    with pytest.raises(ValueError, match="initial_equity"):
        simulate(to_arrays([unit()]), np.zeros((1, 1), int), SPEC, 0.05, "fixed", BASE, ie)


def test_lowb_cli_rejects_nan_initial_equity(tmp_path):
    with pytest.raises(ValueError):
        run_mod.main(["--synthetic", "--initial-equity", "nan", "--paths", "4", "--out", str(tmp_path / "o")])
    assert not (tmp_path / "o").exists()


def test_lowc_censored_chronological_stress_marked_in_markdown():
    # Long TARGET, adverse mid 1997,12: base bid 1997,02 > stop; spread x1,5: 1996,97 <= stop -> censored.
    rep = _q([unit(adverse=1997.12)])
    a = _arm_of(rep, 0.07)
    assert a["chronological_stress"]["spread_x1.5"]["censored"] and not a["chronological"]["censored"]
    row = next(line for line in run_mod.to_markdown(rep).split("## Stress kronologis", 1)[1].splitlines()
               if line.startswith("| 7% | fixed |"))
    assert "cens" in row.split("|")[3] and "cens" not in row.split("|")[2]


def test_med4_owner_decision_recorded():
    rep = evaluate(make_units(n=60), ILLUSTRATIVE_SPEC, paths=4, synthetic=True)
    assert "Diputuskan owner 9 Desember 2026: v1.1 dipertahankan" in rep["bootstrap_trim"]
    assert "Belum diputuskan" not in rep["bootstrap_trim"]


# --- v1.26: lot step lebih halus dari lot minimum (GOLD.i# dilaporkan owner) dan kontrak micro -----

def test_fine_lot_step_below_min_lot_is_floored_by_step_not_min_lot():
    # Spec yang dilaporkan owner untuk GOLD.i# (belum diverifikasi export): kontrak 100, min 0,01, step 0,001.
    fine = replace(SPEC, lot_step=0.001)
    # risiko/oz 3,20 -> 320 per lot. 7% x 100 = 7,00 -> floor(7 / 0,32) = 21 step = 0,021 lot.
    r = run([unit()], 0.07, spec=fine)
    assert r["lots"][0, 0] == pytest.approx(0.021)
    assert r["terminal"][0] == pytest.approx(100 + 4.20 * 2.1)   # 108,82
    # Step 0,01 untuk unit yang sama: hanya 0,02 lot.
    assert run([unit()], 0.07)["lots"][0, 0] == pytest.approx(0.02)
    # 0,5%: anggaran 0,50 -> 1 step < 10 step minimum -> skip MIN_LOT, risiko tidak dibesarkan.
    r = run([unit()], 0.005, spec=fine)
    assert r["skips"]["MIN_LOT"][0] == 1 and r["executed"][0] == 0


def test_micro_contract_one_oz_per_lot():
    # Kontrak HIPOTETIS 1 oz/lot (lead tak terverifikasi untuk XM Micro); hanya mekanika.
    micro = replace(SPEC, contract_size=1)
    # 3,20 per lot; 1% x 100 = 1,00 -> floor(1 / 0,032) = 31 step = 0,31 lot = 0,31 oz.
    r = run([unit()], 0.01, spec=micro)
    assert r["lots"][0, 0] == pytest.approx(0.31)
    assert r["terminal"][0] == pytest.approx(100 + 4.20 * 0.31)
    assert r["planned_pct"][0, 0] == pytest.approx(0.31 * 3.20)  # 0,992% <= 1%


def test_spec_load_ignores_annotations_but_rejects_unknown_keys(tmp_path):
    import json as _json
    base = {k: v for k, v in SPEC.to_dict().items()}
    p = tmp_path / "s.json"
    p.write_text(_json.dumps({**base, "_note": "x", "_checks": ["A"], "_symbol": "GOLD.i#"}))
    assert BrokerSpec.load(p).digest() == SPEC.digest()
    p.write_text(_json.dumps({**base, "margin_rate": 1.0}))
    with pytest.raises(TypeError):
        BrokerSpec.load(p)
