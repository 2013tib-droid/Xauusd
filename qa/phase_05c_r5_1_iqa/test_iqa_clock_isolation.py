"""IQA-K/I: clock-step detection, UTC attestation bounds, and execution isolation.

Clock probes are synthetic. They do not qualify any host oscillator, NTP/W32Time
behaviour, or the external reference provider.
"""

import ast
from datetime import timedelta
from pathlib import Path

import pytest

from iqa_harness import EPOCH
from xauusd.realtime.market_data.batch import CLOCK_TOLERANCE_NS, ClockAnomaly, ReadClock
from xauusd.realtime.market_data.utc_reference import UTCObservation

REPO = Path(__file__).resolve().parents[2]
PACKAGE = REPO / "xauusd" / "realtime" / "market_data"


class Clocks:
    def __init__(self):
        self.wall_us, self.mono_ns = 1_900_000_000_000_000, 7 * 10**12

    def wall(self):
        return EPOCH + timedelta(microseconds=self.wall_us)

    def mono(self):
        return self.mono_ns

    def both(self, seconds):
        self.wall_us += round(seconds * 1e6)
        self.mono_ns += round(seconds * 1e9)


def sampler():
    c = Clocks()
    r = ReadClock(c.wall, c.mono)
    r.sample()
    return c, r


@pytest.mark.parametrize("elapsed,step_ms,ok", [(1, 1_999, True), (1, 2_001, False),
                                                (0, -1, False), (1, -249, True),
                                                (1, -251, False)],
                         ids=["fwd_within", "fwd_beyond", "below_previous_1ms", "lag_249ms", "lag_251ms"])
def test_single_wall_step(elapsed, step_ms, ok):
    c, r = sampler()
    c.both(elapsed)
    c.wall_us += step_ms * 1000
    if ok:
        r.sample()
    else:
        with pytest.raises(ClockAnomaly):
            r.sample()


def test_slow_drift_trips_against_anchor_not_just_previous():
    """1.9 s of cumulative divergence is tolerated; 2.0+ s against the anchor stops."""
    c, r = sampler()
    for _ in range(19):
        c.both(10)
        c.wall_us += 100_000  # +100 ms per step: each step alone is far below tolerance
        r.sample()
    c.both(10)
    c.wall_us += 150_000
    with pytest.raises(ClockAnomaly, match="CLOCK_SKEW"):
        r.sample()


def test_monotonic_ahead_of_wall_beyond_250ms_is_rejected():
    c, r = sampler()
    c.both(1)
    c.mono_ns += 251_000_000
    with pytest.raises(ClockAnomaly, match="CLOCK_SKEW"):
        r.sample()


def test_monotonic_regression_is_rejected():
    c, r = sampler()
    c.mono_ns -= 1
    with pytest.raises(ClockAnomaly, match="CLOCK_MONOTONIC_REGRESSION"):
        r.sample()


def test_tolerance_constant_is_two_seconds():
    # Recorded so that a silent widening shows up as an audit diff.
    assert CLOCK_TOLERANCE_NS == 2_000_000_000


def obs(reference_ms=1_900_000_000_000, began=10**12, rtt=100_000_000, challenge="ab" * 16):
    return UTCObservation(reference_ms, began, began + rtt, challenge)


def test_attestation_accepts_consistent_and_rejects_offset():
    o = obs()
    observed = o.received_ns  # 50 ms after the round-trip midpoint
    o.check(1_900_000_000_000 + 50, observed, 0)
    # Uncertainty = 500 ms (HTTP Date resolution) + 250 ms allowance + rtt/2 = 800 ms.
    o.check(1_900_000_000_000 + 50 + 800, observed, 0)
    o.check(1_900_000_000_000 + 50 - 800, observed, 0)
    with pytest.raises(ClockAnomaly, match="ATTESTATION_MISMATCH"):
        o.check(1_900_000_000_000 + 50 + 801, observed, 0)


@pytest.mark.parametrize("field,value", [("rtt", 500_000_001), ("age", 15_000_000_001),
                                         ("challenge", "z" * 32), ("challenge", "ab" * 15)])
def test_attestation_rejects_stale_slow_or_malformed(field, value):
    o = obs(rtt=value if field == "rtt" else 100_000_000,
            challenge=value if field == "challenge" else "ab" * 16)
    observed = o.received_ns + (value if field == "age" else 0)
    now = 1_900_000_000_000 + (observed - (o.began_ns + (o.received_ns - o.began_ns) // 2)) // 10**6
    with pytest.raises(ClockAnomaly):
        o.check(now, observed, 0)


# --- Isolation: static scan of the market-data package -----------------------

FORBIDDEN = {
    "order_send", "order_check", "order_calc_margin", "order_calc_profit", "positions_get",
    "positions_total", "orders_get", "orders_total", "history_orders_get", "history_deals_get",
    "TRADE_ACTION_DEAL", "TRADE_ACTION_PENDING", "Close", "Buy", "Sell",
}


def names(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            yield node.attr
        elif isinstance(node, ast.Name):
            yield node.id
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value


@pytest.mark.parametrize("module", sorted(p.name for p in PACKAGE.glob("*.py")) + ["../mt5.py"])
def test_no_trading_symbols_in_market_data_path(module):
    tree = ast.parse((PACKAGE / module).read_text(encoding="utf-8"))
    assert not FORBIDDEN & set(names(tree))


def test_worker_operation_whitelist_is_read_only():
    tree = ast.parse((PACKAGE / "sdk_worker.py").read_text(encoding="utf-8"))
    worker = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_worker")
    ops = {c.comparators[0].value for c in ast.walk(worker)
           if isinstance(c, ast.Compare) and isinstance(c.left, ast.Name) and c.left.id == "operation"}
    assert ops == {"connect", "pages", "native", "close"}


def test_signal_and_execution_modules_do_not_import_tick_capture():
    offenders = []
    for path in (REPO / "xauusd").rglob("*.py"):
        if PACKAGE in path.parents:
            continue
        text = path.read_text(encoding="utf-8")
        if "tick_journal" in text or "tick_capture" in text:
            offenders.append(str(path.relative_to(REPO)))
    assert offenders == []


def test_account_guard_requires_disabled_python_trading_and_demo_mode():
    source = (PACKAGE / "mt5.py").read_text(encoding="utf-8")
    assert 'getattr(terminal, "tradeapi_disabled", None) is not True' in source
    assert "ACCOUNT_TRADE_MODE_DEMO" in source and "MT5_ACCOUNT_CHANGED" in source
