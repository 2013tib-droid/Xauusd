"""Operational, serialized portfolio reservations, separate from standalone replay."""

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

from ..market import utc


@dataclass(frozen=True)
class Limits:
    trade: float = .0025
    aggregate: float = .0025
    positions: int = 1
    daily: float = .01
    weekly: float = .03

    def __post_init__(self):
        if (type(self.positions) is not int or self.positions < 1
                or any(not 0 < v <= 1 for v in (self.trade, self.aggregate, self.daily, self.weekly))):
            raise ValueError("invalid portfolio limits")


@dataclass(frozen=True)
class Request:
    order_id: str
    strategy: str
    timeframe: str
    planned_loss: float


def finite_money(value):
    try:
        return type(value) in (int, float) and isfinite(value)
    except OverflowError:
        return False


class Portfolio:
    """One actor owns marks and reservations. A reservation consumes capacity until released."""

    def __init__(self, limits=Limits()):
        self.limits = limits
        self.open = {}
        self.seen = set()
        self.clock = None
        self.periods = [None, None]
        self.equity = None

    def mark(self, stamp, realized_equity, unrealized_net):
        stamp = utc(stamp)
        if ((self.clock and stamp < self.clock)
                or not all(map(finite_money, (realized_equity, unrealized_net)))
                or not isfinite(realized_equity + unrealized_net)):
            raise ValueError("invalid or out-of-order portfolio mark")
        equity = Fraction(str(realized_equity)) + Fraction(str(unrealized_net))
        previous = self.equity
        self.clock, self.equity = stamp, equity
        day = stamp.date()
        week = day.isocalendar()[:2]
        for i, (key, limit) in enumerate(zip((day, week), (self.limits.daily, self.limits.weekly))):
            limit = Fraction(str(limit))
            prior = self.periods[i]
            if prior is None or prior[0] != key:
                baseline = equity if previous is None or previous <= 0 else previous
                self.periods[i] = (key, baseline, equity <= baseline * (1 - limit))
            else:
                _, baseline, locked = prior
                self.periods[i] = (key, baseline, locked or equity <= baseline * (1 - limit))

    def reserve(self, stamp, requests):
        if self.clock is None or utc(stamp) != self.clock:
            raise ValueError("reservation requires a current equity mark")
        requests = list(requests)
        ids = [r.order_id for r in requests]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate order IDs in arbitration batch")
        decisions = {}
        trade_cap = self.equity * Fraction(str(self.limits.trade))
        aggregate_cap = self.equity * Fraction(str(self.limits.aggregate))
        for r in sorted(requests, key=lambda r: (r.strategy, r.timeframe, r.order_id)):
            reason = None
            if r.order_id in self.seen:
                reason = "DUPLICATE_ORDER"
            elif self.equity <= 0 or any(p[2] for p in self.periods):
                reason = "LOSS_LOCKOUT"
            elif not finite_money(r.planned_loss) or not 0 < Fraction(str(r.planned_loss)) <= trade_cap:
                reason = "TRADE_RISK"
            elif self.open:
                reason = "POSITION_LIMIT" if len(self.open) >= self.limits.positions else "XAUUSD_SCALE_IN"
            elif Fraction(str(r.planned_loss)) > aggregate_cap:
                reason = "AGGREGATE_RISK"
            else:
                self.open[r.order_id] = r.planned_loss
            self.seen.add(r.order_id)
            decisions[r.order_id] = reason
        return decisions

    def release(self, order_id):
        del self.open[order_id]
