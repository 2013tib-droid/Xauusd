"""Finalisasi D: regresi engine, risiko, dan audit jurnal forward.

Semua input sintetis dan dihitung tangan. Tidak ada data pasar, backtest historis,
holdout, atau koneksi broker.

Temuan yang dikunci:
- D-F1 (Q3-F4 pada engine): `size_position` memakai floor(x + 1e-9) sehingga rate yang
  satu ULP di bawah batas tetap mendapat lot yang melampaui anggaran.
- D-F2: derisk drawdown §3.4 di engine dan audit jurnal kembali ke risiko penuh begitu
  equity naik di atas −10%, padahal rulebook menahannya sampai puncak lama tercapai.
- D-F3 (overnight): engine tidak membebankan swap sama sekali walau posisi bisa
  menginap; allowance swap tidak masuk anggaran risiko.
- D-F4 (under-reporting jurnal): trade dengan SL di sisi salah dihitung 0R, sehingga
  kerugiannya lolos batas −2R/−4R dan loss beruntun; swap/komisi realisasi di atas
  rencana tidak ditandai.
"""

from __future__ import annotations

import csv
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from xauusd import forward
from xauusd.engine import Backtest, Config, rollover_nights, size_position
from xauusd.strategies.base import Strategy


# ------------------------------------------------------------------ helpers
def _frame(stamps, prices):
    idx = pd.DatetimeIndex(pd.to_datetime(stamps, utc=True))
    arr = np.array(prices, dtype=float)
    return pd.DataFrame({"open": arr[:, 0], "high": arr[:, 1], "low": arr[:, 2], "close": arr[:, 3],
                         "volume": 1}, index=idx)


class Signals(Strategy):
    name = "fixed"

    def __init__(self, signals):
        self.signals = signals

    def generate(self, df):
        sig = self.empty_signals(df)
        for at, side, sl, tp in self.signals:
            sig.iloc[at] = [side, sl, tp, np.nan]
        return sig


CFG = dict(spread=0.0, commission_per_lot=0.0, partial_at_r=None, breakeven_at_r=None,
           trail_at_r=None, time_stop_bars=None, daily_loss_limit_r=None, weekly_loss_limit_r=None)


def _ms(stamp):
    return pd.Timestamp(stamp, tz="UTC").value // 1_000_000


# ------------------------------------------------------------ D-F1 sizing
@pytest.mark.parametrize("equity", [100.0, 110.0, 250.0, 333.33, 1000.0])
@pytest.mark.parametrize("rate", [0.25, 0.5, 1.0, 2.0])
def test_size_position_never_exceeds_decimal_budget(equity, rate):
    """Lot × kerugian per lot tidak pernah melampaui anggaran, termasuk rate 1 ULP di bawah batas."""
    for r in (rate, float(np.nextafter(rate, 0))):
        for dist in np.arange(0.5, 30.0, 0.07):
            dist = float(dist)
            lot, _ = size_position(equity, dist, r, cost_per_lot=7.0)
            if lot:
                loss = Fraction(repr(lot)) * (Fraction(repr(dist)) * 100 + 7)
                assert loss <= Fraction(repr(equity)) * Fraction(repr(r)) / 100, (equity, dist, r, lot)


def test_size_position_one_ulp_below_minimum_is_skipped_exact_budget_is_kept():
    # Reproduksi Q3-F4: USD 100, stop USD 2, rate satu langkah representabel di bawah 2%.
    below = float(np.nextafter(2.0, 0))
    assert size_position(100.0, 2.0, below) == (0.0, 0.0)
    # Anggaran tepat sama dengan biaya lot minimum tetap dieksekusi (tidak terlalu ketat).
    assert size_position(100.0, 2.0, 2.0) == (0.01, 2.0)
    assert size_position(1000.0, 5.0, 1.0) == (0.02, 10.0)
    assert size_position(1000.0, 10.0, 1.0) == (0.01, 10.0)


def test_size_position_rejects_non_finite_equity_and_keeps_min_policy_explicit():
    assert size_position(float("nan"), 2.0, 1.0) == (0.0, 0.0)
    assert size_position(float("inf"), 2.0, 1.0) == (0.0, 0.0)
    # Kebijakan "min" tetap opt-in eksplisit dan risikonya dilaporkan apa adanya (§3.2).
    lot, risk = size_position(1000.0, 15.0, 1.0, undersized_policy="min")
    assert (lot, risk) == (0.01, 15.0)


def test_size_position_respects_max_lot_and_step_grid():
    lot, _ = size_position(1e9, 1.0, 1.0, max_lot=0.05)
    assert lot == 0.05
    lot, _ = size_position(1000.0, 3.0, 1.0, lot_step=0.001, min_lot=0.001)
    assert lot == 0.033  # 10 / 300 = 0.0333.. dibulatkan turun


# ---------------------------------------------- D-F2 drawdown hysteresis
def test_engine_keeps_derisk_until_old_peak_is_regained():
    stamps = pd.date_range("2026-03-02 07:00", periods=7, freq="15min", tz="UTC")
    flat = (100, 100.5, 99.5, 100)
    prices = [flat, (100, 100.5, 97, 98), flat, (100, 103.5, 99.5, 103), flat, flat, flat]
    sig = [(0, 1, 98.0, 103.0), (2, 1, 98.0, 103.0), (4, 1, 98.0, 103.0)]
    cfg = Config(initial_equity=1000.0, risk_pct=10.0, **CFG)
    trades = Backtest(_frame(stamps, prices), Signals(sig), cfg).run().trades
    assert [t.lot for t in trades] == [0.5, 0.22, 0.24]
    # Trade 1: −100 (tepat −10%) → derisk. Trade 2 menang 66 → equity 966, masih di
    # bawah puncak 1000, jadi trade 3 tetap memakai setengah equity: 48,3 / 200 → 0,24.
    assert trades[0].pnl == pytest.approx(-100.0)
    assert trades[1].pnl == pytest.approx(66.0)


# ------------------------------------------------------ D-F3 overnight cost
def test_rollover_nights_weekday_triple_and_inclusive_boundary():
    mon = _ms("2026-03-02 15:45")
    assert rollover_nights(mon, _ms("2026-03-02 20:59"), 21, 2) == 0
    assert rollover_nights(mon, _ms("2026-03-02 21:00"), 21, 2) == 1
    assert rollover_nights(_ms("2026-03-04 15:45"), _ms("2026-03-04 21:00"), 21, 2) == 3  # Rabu
    # Jumat 21:00 dihitung, Sabtu/Minggu tidak ada rollover.
    assert rollover_nights(_ms("2026-03-06 15:00"), _ms("2026-03-09 20:00"), 21, 2) == 1
    # Mulai tepat di rollover tidak menghitung rollover itu.
    assert rollover_nights(_ms("2026-03-02 21:00"), _ms("2026-03-03 20:00"), 21, 2) == 0


def _carry_case(day, time_stop):
    stamps = [f"{day} 15:30", f"{day} 15:45", f"{day} 21:00"]
    prices = [(100, 100, 100, 100), (100, 100.5, 99.5, 100), (100, 100.5, 99.5, 100)]
    cfg = Config(initial_equity=10_000.0, risk_pct=1.0, financing_per_lot_night=10.0,
                 **{**CFG, "time_stop_bars": time_stop})
    return Backtest(_frame(stamps, prices), Signals([(0, 1, 98.0, 104.0)]), cfg).run().trades


def test_engine_budgets_swap_allowance_and_debits_it():
    (t,) = _carry_case("2026-03-04", time_stop=24)  # Rabu: jendela 6 jam mencakup rollover 3×
    # Per lot: 2 × 100 + 3 malam × 10 = 230 → 100 / 230 → 0,43 lot.
    assert t.lot == 0.43
    assert t.risk_usd == pytest.approx(0.43 * 230)
    assert t.financing == pytest.approx(3 * 10 * 0.43)
    assert t.pnl == pytest.approx(-12.9)
    assert t.carry_overrun is False
    assert sum(f["financing"] for f in t.fills) == pytest.approx(t.financing)


def test_engine_flags_carry_beyond_allowance_from_data_gap():
    (t,) = _carry_case("2026-03-02", time_stop=4)  # jendela 1 jam: allowance 0 malam
    assert t.lot == 0.5 and t.risk_usd == pytest.approx(100.0)
    assert t.financing == pytest.approx(5.0)
    assert t.carry_overrun is True


def test_engine_zero_financing_is_unchanged_and_unbounded_carry_is_refused():
    stamps = ["2026-03-02 15:30", "2026-03-02 15:45", "2026-03-02 21:00"]
    prices = [(100, 100, 100, 100), (100, 100.5, 99.5, 100), (100, 100.5, 99.5, 100)]
    cfg = Config(initial_equity=10_000.0, risk_pct=1.0, **CFG)
    (t,) = Backtest(_frame(stamps, prices), Signals([(0, 1, 98.0, 104.0)]), cfg).run().trades
    assert t.financing == 0.0 and t.carry_overrun is False and t.pnl == 0.0
    with pytest.raises(ValueError, match="time_stop_bars"):
        Config(financing_per_lot_night=1.0, time_stop_bars=None).validate()
    for bad in (dict(financing_per_lot_night=-1.0), dict(financing_per_lot_night=float("nan")),
                dict(rollover_hour_utc=24), dict(triple_weekday=7), dict(rollover_hour_utc=True)):
        with pytest.raises(ValueError):
            Config(**bad).validate()


# ------------------------------------------- D-F4 journal under-reporting
FILL_ROW = dict(sesi="london", strategi="trend", arah="buy", bias_h4="bullish", bias_h1="bullish",
                checklist_lolos="y", alasan_exit="sl", screenshot="", catatan_emosi="")


def _journal(tmp_path, rows):
    path = tmp_path / "jurnal.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=forward.COLUMNS + forward.FILL_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({**FILL_ROW, "commission_usd": 0, "financing_usd": 0,
                        "planned_execution_cost_usd": 0, "planned_financing_usd": 0, **r})
    return forward.baca_jurnal(path)


def _row(tid, d, jam, exit_t, sl, fill, hasil, risk=9, tp=2030, lot=0.01, **kw):
    return dict(trade_id=tid, tanggal=d, waktu_wib=jam, exit_time_wib=exit_t, entry=2000, sl=sl, tp=tp,
                exit_fill=fill, hasil_r=hasil, risiko_usd=risk, lot=lot, **kw)


def test_wrong_side_stop_loss_is_not_counted_as_zero_r(tmp_path):
    # Tiga kerugian USD 30 dengan SL di atas entry buy, risiko dilaporkan USD 9.
    rows = [_row(t, "2026-01-06", f"{h}:00", f"2026-01-06T{h}:30", 2005, 1970, -3.33)
            for t, h in (("A", 15), ("B", 16), ("C", 17))]
    trades = forward.audit(_journal(tmp_path, rows), tahap="demo", equity_awal=1000.0)
    r = [float(forward._reconcile(t)[2]) for t in trades]
    assert r == pytest.approx([-30 / 9] * 3)
    for t in trades:
        assert any(v.startswith("§3 risiko tidak terbatas") for v in t.pelanggaran)
    assert "§3.4 entry sesudah −2R hari itu" in trades[1].pelanggaran
    assert "§3.4 entry < 1 jam sesudah loss beruntun kedua" in trades[2].pelanggaran
    assert forward.metrik(trades)["total_r"] == pytest.approx(-10.0)


def test_unplanned_financing_and_commission_are_violations(tmp_path):
    rows = [_row("D", "2026-01-07", "15:00", "2026-01-09T15:30", 1991, 1991, -9.28,
                 commission_usd=0.5, financing_usd=74.0)]
    (t,) = forward.audit(_journal(tmp_path, rows), tahap="demo", equity_awal=1000.0)
    assert any(v.startswith("§3 financing realisasi 74.00") for v in t.pelanggaran)
    assert any(v.startswith("§3 komisi realisasi 0.50") for v in t.pelanggaran)


def test_planned_costs_inside_allowance_are_not_flagged(tmp_path):
    rows = [_row("E", "2026-01-07", "15:00", "2026-01-08T15:30", 1991, 1991, -1.0, risk=10.5,
                 commission_usd=0.5, financing_usd=1.0, planned_execution_cost_usd=0.5,
                 planned_financing_usd=1.0)]
    (t,) = forward.audit(_journal(tmp_path, rows), tahap="demo", equity_awal=1100.0)
    assert t.pelanggaran == []
    # Kredit swap (negatif) tidak pernah melampaui allowance.
    rows[0].update(trade_id="F", financing_usd=-2.0, hasil_r=-0.71)
    (t,) = forward.audit(_journal(tmp_path, rows), tahap="demo", equity_awal=1100.0)
    assert not any("financing" in v for v in t.pelanggaran)


def test_journal_audit_keeps_half_percent_until_old_peak(tmp_path):
    rows = [
        # −100 tepat −10% dari 1000.
        _row("A", "2026-01-06", "15:00", "2026-01-06T15:30", 1990, 1990, -1.0, risk=100, lot=0.1),
        # +50 → 950: di atas −10%, tapi belum kembali ke puncak 1000.
        _row("B", "2026-01-07", "15:00", "2026-01-07T15:30", 1990, 2010, 1.0, risk=50, lot=0.05,
             tp=2015),
        # Risiko 8 USD = 0,84% dari 950: melampaui batas 0,5% (4,75) yang masih berlaku.
        _row("C", "2026-01-08", "15:00", "2026-01-08T15:30", 1992, 2012, 1.5, risk=8, lot=0.01, tp=2012),
    ]
    trades = forward.audit(_journal(tmp_path, rows), tahap="demo", equity_awal=1000.0)
    assert not any("hasil_r" in v for t in trades for v in t.pelanggaran)
    assert trades[2].pelanggaran == ["§3 risiko 8.00 USD > 0.5% equity (4.75)"]


def test_journal_audit_returns_to_full_risk_after_new_peak(tmp_path):
    rows = [
        _row("A", "2026-01-06", "15:00", "2026-01-06T15:30", 1990, 1990, -1.0, risk=100, lot=0.1),
        _row("B", "2026-01-07", "15:00", "2026-01-07T15:30", 1990, 2011, 1.1, risk=100, lot=0.1, tp=2015),
        _row("C", "2026-01-08", "15:00", "2026-01-08T15:30", 1992, 2012, 1.5, risk=8, lot=0.01, tp=2012),
    ]
    trades = forward.audit(_journal(tmp_path, rows), tahap="demo", equity_awal=1000.0)
    assert trades[2].pelanggaran == []
