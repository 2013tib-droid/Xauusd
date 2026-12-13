"""Q22-F1 dan penolakan posisi yang tidak layak secara matematis (v1.54, sprint 13 Des).

Aritmetika spec saja: tidak ada data pasar, backtest, order, atau holdout.
Oracle memakai Fraction/Decimal yang ditulis ulang di sini, bukan memanggil kode yang diuji.
"""

from decimal import Decimal
from fractions import Fraction
import json
from pathlib import Path

import pytest

from xauusd.smallcap import BASE_RATES
from xauusd.smallcap import kelayakan as K

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "configs/smallcap_profiles/xm_standard_gold.export_20261211.json"
EXPORT = ROOT / "reports/owner_evidence_20261211/mt5/mt5_symbol_spec.json"
OWNER_TABLE = ROOT / "reports/owner_evidence_20261211/mt5/kelayakan_usd100.txt"


def _row(p, stop, rate):
    return next(r for r in p["rows"] if r["stop_usd_per_oz"] == stop and r["rate"] == rate)


def _profile(tmp_path, **changes):
    raw = dict(json.loads(GOLD.read_text()), **changes)
    f = tmp_path / "p.json"
    f.write_text(json.dumps(raw))
    return K.load_profile(f)


# --- C3: profil Standard GOLD direkonsiliasi dengan ekspor owner -------------------------------

def test_gold_profile_matches_owner_export_field_by_field():
    prof = json.loads(GOLD.read_text())
    ex = json.loads(EXPORT.read_text())
    sym, acc = ex["symbol"], ex["account_rules"]
    assert prof["_symbol"] == sym["name"] == "GOLD"
    assert prof["_account_currency"] == acc["currency"] == "USD"
    assert prof["contract_size"] == sym["trade_contract_size"]
    assert prof["min_lot"] == sym["volume_min"]
    assert prof["lot_step"] == sym["volume_step"]
    assert prof["max_lot"] == sym["volume_max"]
    assert prof["leverage"] == acc["leverage"]
    assert prof["stop_out_level"] == acc["margin_so_so"]
    # swap_mode 1 = poin: 74,75 poin x point 0,01 x kontrak 100 = 74,75 USD/lot/malam (long, debit).
    assert sym["swap_mode"] == 1
    assert Decimal(str(-sym["swap_long"])) * Decimal(str(sym["point"])) * Decimal(str(sym["trade_contract_size"])) \
        == Decimal(str(prof["financing_per_lot_night"]))
    # Komisi dan slippage tidak ada di ekspor: wajib tetap null, tidak boleh ditebak.
    assert prof["commission_per_lot_side"] is None and prof["slippage"] is None
    assert prof["qualified"] is False
    # Margin bukti owner untuk lot minimum cocok dengan rumus kontrak x lot x harga / leverage.
    mid = (ex["quote_at_export"]["bid"] + ex["quote_at_export"]["ask"]) / 2
    assert 0.01 * 100 * mid / 1000 == pytest.approx(ex["margin_for_min_lot"]["buy"], abs=0.01)


def test_owner_usd100_table_reproduced_exactly():
    """Tabel kelayakan_usd100.txt milik owner (11 Des) harus tereproduksi angka per angka."""
    rep = K.report([K.load_profile(GOLD)], 100, [12, 21], 0.55, 3718.0)
    p = rep["profiles"][0]
    table = {}
    for line in OWNER_TABLE.read_text(encoding="utf-8-sig").splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0] in ("12", "21") and parts[1].endswith("%"):
            table[(int(parts[0]), float(parts[1][:-1]) / 100)] = float(parts[4])
    assert len(table) == 12
    for (stop, rate), need in table.items():
        r = _row(p, stop, rate)
        assert round(r["required_equity_usd"], 2) == need
        assert r["verdict"] == "TOLAK_MIN_LOT" and r["lots"] == 0.0
    assert p["verdict_counts"]["TOLAK_MIN_LOT"] == 12


# --- Q22-F1: biaya yang belum diketahui tidak boleh membuat baris terlihat layak -----------------

def test_unknown_commission_makes_every_passing_row_conditional_never_feasible():
    rep = K.report([K.load_profile(GOLD)], 2000, [12, 21], 0.55, 3718.0)
    p = rep["profiles"][0]
    assert p["status"] == "DIHITUNG" and p["cost_basis"] == "BATAS_BAWAH"
    assert "commission_per_lot_side" in p["cost_basis_note"]
    assert p["verdict_counts"]["LAYAK_ARITMETIKA"] == 0
    passing = [r for r in p["rows"] if r["min_lot_fits"]]
    assert passing, "USD 2000 harus punya baris yang muat agar tes ini bermakna"
    for r in passing:
        assert r["verdict"] == "BERSYARAT"
        assert "commission_per_lot_side" in r["pending"] and "slippage" in r["pending"]
        assert r["cost_basis"] == "BATAS_BAWAH"


def test_skip_under_lower_bound_cost_is_definitive_because_costs_are_nonnegative(tmp_path):
    # Kalau lot minimum tidak muat pada biaya batas bawah, komisi berapa pun (>= 0) tidak menyelamatkan.
    base = K.report([K.load_profile(GOLD)], 100, [12], 0.55)["profiles"][0]
    for comm in (0, 0.5, 3.5, 10):
        p = K.report([_profile(tmp_path, commission_per_lot_side=comm, slippage=0.0)], 100, [12], 0.55)
        p = p["profiles"][0]
        for rate in BASE_RATES:
            assert _row(base, 12, rate)["verdict"] == "TOLAK_MIN_LOT"
            assert _row(p, 12, rate)["verdict"] == "TOLAK_MIN_LOT"


@pytest.mark.parametrize("equity", [250, 500, 1000, 2000])
def test_commission_headroom_is_exact_boundary(tmp_path, equity):
    """max_commission_per_side_for_min_lot: tepat di batas masih muat, satu sen di atasnya tidak."""
    p = K.report([K.load_profile(GOLD)], equity, [12], 0.55)["profiles"][0]
    for rate in BASE_RATES:
        r = _row(p, 12, rate)
        if not r["min_lot_fits"]:
            continue
        oracle = (Fraction(equity) * Fraction(str(rate)) / Fraction("0.01") - Fraction("12.55") * 100) / 2
        assert r["max_commission_per_side_for_min_lot"] == pytest.approx(float(oracle), abs=1e-9)
        head = Fraction(r["max_commission_per_side_for_min_lot"]).limit_denominator(10**6)
        at = _profile(tmp_path, commission_per_lot_side=float(head), slippage=0.0)
        assert _row(K.report([at], equity, [12], 0.55)["profiles"][0], 12, rate)["min_lot_fits"]
        above = _profile(tmp_path, commission_per_lot_side=float(head) + 0.01, slippage=0.0)
        assert not _row(K.report([above], equity, [12], 0.55)["profiles"][0], 12, rate)["min_lot_fits"]


def test_all_known_and_checks_pass_is_only_arithmetic_feasible(tmp_path):
    prof = _profile(tmp_path, commission_per_lot_side=3.5, slippage=0.05)
    p = K.report([prof], 2000, [12], 0.55, 3718.0)["profiles"][0]
    assert p["cost_basis"] == "LENGKAP" and p["qualified"] is False
    r = _row(p, 12, 0.01)
    assert r["verdict"] == "LAYAK_ARITMETIKA" and "pending" not in r
    # Tanpa harga, margin tidak bisa dicek: kembali BERSYARAT, bukan layak.
    r = _row(K.report([prof], 2000, [12], 0.55)["profiles"][0], 12, 0.01)
    assert r["verdict"] == "BERSYARAT" and r["pending"] == ["margin"]


# --- Penolakan margin dan stop-out -------------------------------------------------------------

def test_stop_out_before_sl_is_rejected(tmp_path):
    """Leverage rendah: setelah rugi sebesar SL, margin level <= stop-out -> posisi ditolak."""
    # Modal 250, 7%, SL 12, biaya 0,55: lot 0,013 (17,5 / 12,55 / 0,1 = 13,9 -> 13 step).
    # Leverage 6: margin = 0,013 x 100 x 3718 / 6 = 805,6 > modal -> TOLAK_MARGIN.
    p = K.report([_profile(tmp_path, leverage=6, commission_per_lot_side=0, slippage=0)],
                 250, [12], 0.55, 3718.0)["profiles"][0]
    assert _row(p, 12, 0.07)["verdict"] == "TOLAK_MARGIN"
    # Leverage 20: margin 241,67 <= 250, tetapi sesudah rugi 16,3 margin level = 233,7/241,67 = 96,7%.
    # Stop-out 97% -> broker menutup posisi sebelum SL.
    p = K.report([_profile(tmp_path, leverage=20, stop_out_level=97, commission_per_lot_side=0, slippage=0)],
                 250, [12], 0.55, 3718.0)["profiles"][0]
    r = _row(p, 12, 0.07)
    lot = Fraction(r["lots"]).limit_denominator(1000)
    assert lot == Fraction(13, 1000)
    margin = lot * 100 * Fraction("3718") / 20
    after = 250 - lot * Fraction("12.55") * 100
    assert r["margin"]["margin_level_pct_at_sl"] == pytest.approx(float(after / margin * 100))
    assert r["margin"]["stop_out_before_sl"] is True and r["verdict"] == "TOLAK_STOP_OUT"
    # Batas eksak: margin level di SL tepat = stop-out juga ditolak (<=), sedikit di bawahnya tidak.
    exact = r["margin"]["margin_level_pct_at_sl"]
    for so, verdict in ((exact, "TOLAK_STOP_OUT"), (exact - 1e-6, "LAYAK_ARITMETIKA")):
        q = K.report([_profile(tmp_path, leverage=20, stop_out_level=so, commission_per_lot_side=0, slippage=0)],
                     250, [12], 0.55, 3718.0)["profiles"][0]
        assert _row(q, 12, 0.07)["verdict"] == verdict


def test_leverage_stress_flag_reports_stop_out_at_half_leverage(tmp_path):
    # Leverage 40, stop-out 97%: margin 120,8 -> level sesudah SL 193% (aman). Pada leverage
    # stress x0,5 (20) margin 241,67 -> 96,7% <= 97% -> flag stress True, verdict dasar tetap lolos.
    p = K.report([_profile(tmp_path, leverage=40, stop_out_level=97, commission_per_lot_side=0, slippage=0)],
                 250, [12], 0.55, 3718.0)["profiles"][0]
    r = _row(p, 12, 0.07)
    assert r["margin"]["stop_out_before_sl"] is False
    assert r["margin"]["stop_out_before_sl_leverage_x0.5"] is True
    assert r["verdict"] == "LAYAK_ARITMETIKA"


def test_unknown_stop_out_level_is_pending_not_feasible(tmp_path):
    p = K.report([_profile(tmp_path, stop_out_level=None, commission_per_lot_side=0, slippage=0)],
                 2000, [12], 0.55, 3718.0)["profiles"][0]
    r = _row(p, 12, 0.01)
    assert r["margin"]["stop_out_before_sl"] is None
    assert r["verdict"] == "BERSYARAT" and r["pending"] == ["stop_out_level"]


def test_real_gold_spec_stop_out_not_binding_at_min_lot():
    """Fakta untuk owner: di GOLD 1:1000, stop-out bukan pembatas; lot minimum yang membatasi."""
    p = K.report([K.load_profile(GOLD)], 250, [12], 0.55, 3718.0)["profiles"][0]
    r = _row(p, 12, 0.07)
    assert r["lots"] == pytest.approx(0.013)
    assert r["margin"]["stop_out_before_sl"] is False
    assert r["margin"]["stop_out_before_sl_leverage_x0.5"] is False
    assert r["verdict"] == "BERSYARAT"


# --- Win rate impas (Q23-F1, aritmetika) -------------------------------------------------------

@pytest.mark.parametrize("rr", [1.0, 1.5, 2.0, 3.0])
def test_breakeven_win_rate_oracle(tmp_path, rr):
    prof = _profile(tmp_path, commission_per_lot_side=3.5, slippage=0.05)
    p = K.report([prof], 2000, [12], 0.55, rr=rr)["profiles"][0]
    r = _row(p, 12, 0.01)
    win = Fraction(str(rr)) * 12 * 100 - Fraction("0.55") * 100 - 7
    loss = Fraction("12.55") * 100 + 7
    assert r["breakeven_win_rate"] == pytest.approx(float(loss / (win + loss)))
    # Tanpa biaya, p* = 1/(1+rr); biaya selalu menaikkan p*.
    assert r["breakeven_win_rate"] > 1 / (1 + rr)


def test_q23_example_high_win_rate_without_edge():
    """60% menang +0,5R dan 40% kalah -1R = -0,1R: win rate di atas 60% tidak sama dengan edge."""
    assert K.breakeven_win_rate(12, 0.5, 1200, 100, 0, None) == pytest.approx(2 / 3)
    assert 0.6 * 0.5 - 0.4 * 1 == pytest.approx(-0.1)


def test_breakeven_none_when_win_cannot_cover_costs():
    assert K.breakeven_win_rate(0.5, 1.0, 105, 100, 0.55, None) is None


def test_max_stop_at_min_lot_matches_spec_helper():
    from types import SimpleNamespace
    from xauusd.smallcap.spec import max_stop_at_min_lot
    p = K.report([K.load_profile(GOLD)], 100, [12], 0.55)["profiles"][0]
    spec = SimpleNamespace(min_lot=0.01, contract_size=100.0)
    for rate in BASE_RATES:
        assert p["max_stop_usd_per_oz_at_min_lot"][str(rate)] == pytest.approx(
            max_stop_at_min_lot(spec, 100, rate, 0.55))
    # USD 100 di 7%: SL terjauh 6,45 USD/oz (sebelum komisi). SL §3.2 (12/21) tidak muat.
    assert p["max_stop_usd_per_oz_at_min_lot"]["0.07"] == pytest.approx(6.45)


def test_cli_rr_and_text_flags_lower_bound(capsys, tmp_path):
    with pytest.raises(SystemExit):
        K.main(["--profile", str(GOLD), "--rr", "0"])
    out = tmp_path / "k.json"
    K.main(["--profile", str(GOLD), "--equity", "100", "--price", "3718", "--rr", "2", "--json", str(out)])
    text = capsys.readouterr().out
    assert "BATAS BAWAH" in text and "TOLAK_MIN_LOT" in text and "BUKAN anjuran" in text
    rep = json.loads(out.read_text())
    assert rep["rr"] == 2 and rep["profiles"][0]["verdict_counts"]["TOLAK_MIN_LOT"] == 12
