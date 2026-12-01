"""Shared, hand-calculated Python and browser engine regressions."""

import json
import math
from pathlib import Path

import pandas as pd
import pytest

from test_engine import BASE_CFG, bars
from xauusd.engine import Backtest, Config
from xauusd.metrics import summarise
from xauusd.strategies.base import Strategy


CASES = json.loads(
    (Path(__file__).resolve().parents[1] / "web/tests/engine_cases.json").read_text()
)
DEFAULT_SIGNALS = [[0, 1, 98, 104]]


class Signals(Strategy):
    def __init__(self, signals):
        self.signals = signals

    def generate(self, df):
        output = self.empty_signals(df)
        for i, side, sl, tp, *invalidation in self.signals:
            output.iloc[i] = [side, sl, tp, invalidation[0] if invalidation else math.nan]
        return output


def check(actual, expected):
    for field, value in expected.items():
        assert actual[field] == (pytest.approx(value, abs=1e-8) if isinstance(value, (float, int)) else value), field


@pytest.mark.parametrize("name", CASES)
def test_manual_engine_case(name):
    case = CASES[name]
    config = {**BASE_CFG, "initial_equity": 10000, **case.get("config", {})}
    df = bars(case["bars"], freq=f"{config.get('timeframe_minutes', 15)}min")
    bt = Backtest(df, Signals(case.get("signals", DEFAULT_SIGNALS)), Config(**config)).run()
    assert len(bt.trades) == len(case["expected"])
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
        assert trade.pnl == pytest.approx(trade.gross_pnl - trade.commission)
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
    assert summarise(trades, equity, 100, minutes)["sharpe"] == sharpe
