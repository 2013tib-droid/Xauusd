"""Shared, hand-calculated Python and browser engine regressions."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from test_engine import BASE_CFG, bars
from xauusd.engine import Backtest, Config
from xauusd.metrics import passes, summarise
from xauusd.strategies.base import Strategy


CASES = json.loads(
    (Path(__file__).resolve().parents[1] / "web/tests/engine_cases.json").read_text()
)
DEFAULT_SIGNALS = [[0, 1, 98, 104]]


class Signals(Strategy):
    def __init__(self, signals, times=None):
        self.signals, self.times = signals, times or {}

    def generate(self, df):
        output = self.empty_signals(df)
        for i, side, sl, tp, *invalidation in self.signals:
            output.iloc[i] = [side, sl, tp, invalidation[0] if invalidation else math.nan]
        for column, stamp in self.times.items():  # entry_at / exit_at, ms UTC
            output[column] = pd.Timestamp(stamp).timestamp() * 1000
        return output


def check(actual, expected):
    for field, value in expected.items():
        assert actual[field] == (pytest.approx(value, abs=1e-8) if isinstance(value, (float, int)) else value), field


@pytest.mark.parametrize("name", CASES)
def test_manual_engine_case(name):
    case = CASES[name]
    config = {**BASE_CFG, "initial_equity": 10000, **case.get("config", {})}
    df = bars(case["bars"], freq=f"{config.get('timeframe_minutes', 15)}min")
    if "timestamps" in case:
        df.index = pd.to_datetime(case["timestamps"], utc=True)
    bt = Backtest(df, Signals(case.get("signals", DEFAULT_SIGNALS), case.get("signal_times")), Config(**config)).run()
    assert len(bt.trades) == len(case["expected"])
    if "partial_blocked" in case:
        assert bt.partial_blocked == case["partial_blocked"]
    for trade, expected in zip(bt.trades, case["expected"]):
        check({
            **vars(trade),
            "entry_bar": df.index.get_loc(trade.entry_time),
            "exit_bar": df.index.get_loc(trade.exit_time),
        }, expected)

    for key in ("equity", "balance"):
        if key in case:
            assert getattr(bt, f"{key}_curve").tolist() == pytest.approx(case[key])

    if "summary" in case:
        check(summarise(bt.trades_frame(), bt.equity_curve, config["initial_equity"]), case["summary"])

    for trade in bt.trades:
        assert trade.pnl == pytest.approx(trade.gross_pnl - trade.commission - trade.financing)
        assert trade.pnl == pytest.approx(sum(fill["pnl"] for fill in trade.fills))
        assert trade.lot == pytest.approx(sum(fill["lot"] for fill in trade.fills))
    if "fills" in case:
        fills = bt.trades[0].fills
        assert len(fills) == len(case["fills"])
        for fill, expected in zip(fills, case["fills"]):
            check({**fill, "bar": df.index.get_loc(fill["time"])}, expected)

    final_balance = config["initial_equity"] + sum(t.pnl for t in bt.trades)
    assert bt.balance_curve.iloc[-1] == pytest.approx(final_balance)
    assert bt.equity_curve.iloc[-1] == pytest.approx(final_balance)


@pytest.mark.parametrize("options", [
    {"spread": -1}, {"risk_pct": 101}, {"slippage": float("nan")},
    {"commission_per_lot": float("inf")}, {"min_lot": 0}, {"lot_step": 0},
    {"min_lot": 0.1, "max_lot": 0.09}, {"lot_step": 0.01, "max_lot": 0.015},
    {"partial_fraction": 1}, {"time_stop_bars": 1.5}, {"timeframe_minutes": 10},
    {"stop_out_pct": 100}, {"leverage": 0}, {"undersized_policy": "force"},
    {"max_entry_gap_atr": 0}, {"max_entry_gap_atr": -1}, {"max_entry_gap_atr": float("nan")},
])
def test_invalid_configuration(options):
    with pytest.raises(ValueError):
        Backtest(bars([[100, 100, 100, 100]]), Signals([]), Config(**options))


@pytest.mark.parametrize(("minutes", "annual_bars", "sharpe"), [(5, 72576, 190.49), (15, 24192, 109.98)])
def test_annualization(minutes, annual_bars, sharpe):
    from xauusd.metrics import bars_per_year

    # Returns [0.25, 0] have mean 0.125 and sample std 0.25 / sqrt(2).
    equity = pd.Series([100, 125, 125])
    trades = pd.DataFrame([{"r": 1, "pnl": 25, "bars_held": 1}])
    assert bars_per_year(minutes) == annual_bars
    assert round(summarise(trades, equity, 100, minutes)["sharpe"], 2) == sharpe


@pytest.mark.parametrize(("win", "trough", "total_r", "failure"), [
    (129.96, 85, 30.002, "profit factor"),
    (130, 84.996, 30.002, "max drawdown"),
    (130, 85, 29.992, "expectancy"),
    # T3 (owner, 24 Des 2026): tepat 0,15R (total 30R / 200 trade) tidak lolos.
    (130, 85, 30, "expectancy"),
    (130, 85, 30.002, None),
])
def test_qa_metric_boundaries(win, trough, total_r, failure):
    trades = pd.DataFrame({
        "pnl": [win, -100] + [0] * 198,
        "r": [total_r] + [0] * 199,
        "bars_held": [1] * 200,
    })
    ok, reasons = passes(summarise(trades, pd.Series([100, trough]), 100))
    assert ok == (failure is None)
    if failure:
        assert len(reasons) == 1 and reasons[0].startswith(failure)


@pytest.mark.parametrize(("trades", "lolos"), [(199, False), (200, True)])
def test_200_trades_required_even_with_years_of_data(trades, lolos):
    """T2 (owner, 24 Des 2026): minimal 200 trade, tanpa alternatif "12 bulan data"."""
    equity = pd.Series([100.0, 101.0], index=pd.to_datetime(["2020-01-02", "2022-12-30"], utc=True))
    frame = pd.DataFrame({"pnl": [2.0, -1.0] + [0.0] * (trades - 2), "r": [0.2] * trades, "bars_held": [1] * trades})
    ok, reasons = passes(summarise(frame, equity, 100))
    assert ok is lolos
    assert lolos or (len(reasons) == 1 and reasons[0].startswith("sampel terbatas"))
