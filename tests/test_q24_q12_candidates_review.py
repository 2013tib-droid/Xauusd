"""Q24 — review independen kandidat Q12-F1 (`0c169a9`) dan Q12-F2 (`41a08f5`).

Sesi peninjau bukan penulis kandidat. Semua uji sintetis (Linux); tidak ada data pasar,
holdout, MT5 atau order. Oracle Q12-F2 di bawah ditulis ulang dari preregistrasi
(`simulate.py` docstring langkah 1–6) memakai Fraction, bukan disalin dari kandidat.
"""

from dataclasses import replace
from fractions import Fraction
import random

import numpy as np
import pytest

from test_q3_independent import SPEC, opportunity
from xauusd.smallcap import run as smallcap_run
from xauusd.smallcap import synthetic as smallcap_synthetic
from xauusd.smallcap.run import evaluate
from xauusd.smallcap.simulate import simulate
from xauusd.smallcap.spec import BrokerSpec, Stress, stress_set
from xauusd.smallcap.units import to_arrays, units_digest


def F(x):
    return Fraction(str(x))


# ---------------------------------------------------------------------------------------------
# Q12-F1 — jalur QUALIFIED INPUT tidak boleh tercapai dari klaim pemanggil
# ---------------------------------------------------------------------------------------------

def _klaim(units, spec):
    return dict(units_sha256=units_digest(units), spec_sha256=spec.digest(),
                data_source="fixture sintetis", reviewer="pemanggil", reviewer_independent=True,
                reviewed_at="2026-12-01", effective_date="2026-12-01",
                phase04_authorization="klaim pemanggil")


QSPEC = replace(SPEC, qualified=True, source="klaim", effective_date="2026-12-01")


class _DictPalsu(dict):
    """Manifest yang mengaku cocok dengan hash apa pun."""

    def get(self, key, default=None):
        return super().get(key, default)

    def __getitem__(self, key):
        return super().__getitem__(key)


@pytest.mark.parametrize("variasi", ["polos", "subclass_dict", "gerbang_03c_dibuka",
                                     "gerbang_dan_verify_manifest_dibuka"])
def test_f1_api_selalu_blocked(monkeypatch, variasi):
    units = [opportunity(12, 1)]
    manifest = _klaim(units, QSPEC)
    if variasi == "subclass_dict":
        manifest = _DictPalsu(manifest)
    if variasi.startswith("gerbang"):
        monkeypatch.setattr(smallcap_run, "qualification_gate", lambda *a, **k: None)
    if variasi == "gerbang_dan_verify_manifest_dibuka":
        monkeypatch.setattr(smallcap_run, "verify_manifest", lambda *a, **k: {"palsu": True})
    called = []
    monkeypatch.setattr(smallcap_run, "_sample", lambda *a, **k: called.append(1) or {})
    with pytest.raises(PermissionError, match="BLOCKED"):
        evaluate(units, QSPEC, units_qualified=True, manifest=manifest, paths=1)
    assert not called, "simulasi berjalan sebelum penolakan"


@pytest.mark.parametrize("env", [{}, {"XAUUSD_PHASE04_AUTHORIZED": "1", "QUALIFIED": "true"}])
def test_f1_cli_blocked_tanpa_membaca_berkas_apa_pun(monkeypatch, tmp_path, env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    units = tmp_path / "units.csv"
    units.write_text("bukan csv")
    for name in ("load_csv", "load_manifest"):
        monkeypatch.setattr(smallcap_run, name, lambda *_: pytest.fail("berkas dibaca"))
    monkeypatch.setattr(BrokerSpec, "load", classmethod(lambda *_: pytest.fail("spec dibaca")))
    out = tmp_path / "out"
    with pytest.raises(PermissionError, match="BLOCKED"):
        smallcap_run.main(["--units", str(units), "--spec", "tidak-ada.json",
                           "--manifest", "tidak-ada.json", "--out", str(out)])
    assert not out.exists()


def test_f1_label_sintetis_tidak_bisa_dipalsukan_untuk_aliran_lain():
    # Aliran pasar biasa (list Unit) tidak boleh mendapat label SYNTHETIC.
    with pytest.raises(PermissionError):
        evaluate([opportunity(12, 1)], SPEC, synthetic=True, paths=1)
    # Aliran generator yang isinya diubah (digest dibawa ikut disesuaikan) tetap ditolak,
    # karena pembangkitan ulang dari parameter tidak cocok.
    stream = smallcap_synthetic.make_units()
    forged = [replace(stream[0], exit_mid=stream[0].exit_mid + 1), *stream[1:]]
    stream = smallcap_synthetic.SyntheticStream(forged, stream.params, units_digest(forged))
    with pytest.raises(PermissionError):
        evaluate(stream, SPEC, synthetic=True, paths=1)


def test_f1_qualified_false_tetap_ditolak_lebih_dulu():
    units = [opportunity(12, 1)]
    with pytest.raises(PermissionError, match="belum qualified"):
        evaluate(units, SPEC, units_qualified=True, manifest=_klaim(units, SPEC), paths=1)


# ---------------------------------------------------------------------------------------------
# Q12-F2 — oracle Fraction independen untuk compounding di ambang grid lot
# ---------------------------------------------------------------------------------------------

def _mult(dd):
    return Fraction(1) if dd < Fraction(1, 10) else Fraction(3, 4) if dd < Fraction(1, 5) else Fraction(1, 2)


def oracle(units, spec, rate, policy, stress, equity):
    """Lot per trade menurut preregistrasi, aritmetika eksak. Hanya jalur tanpa stop-out."""
    cs, step = F(spec.contract_size), F(spec.lot_step)
    min_steps = -(-F(spec.min_lot) // step)
    max_steps = F(spec.max_lot) // step
    slip = F(spec.slippage) * F(stress.slippage)
    comm = F(spec.commission_per_lot_side) * F(stress.commission)
    lev = F(spec.leverage) * F(stress.leverage)
    half = F(stress.spread) / 2
    fin = F(spec.financing_per_lot_night)
    eq = hwm = F(equity)
    lots = []
    for u in units:
        mult = _mult((hwm - eq) / hwm) if policy == "adaptive" else 1
        allowance = u.carry_nights if u.carry_nights is not None else u.nights
        per_lot = (u.side * (F(u.entry_mid) - F(u.stop)) + half * F(u.entry_spread) + 2 * slip) * cs \
            + 2 * comm + allowance * max(0, fin)
        n = min(max_steps, F(rate) * eq * mult // (per_lot * step))
        lot = n * step
        if n < min_steps or lot * cs * F(u.entry_mid) / lev > eq:
            lots.append(Fraction(0))
            continue
        entry = F(u.entry_mid) + u.side * (half * F(u.entry_spread) + slip)

        def at(mid, spread):
            px = F(mid) - u.side * (half * F(spread) + slip)
            return eq + u.side * (px - entry) * lot * cs - 2 * comm * lot - u.nights * fin * lot

        worst, best = at(u.adverse_mid, u.adverse_spread), at(u.favorable_mid, u.favorable_spread)
        margin_mark = lot * cs * max(F(u.entry_mid), F(u.adverse_mid) - u.side * (half * F(u.adverse_spread) + slip)) / lev
        assert worst > 0 and worst / margin_mark * 100 > F(spec.stop_out_level), "fixture harus bebas stop-out"
        hwm = max(hwm, best)
        eq = at(u.exit_mid, u.exit_spread)
        hwm = max(hwm, eq)
        lots.append(lot)
    return lots


def _path_di_ambang(rng, spec, rate, n_trades, equity=100):
    """Trade acak yang tiap stop-nya dibuat agar anggaran berikutnya tepat k x biaya x step,
    lalu digeser 0 / +0,01 / -0,01 USD/oz supaya ketiga sisi ambang teruji."""
    cs, step, slip, comm = F(spec.contract_size), F(spec.lot_step), F(spec.slippage), F(spec.commission_per_lot_side)
    half = Fraction(1, 2)
    eq = F(equity)
    units = []
    for _ in range(n_trades):
        side = rng.choice((1, -1))
        spread = F(rng.choice(("0.1", "0.2", "0.3")))
        k = rng.choice((10, 10, 10, 16, 20, 25, 32, 40, 50))  # 10 = tepat lot minimum
        cost = F(rate) * eq / (k * step)
        distance = (cost - 2 * comm) / cs - half * spread - 2 * slip
        distance += F(rng.choice(("0", "0", "0.01", "-0.01")))
        if distance < 1 or distance.denominator not in (1, 2, 4, 5, 8, 10, 16, 20, 25, 40, 50, 80,
                                                                         100, 125, 200, 250, 400, 500, 1000):
            distance = F("12.5")
        # Gerak dalam sen; kerugian dibatasi agar tidak pernah menyentuh stop-out.
        move = Fraction(rng.randint(-250, 900), 100)
        entry = F(rng.choice(("1999.95", "2000", "2412.37", "3718.1")))
        unit = opportunity(1, 1, side=side, entry_mid=float(entry), entry_spread=float(spread),
                           stop=float(entry - side * distance), exit_mid=float(entry + side * move),
                           exit_spread=float(spread), exit_reason="TIME",
                           adverse_mid=float(entry + side * min(0, move)), adverse_spread=float(spread),
                           favorable_mid=float(entry + side * max(0, move)), favorable_spread=float(spread))
        unit.validate()
        units.append(unit)
        lot = min(F(spec.max_lot) // step, F(rate) * eq // (((distance + half * spread + 2 * slip) * cs + 2 * comm)
                                                            * step)) * step
        if lot >= F(spec.min_lot):
            eq += (move - spread - 2 * slip) * lot * cs - 2 * comm * lot
    return units


ZERO_COMM = replace(SPEC, commission_per_lot_side=0, max_lot=50)
WITH_COMM = replace(SPEC, commission_per_lot_side=0.05, max_lot=50)


@pytest.mark.parametrize("spec", [ZERO_COMM, WITH_COMM], ids=["tanpa_komisi", "komisi_0.05"])
@pytest.mark.parametrize("rate", [0.005, 0.02, 0.07])
@pytest.mark.parametrize("policy", ["fixed", "adaptive"])
def test_f2_oracle_acak_di_ambang(spec, rate, policy):
    rng = random.Random(f"q24-{spec.commission_per_lot_side}-{rate}-{policy}")
    equity = {0.005: 2400, 0.02: 100, 0.07: 100}[rate]
    n_paths, n_trades = 120, 12
    mismatches = []
    for p in range(n_paths):
        units = _path_di_ambang(rng, spec, rate, n_trades, equity)
        expected = oracle(units, spec, rate, policy, Stress(), equity)
        got = simulate(to_arrays(units), np.arange(len(units))[None, :], spec, rate, policy, Stress(), equity)
        got_lots = [F(x) for x in got["lots"][0]]
        if got_lots != expected:
            mismatches.append((p, [float(x) for x in expected], [float(x) for x in got_lots]))
    assert not mismatches, mismatches[:3]


@pytest.mark.parametrize("stress", stress_set(), ids=lambda s: s.name)
def test_f2_oracle_stress_set(stress):
    rng = random.Random(f"q24-stress-{stress.name}")
    for _ in range(80):
        units = _path_di_ambang(rng, WITH_COMM, 0.02, 10)
        expected = oracle(units, WITH_COMM, 0.02, "fixed", stress, 100)
        got = simulate(to_arrays(units), np.arange(len(units))[None, :], WITH_COMM, 0.02, "fixed", stress, 100)
        assert [F(x) for x in got["lots"][0]] == expected


def test_f2_bootstrap_multi_jalur_sama_dengan_jalur_tunggal():
    # Cache saldo eksak per jalur tidak boleh bocor antarjalur dalam satu panggilan P > 1.
    # Tiap jalur dibangun berurutan agar ambang grid benar-benar tersentuh di jalur itu.
    rng = random.Random("q24-multi")
    paths = [_path_di_ambang(rng, ZERO_COMM, 0.02, 12) for _ in range(24)]
    units = [u for path in paths for u in path]
    idx = np.arange(len(units)).reshape(len(paths), 12)
    together = simulate(to_arrays(units), idx, ZERO_COMM, 0.02, "fixed", Stress())["lots"]
    for p, path in enumerate(paths):
        assert [F(x) for x in together[p]] == oracle(path, ZERO_COMM, 0.02, "fixed", Stress(), 100), p


def test_f2_asumsi_exit_biasa_jalur_hidup():
    # Komentar kandidat: jalur hidup hanya punya exit biasa. Stop-out mematikan jalur, jadi
    # tidak ada sizing sesudahnya; trade censored dan exit STOP memakai rumus exit yang sama.
    spec = ZERO_COMM
    gap = opportunity(2, -30, exit_reason="STOP")  # gap jauh melewati stop, tanpa stop-out
    cens = opportunity(2, 5, censored=True)
    nxt = opportunity(1.8, 1)
    for first in (gap, cens):
        units = [first, nxt]
        got = simulate(to_arrays(units), np.array([[0, 1]]), replace(spec, leverage=1000, stop_out_level=0),
                       0.07, "fixed", Stress(), 1000)
        assert [F(x) for x in got["lots"][0]] == oracle(units, replace(spec, stop_out_level=0), 0.07, "fixed",
                                                        Stress(), 1000)


def _jalur_drawdown_tepat(e1, e2, gain, dd):
    """Menang `gain` USD (lot 0,01 = 1 oz), lalu rugi hingga drawdown TEPAT `dd` dari HWM,
    lalu satu peluang uji. Semua harga desimal bersih (str(float) == nilai yang dimaksud)."""
    sp = dict(entry_spread=.2, exit_spread=.2, adverse_spread=.2, favorable_spread=.2)
    e1, e2, gain, dd = F(e1), F(e2), F(gain), F(dd)
    m1 = gain + Fraction(3, 10)            # P&L = gerak - 0,2 spread - 0,1 slip
    hwm = 100 + gain
    m2 = -(hwm * dd - Fraction(3, 10))
    d2 = Fraction(2, 100) * hwm - Fraction(2, 10)   # tepat 10 step -> lot 0,01
    vals = [e1 + m1, e2 - d2, e2 + m2]
    assert all(F(float(v)) == v for v in vals)
    return [
        opportunity(1.8, 1, entry_mid=float(e1), stop=float(e1) - 1.8, exit_mid=float(e1 + m1),
                    adverse_mid=float(e1), favorable_mid=float(e1 + m1), **sp),
        opportunity(1, 1, entry_mid=float(e2), stop=float(e2 - d2), exit_mid=float(e2 + m2),
                    adverse_mid=float(e2 + m2), favorable_mid=float(e2), exit_reason="STOP", **sp),
        opportunity(1.0, 1, **sp),
    ]


def test_q24_f1_kasus_deterministik_oracle_sendiri():
    # Kontrol oracle: drawdown eksak 10% -> multiplier 0,75 -> 0,02 x 95,13 x 0,75 / 120 per lot.
    units = _jalur_drawdown_tepat("4123.45", "4123.45", "5.7", "0.1")
    assert oracle(units, ZERO_COMM, .02, "adaptive", Stress(), 100) == [F(".01"), F(".01"), F(".011")]
    # Kebijakan fixed tidak memakai multiplier, sehingga di sini cocok.
    got = simulate(to_arrays(units), np.array([[0, 1, 2]]), ZERO_COMM, .02, "fixed", Stress())
    assert [F(x) for x in got["lots"][0]] == oracle(units, ZERO_COMM, .02, "fixed", Stress(), 100)


# Q24-F1 diperbaiki di v1.54 (sesi sprint); strict xfail dilepas, badan assertion tidak diubah.
def test_q24_f1_drawdown_tepat_10_persen_deterministik():
    units = _jalur_drawdown_tepat("4123.45", "4123.45", "5.7", "0.1")
    got = simulate(to_arrays(units), np.array([[0, 1, 2]]), ZERO_COMM, .02, "adaptive", Stress())
    assert [F(x) for x in got["lots"][0]] == [F(".01"), F(".01"), F(".011")]  # simulator: 0,015


# Q24-F1 diperbaiki di v1.54 (sesi sprint); strict xfail dilepas, badan assertion tidak diubah.
def test_q24_f1_sapuan_ambang_drawdown_adaptive():
    rng = random.Random("q24-f1")
    prices = ("1999.95", "2000", "2412.37", "3718.1", "1234.56", "2650.83", "1800.01", "4123.45")
    optimistic = conservative = checked = 0
    while checked < 600:
        dd = rng.choice(("0.1", "0.2"))
        gain = Fraction(rng.randint(500, 1500), 100)
        if 10**6 % ((100 + gain) * F(dd)).denominator:
            continue
        try:
            units = _jalur_drawdown_tepat(rng.choice(prices), rng.choice(prices), str(float(gain)), dd)
            for u in units:
                u.validate()
        except (AssertionError, ValueError):
            continue
        checked += 1
        expected = oracle(units, ZERO_COMM, .02, "adaptive", Stress(), 100)
        got = [F(x) for x in simulate(to_arrays(units), np.array([[0, 1, 2]]), ZERO_COMM, .02, "adaptive",
                                      Stress())["lots"][0]]
        optimistic += got[2] > expected[2]
        conservative += got[2] < expected[2]
    assert (optimistic, conservative) == (0, 0)


# --- Tambahan sprint v1.54 (perbaikan Q24-F1): HWM ditentukan mark favorable, bukan exit -------

def _jalur_hwm_favorable(e1, e2, gain, dd, giveback="1"):
    """Trade 1 menyentuh +gain (favorable) lalu exit `giveback` USD lebih rendah; trade 2 rugi hingga
    drawdown TEPAT `dd` dari HWM favorable; lalu satu peluang uji."""
    sp = dict(entry_spread=.2, exit_spread=.2, adverse_spread=.2, favorable_spread=.2)
    e1, e2, gain, dd, back = F(e1), F(e2), F(gain), F(dd), F(giveback)
    m1 = gain + Fraction(3, 10)
    hwm = 100 + gain
    eq1 = hwm - back
    m2 = -(hwm * dd - back - Fraction(3, 10))
    d2 = Fraction(2, 100) * eq1 - Fraction(2, 10)
    vals = [e1 + m1, e1 + m1 - back, e2 - d2, e2 + m2]
    assert all(F(float(v)) == v for v in vals)
    return [
        opportunity(1.8, 1, entry_mid=float(e1), stop=float(e1) - 1.8, exit_mid=float(e1 + m1 - back),
                    adverse_mid=float(e1), favorable_mid=float(e1 + m1), **sp),
        opportunity(1, 1, entry_mid=float(e2), stop=float(e2 - d2), exit_mid=float(e2 + m2),
                    adverse_mid=float(e2 + m2), favorable_mid=float(e2), exit_reason="STOP", **sp),
        opportunity(1.0, 1, **sp),
    ]


def test_q24_f1_hwm_dari_mark_favorable_di_ambang():
    rng = random.Random("q24-f1-favorable")
    prices = ("1999.95", "2000", "2412.37", "3718.1", "1234.56", "2650.83", "1800.01", "4123.45")
    checked = mismatched = 0
    while checked < 600:
        dd = rng.choice(("0.1", "0.2"))
        gain = Fraction(rng.randint(500, 1500), 100)
        try:
            units = _jalur_hwm_favorable(rng.choice(prices), rng.choice(prices), str(float(gain)), dd)
            for u in units:
                u.validate()
        except (AssertionError, ValueError):
            continue
        checked += 1
        expected = oracle(units, ZERO_COMM, .02, "adaptive", Stress(), 100)
        got = [F(x) for x in simulate(to_arrays(units), np.array([[0, 1, 2]]), ZERO_COMM, .02, "adaptive",
                                      Stress())["lots"][0]]
        mismatched += got != expected
    assert mismatched == 0
