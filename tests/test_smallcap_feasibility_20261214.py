"""PAKET-4-20261214: matriks kelayakan modal kecil harus reproducible dan fail-closed."""

import csv
import importlib.util
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "reports", "small_capital_feasibility_20261214")
SCRIPT = os.path.join(ROOT, "scripts", "smallcap_feasibility", "feasibility_20261214.py")


def _mod():
    spec = importlib.util.spec_from_file_location("feas20261214", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _rows():
    with open(os.path.join(DIR, "feasibility_matrix.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_committed_outputs_are_reproducible_and_crosschecked():
    # --check menjalankan cek silang (evaluate_profile, engine.size_position, komisi turunan) dan
    # membandingkan setiap keluaran byte-per-byte dengan berkas ter-commit.
    assert _mod().main(["--check"]) == 0


def test_evidence_nulls_are_never_presented_as_verified():
    ev = json.load(open(os.path.join(DIR, "broker_evidence.json"), encoding="utf-8"))
    allowed = set(ev["_status_codes"])
    for p in ev["products"]:
        for k, v in p.items():
            if isinstance(v, list) and len(v) == 3 and isinstance(v[1], str) and v[1].isupper():
                assert v[1] in allowed, (p["id"], k)
                if v[0] is None:
                    assert v[1] in ("NOT_VERIFIED", "SEARCH_LEAD"), (p["id"], k)
                else:
                    assert v[1] != "NOT_VERIFIED", (p["id"], k)


def test_unknown_costs_never_yield_layak():
    # Tidak ada produk dengan bukti komisi DAN slippage lengkap: tidak boleh ada LAYAK_ARITMETIKA.
    rows = _rows()
    assert rows
    assert not any(r["verdict"].endswith("LAYAK_ARITMETIKA") for r in rows)
    assert all(r["cost_basis"] == "BATAS_BAWAH" for r in rows)


def test_hypotheses_are_labelled():
    for r in _rows():
        if r["mode"] == "HYPOTHESIS" and r["verdict"] != "TOLAK_MIN_LOT":
            assert r["verdict"].startswith("HIPOTESIS_")
        if r["mode"] == "EVIDENCE":
            assert not r["verdict"].startswith("HIPOTESIS_")


def test_xm_standard_usd100_reasonable_stop_is_rejected_by_min_lot():
    # Fakta §3.2 / amandemen 01: di XM Standard, USD 100 tidak memuat SL >= 10 pada rate apa pun.
    sel = [r for r in _rows() if r["product"] == "XM_STD_GOLD_MT5" and float(r["capital_usd"]) == 100
           and float(r["stop_usd_per_oz"]) >= 10]
    assert sel and all(r["verdict"] == "TOLAK_MIN_LOT" for r in sel)
    k1 = {(float(r["stop_usd_per_oz"]), float(r["rate_pct"])): float(r["required_capital_usd"])
          for r in _rows() if r["product"] == "XM_STD_GOLD_MT5" and r["cost_scenario"] == "K1_PREREG"
          and float(r["capital_usd"]) == 100}
    assert abs(k1[(12, 1.0)] - 1230) < 1e-6 and abs(k1[(21, 1.0)] - 2130) < 1e-6  # tabel amandemen 01


def test_min_lot_skip_never_upsizes_risk():
    for r in _rows():
        if r["verdict"] != "TOLAK_MIN_LOT":
            lots, per_lot = float(r["exec_lots"]), float(r["risk_per_lot_usd"])
            assert lots * per_lot <= float(r["budget_usd"]) + 1e-9
        else:
            assert float(r["exec_lots"]) == 0.0
