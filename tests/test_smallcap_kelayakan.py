"""Kelayakan modal per profil akun (aritmetika spec, bukan backtest)."""

import json
from pathlib import Path

import pytest

from xauusd.smallcap import kelayakan as K

ROOT = Path(__file__).resolve().parents[1]
REPORTED = ROOT / "configs/smallcap_profiles/xm_ultra_low_standard_gold_i.reported.json"
TEMPLATE = ROOT / "configs/smallcap_profiles/xm_micro_goldmicro.template.json"


def _row(p, stop, rate):
    return next(r for r in p["rows"] if r["stop_usd_per_oz"] == stop and r["rate"] == rate)


def test_reported_standard_reproduces_amendment01_table():
    rep = K.report([K.load_profile(REPORTED)], 100, [12, 21], 0.30, 3754.8)
    p = rep["profiles"][0]
    assert p["status"] == "DIHITUNG" and p["qualified"] is False
    # Amandemen 01 tabel bagian 2, kolom standar.
    for stop, rate, need in ((12, 0.01, 1230), (21, 0.01, 2130), (12, 0.07, 175.714), (21, 0.005, 4260)):
        r = _row(p, stop, rate)
        assert r["required_equity_usd"] == pytest.approx(need, abs=1e-3)
        assert r["min_lot_fits"] is False and r["skip"] == "MIN_LOT"
    assert _row(p, 12, 0.01)["smallest_ladder_rung"] == 2000
    assert _row(p, 21, 0.01)["smallest_ladder_rung"] is None   # > 2000


def test_lot_step_and_margin_at_larger_capital():
    # USD 2000, 1%, SL 12, biaya 0,30: anggaran 20 / (12,30 x 100 x 0,001) = 16,26 -> 16 step = 0,016 lot.
    rep = K.report([K.load_profile(REPORTED)], 2000, [12], 0.30, 3754.8)
    r = _row(rep["profiles"][0], 12, 0.01)
    assert r["lots"] == pytest.approx(0.016) and r["min_lot_fits"]
    assert r["planned_risk_pct"] == pytest.approx(0.016 * 1230 / 2000 * 100)   # 0,984% <= 1%
    assert r["margin"]["usd"] == pytest.approx(0.016 * 100 * 3754.8 / 1000)   # 6,0077
    assert r["margin"]["fits_equity"]


def test_template_with_nulls_is_not_computed_and_never_guessed():
    p = K.report([K.load_profile(TEMPLATE)], 100, [12], 0.30)["profiles"][0]
    assert p["status"] == "TIDAK DAPAT DIHITUNG" and "contract_size" in p["reason"]
    assert "rows" not in p


def test_margin_without_price_or_leverage_is_marked_unchecked(tmp_path):
    raw = json.loads(REPORTED.read_text())
    raw["leverage"] = None
    f = tmp_path / "p.json"
    f.write_text(json.dumps(raw))
    p = K.report([K.load_profile(f)], 2000, [12], 0.30, 3754.8)["profiles"][0]
    assert _row(p, 12, 0.01)["margin"].startswith("TIDAK DAPAT DIHITUNG")
    p = K.report([K.load_profile(REPORTED)], 2000, [12], 0.30)["profiles"][0]
    assert "--price" in _row(p, 12, 0.01)["margin"]


def test_hypothetical_micro_contract_and_usc_warning(tmp_path):
    raw = dict(json.loads(REPORTED.read_text()), contract_size=1, lot_step=0.01, _account_currency="USC")
    f = tmp_path / "m.json"
    f.write_text(json.dumps(raw))
    p = K.report([K.load_profile(f)], 100, [12], 0.30, 3754.8)["profiles"][0]
    assert "USC" in p["warning"]
    r = _row(p, 12, 0.01)   # 1,00 / (12,30 x 1 x 0,01) = 8,13 -> 0,08 lot (min 0,01 muat)
    assert r["lots"] == pytest.approx(0.08) and r["required_equity_usd"] == pytest.approx(12.30)


def test_commission_enters_risk_per_lot(tmp_path):
    raw = dict(json.loads(REPORTED.read_text()), commission_per_lot_side=5.0)
    f = tmp_path / "c.json"
    f.write_text(json.dumps(raw))
    r = _row(K.report([K.load_profile(f)], 2000, [12], 0.30)["profiles"][0], 12, 0.01)
    # per lot = 12,30 x 100 + 10 = 1240 -> 20 / 1,24 = 16,1 -> 0,016; modal minimum memakai biaya 0,30 + 0,10.
    assert r["lots"] == pytest.approx(0.016)
    assert r["required_equity_usd"] == pytest.approx((12 + 0.40) * 0.01 * 100 / 0.01)


def test_cli_rejects_nonfinite_inputs_and_writes_json(tmp_path, capsys):
    with pytest.raises(SystemExit):
        K.main(["--profile", str(REPORTED), "--equity", "nan"])
    with pytest.raises(SystemExit):
        K.main(["--profile", str(REPORTED), "--stop", "-1"])
    out = tmp_path / "k.json"
    K.main(["--profile", str(REPORTED), "--profile", str(TEMPLATE), "--json", str(out)])
    rep = json.loads(out.read_text())
    assert rep["label"].startswith("ARITMETIKA SPEC")
    assert [p["status"] for p in rep["profiles"]] == ["DIHITUNG", "TIDAK DAPAT DIHITUNG"]


def test_profiles_are_never_qualified_in_repo():
    for f in (ROOT / "configs/smallcap_profiles").glob("*.json"):
        assert json.loads(f.read_text())["qualified"] is False, f.name
