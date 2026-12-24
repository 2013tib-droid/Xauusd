"""Batas gap entry (keputusan owner 24 Des 2026, syarat 2 IQA #209).

Setup breakout dan trend dilewati bila |open bar entry - close bar sinyal| > 0,3 x ATR(14)
bar sinyal, dua arah. smc tidak dikenai. Padanan JS: `web/tests/engine_regression.mjs` untuk
batasnya, dan kasus `gap_*` di `web/tests/parity.mjs` untuk data penuh.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from test_engine import BASE_CFG, FixedSignal, bars
from xauusd.data import synthetic
from xauusd.diagnostik import COST_SCENARIOS, scenario_config
from xauusd.engine import Backtest, Config
from xauusd.strategies import REGISTRY
from xauusd.strategies.base import Strategy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web" / "tests"))
from make_fixture import apply_gaps, gap_steps  # noqa: E402

LIMITED = ("breakout", "trend")
SIDES = {1: "buy", -1: "sell"}
# Equity besar dan tanpa rem harian/mingguan, supaya yang diuji hanya keputusan gap.
FREE = dict(initial_equity=1_000_000.0, daily_loss_limit_r=None, weekly_loss_limit_r=None)
TRADE_COLS = ["entry_time", "exit_time", "side", "entry", "exit", "sl", "tp", "lot", "pnl", "exit_reason"]


class LimitedSignal(FixedSignal):
    entry_gap_limited = True


@pytest.fixture(scope="module")
def flat() -> pd.DataFrame:
    return synthetic(bars=30000, seed=7).round(2)


@pytest.fixture(scope="module")
def gapped(flat) -> pd.DataFrame:
    return apply_gaps(flat, gap_steps(flat))


# ------------------------------------------------------------------ batas, dihitung tangan
def _run(side, gap, cls=LimitedSignal, **cfg):
    """Close bar sinyal 4000, ATR(14) = 8 (rentang tiap bar 8), jadi batasnya 2,40."""
    o = 4000 + gap
    df = bars([(4000, 4004, 3996, 4000)] * 2 + [(o, o + 1, o - 1, o)])
    return Backtest(df, cls(1, side, 4000 - side * 10, 4000 + side * 60), Config(**{**BASE_CFG, **cfg})).run()


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("direction", [1, -1])
def test_boundary_is_inclusive_in_both_directions(side, direction):
    # 4002,40 - 4000 terbaca 2,4000000000000909 di float: tepat di batas tidak boleh gugur karenanya.
    assert (4002.4 - 4000) > 0.3 * 8
    at = _run(side, direction * 2.4)
    assert at.df["atr"].iat[1] == pytest.approx(8.0)
    assert (len(at.trades), at.skipped_gap) == (1, 0)
    over = _run(side, direction * 2.41)
    assert (len(over.trades), over.skipped_gap, over.skipped_rr, over.skipped_undersized) == (0, 1, 0, 0)


@pytest.mark.parametrize("side", SIDES)
def test_spread_and_slippage_do_not_count_as_gap(side):
    """Kedua harga bid: biaya sebesar apa pun tidak mengubah keputusan gap."""
    assert _run(side, 2.4, spread=1.0, slippage=0.5).skipped_gap == 0


def test_iqa_f1_and_f2_examples_are_skipped():
    """Contoh IQA: gap searah $20 (F1) dan BUY dengan open 3992, SL 3990 (F2)."""
    for gap in (20, -8):
        assert _run(1, gap, spread=0.25).skipped_gap == 1
        assert _run(1, gap, spread=0.25, max_entry_gap_atr=None).skipped_gap == 0


def test_strategy_without_the_flag_and_none_have_no_limit():
    assert _run(1, 5.0, cls=FixedSignal).skipped_gap == 0
    assert len(_run(1, 5.0, max_entry_gap_atr=None).trades) == 1


def test_only_breakout_and_trend_are_limited():
    assert {n for n, c in REGISTRY.items() if c.entry_gap_limited} == set(LIMITED)
    assert Strategy.entry_gap_limited is False and Config().max_entry_gap_atr == 0.3


# ----------------------------------------------------------------- penghitung setup terlewat
def test_each_skipped_setup_is_counted_once_by_first_cause():
    # Gap 5 juga membuat RR gagal (TP 4006) dan lot kurang (equity 100): hanya gap yang dihitung.
    o = 4005
    df = bars([(4000, 4004, 3996, 4000)] * 2 + [(o, o + 1, o - 1, o)])

    def counts(tp, equity, limit):
        bt = Backtest(df, LimitedSignal(1, 1, 3990.0, tp),
                      Config(**{**BASE_CFG, "initial_equity": equity, "max_entry_gap_atr": limit})).run()
        return bt.skipped_gap, bt.skipped_rr, bt.skipped_undersized, len(bt.trades)

    assert counts(4006.0, 100, 0.3) == (1, 0, 0, 0)
    assert counts(4006.0, 100, None) == (0, 1, 0, 0)
    assert counts(4060.0, 100, None) == (0, 0, 1, 0)
    assert counts(4060.0, 50_000, None) == (0, 0, 0, 1)


def test_stop_already_passed_at_open_is_counted_as_rr():
    bt = _run(1, -15.0, cls=FixedSignal)  # open 3985, SL 3990
    assert (bt.trades, bt.skipped_rr) == ([], 1)


def test_counters_reset_on_rerun():
    bt = _run(1, 5.0)
    bt.run()
    assert bt.skipped_gap == 1


# ------------------------------------------------------------- strategi asli, empat arah gap
@pytest.fixture(scope="module")
def real_signals(flat):
    out = {}
    for name in REGISTRY:
        bt = Backtest(flat, REGISTRY[name](), Config(**FREE)).run()
        opened = {t.entry_time for t in bt.trades}
        out[name] = [(flat.index.get_loc(t) - 1, side) for side in SIDES for t in sorted(opened)
                     if bt.signals["side"].iat[flat.index.get_loc(t) - 1] == side]
    return out


def _with_entry_bar(df, t, open_, extra=0.0):
    """Data sampai bar entry t+1 (ditambah dua bar), dengan open bar entry diganti."""
    cut = df.iloc[: t + 4].copy()
    i = t + 1
    cut.iloc[i, cut.columns.get_loc("open")] = open_
    cut.iloc[i, cut.columns.get_loc("high")] = max(open_, cut["high"].iat[i]) + extra
    cut.iloc[i, cut.columns.get_loc("low")] = min(open_, cut["low"].iat[i]) - extra
    return cut


def _entry_decision(df, name, t, **cfg):
    bt = Backtest(df, REGISTRY[name](), Config(**{**FREE, **cfg})).run()
    entry = [x for x in bt.trades if x.entry_time == df.index[t + 1]]
    return bt, entry


@pytest.mark.parametrize("name", LIMITED)
@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize("direction", [1, -1])
def test_real_strategies_at_and_just_above_the_limit(flat, real_signals, name, side, direction):
    picks = [t for t, s in real_signals[name] if s == side][:3]
    assert len(picks) == 3
    full_atr = Backtest(flat, REGISTRY[name](), Config(**FREE)).df["atr"]
    for t in picks:
        close, limit = flat["close"].iat[t], 0.3 * full_atr.iat[t]
        base, entry = _entry_decision(_with_entry_bar(flat, t, close + direction * limit), name, t)
        assert len(entry) == 1, (name, side, direction, t)
        over, none = _entry_decision(_with_entry_bar(flat, t, close + direction * (limit + 0.01)), name, t)
        assert none == [] and over.skipped_gap == base.skipped_gap + 1


@pytest.mark.parametrize("name", LIMITED)
@pytest.mark.parametrize("scenario", COST_SCENARIOS)
def test_no_trade_beyond_limit_on_gapped_data(gapped, name, scenario):
    cfg = scenario_config(Config(**FREE), COST_SCENARIOS[scenario])
    bt = Backtest(gapped, REGISTRY[name](), cfg).run()
    gap = (gapped["open"] - gapped["close"].shift(1)).abs()
    ratio = (gap / bt.df["atr"].shift(1)).loc[[t.entry_time for t in bt.trades]]
    assert bt.skipped_gap > 0 and len(bt.trades) >= 10
    assert (ratio <= 0.3 + 1e-9).all() and (ratio > 0).any()


# ------------------------------------------------------------------------------ smc identik
@pytest.mark.parametrize("scenario", COST_SCENARIOS)
def test_smc_is_identical_with_and_without_the_limit(gapped, scenario):
    frames = []
    for limit in (None, 0.3, 1e-6):
        cfg = scenario_config(Config(max_entry_gap_atr=limit), COST_SCENARIOS[scenario])
        bt = Backtest(gapped, REGISTRY["smc"](), cfg).run()
        assert bt.trades and bt.skipped_gap == 0
        frames.append((bt.trades_frame(), bt.equity_curve, bt.skipped_rr, bt.skipped_undersized))
    for frame, curve, rr, lot in frames[1:]:
        pd.testing.assert_frame_equal(frame, frames[0][0], check_exact=True)
        pd.testing.assert_series_equal(curve, frames[0][1], check_exact=True)
        assert (rr, lot) == frames[0][2:]


# -------------------------------------------------------------------------- tanpa lookahead
@pytest.mark.parametrize("name", LIMITED)
@pytest.mark.parametrize("factor", [0.95, 1.05])
def test_decision_uses_only_signal_atr_and_entry_open(flat, real_signals, name, factor):
    """High, low, close bar entry dan semua bar sesudahnya diacak: keputusan, entry, SL, TP dan
    lot tetap. ATR bar entry melonjak karena acakan itu, jadi ATR yang salah bar akan ketahuan."""
    atr = Backtest(flat, REGISTRY[name](), Config(**FREE)).df["atr"]
    rng = np.random.default_rng(3)
    for t in [t for t, _ in real_signals[name]][::7][:8]:
        open_ = flat["close"].iat[t] + 0.3 * factor * atr.iat[t]
        calm = _with_entry_bar(flat, t, open_)
        wild = _with_entry_bar(flat, t, open_, extra=200.0)
        wild.iloc[t + 1, wild.columns.get_loc("close")] = open_ + rng.normal(0, 50)
        wild.iloc[t + 2:, :4] *= rng.uniform(0.8, 1.2)
        (a, ea), (b, eb) = _entry_decision(calm, name, t), _entry_decision(wild, name, t)
        assert b.df["atr"].iat[t + 1] > 3 * a.df["atr"].iat[t + 1]
        assert len(ea) == len(eb) == (1 if factor < 1 else 0)
        for x, y in zip(ea, eb):
            assert (x.entry, x.tp, x.lot, x.risk_dist) == (y.entry, y.tp, y.lot, y.risk_dist)


@pytest.mark.parametrize("name", LIMITED)
def test_past_decisions_do_not_change_when_future_is_cut(gapped, name):
    full = Backtest(gapped, REGISTRY[name](), Config(**FREE)).run().trades_frame()[TRADE_COLS]
    for n in (9000, 17000, 24000):
        cut = Backtest(gapped.iloc[:n], REGISTRY[name](), Config(**FREE)).run().trades_frame()[TRADE_COLS]
        last = gapped.index[n - 1]
        pd.testing.assert_frame_equal(cut[cut["exit_time"] < last], full[full["exit_time"] < last], check_exact=True)
