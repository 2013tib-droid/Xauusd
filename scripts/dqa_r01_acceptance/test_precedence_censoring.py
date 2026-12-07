"""DQA-R-01 acceptance probe (independent): stop precedence, open-through fills, censoring, no-closure parity.

Small, hand-computed expectations; complements (does not replace) the candidates' 272 stop-coverage cases.
"""
import os
from dataclasses import replace
from datetime import timedelta

import pytest

if not os.environ.get("IQA_CANDIDATE_ROOT"):
    pytest.skip("set IQA_CANDIDATE_ROOT to a candidate checkout", allow_module_level=True)

from scripts.coordinated_delta_iqa.research.test_dqa_research_delta import (  # noqa: E402
    CFG, CLEAR, T0, Sig, SigShort, bar)
from xauusd.research.market import Quote  # noqa: E402
from xauusd.research.phase03c.execution import Replay  # noqa: E402
from xauusd.research.replay import Execution  # noqa: E402

SECOND = timedelta(seconds=1)


def make(minutes, side):
    cfg = replace(CFG, max_hold_minutes=240)
    sig = Sig() if side == 1 else SigShort()
    if minutes == 1:
        r = Replay(cfg, 15, "S01", initial_equity=10_000, news=CLEAR, resolution="M1")
        r.pending = sig
        r.feed(Quote(T0, 2000, 2000.2))
        return cfg, r, r.feed, r.feed_minute, r.position.plan
    r = Execution(cfg, minutes, 10_000, CLEAR)
    r.on_quote(Quote(T0, 2000, 2000.2), sig)
    return cfg, r, (lambda q: r.on_quote(q, None)), r.on_candle, r.positions[0].plan


def exits(r):
    return [e for e in r.events if e["event"] == "EXIT"]


def drive(minutes, side, chain, shape):
    """chain: kinds of opening quote for bars 1..n ('timely'|'late'|'missing'); last bar gets `shape`."""
    cfg, r, quote, candle, plan = make(minutes, side)
    step = timedelta(minutes=minutes)
    candle(bar(T0, minutes, 2000, 2000.5, 1999.5, 2000))
    for i, kind in enumerate(chain, 1):
        t = T0 + i * step
        if kind == "timely":
            quote(Quote(t, 2000, 2000.2))
        elif kind == "late":
            quote(Quote(t, 2000, 2000.2, available_at=t + SECOND))
        last = i == len(chain)
        hi, lo, op = 2000.5, 1999.5, 2000
        if last and shape in ("both", "stop"):
            hi, lo = (2001, 1980) if side == 1 else (2020, 1999)
        if last and shape == "both":
            hi, lo = 2030, 1970
        if last and shape == "through":
            op, hi, lo = (1990, 2001, 1985) if side == 1 else (2010, 2015, 1999)
        candle(bar(t, minutes, op, hi, lo, 2000))
    return cfg, r, quote, plan, T0 + (len(chain) + 1) * step


CHAINS = [("timely",), ("missing",), ("late",), ("missing", "late"), ("late", "missing", "late"),
          ("missing", "late", "missing", "late", "missing", "late", "missing")]
# A timely quote after an unconfirmed bar is itself a recovery point (accepted DATA_GAP policy), so
# unconfirmed chains contain only missing/late opens.


@pytest.mark.parametrize("minutes", [15, 1])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("chain", CHAINS)
@pytest.mark.parametrize("shape", ["both", "stop"])
def test_stop_booked_at_planned_loss_before_any_recovery(minutes, side, chain, shape):
    cfg, r, quote, plan, nxt = drive(minutes, side, chain, shape)
    ex = exits(r)
    assert [e["reason"] for e in ex] == ["STOP"], ex
    assert ex[0]["price"] == pytest.approx(plan.sl - side * cfg.slippage)
    assert r.balance - 10_000 == pytest.approx(-plan.planned_loss_usd)
    quote(Quote(nxt, 2000 + side * 8, 2000.2 + side * 8))          # recovery must not create a second exit
    assert len(exits(r)) == 1


@pytest.mark.parametrize("minutes", [15, 1])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("chain", CHAINS[1:])
def test_open_through_stop_fills_at_open_worse_than_planned(minutes, side, chain):
    cfg, r, _, plan, _ = drive(minutes, side, chain, "through")
    ex = exits(r)
    assert [e["reason"] for e in ex] == ["STOP"], ex
    opening = 1990 if side == 1 else 2010.2
    assert ex[0]["price"] == pytest.approx(opening - side * cfg.slippage)
    assert r.balance - 10_000 < -plan.planned_loss_usd


@pytest.mark.parametrize("minutes", [15, 1])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("chain", CHAINS[1:])
def test_censored_unconfirmed_chain_fabricates_no_exit(minutes, side, chain):
    _, r, _, _, _ = drive(minutes, side, chain, "quiet")
    assert exits(r) == []                                            # input ends: position stays open
    assert r.balance == 10_000


@pytest.mark.parametrize("minutes", [15, 1])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("chain", CHAINS[1:])
def test_quiet_unconfirmed_chain_recovers_as_data_gap(minutes, side, chain):
    cfg, r, quote, _, nxt = drive(minutes, side, chain, "quiet")
    quote(Quote(nxt, 2000 + side * 8, 2000.2 + side * 8))
    ex = exits(r)
    assert [e["reason"] for e in ex] == ["DATA_GAP"], ex
    assert ex[0]["observed_at"] == nxt.isoformat()


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("chain", CHAINS)
@pytest.mark.parametrize("shape", ["both", "stop", "through", "quiet"])
def test_parity_03b_vs_m1_without_closures(side, chain, shape):
    out = []
    for minutes in (15, 1):
        _, r, quote, _, nxt = drive(minutes, side, chain, shape)
        quote(Quote(nxt, 2000 + side * 8, 2000.2 + side * 8))
        ex = exits(r)
        # 03B labels a quote-time target TARGET_GAP and M1 labels it TARGET: compare the class and P&L.
        out.append(([e["reason"].removesuffix("_GAP") if e["reason"] != "DATA_GAP" else "DATA_GAP"
                     for e in ex], round(r.balance - 10_000, 6)))
    assert out[0] == out[1]
