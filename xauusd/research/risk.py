"""Point-in-time gates and shared XAUUSD lot sizing."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from fractions import Fraction
from math import isclose
from typing import Protocol

from xauusd.engine import CONTRACT_SIZE

from .config import positive_number
from .market import spread_width


class NewsStatus(Enum):
    CLEAR = "CLEAR"
    BLOCKED = "BLOCKED"
    UNKNOWN = "UNKNOWN"


class NewsFilter(Protocol):
    def __call__(self, timestamp: datetime) -> NewsStatus:
        """Return the calendar decision based only on knowledge at timestamp."""


@dataclass(frozen=True)
class RiskPlan:
    reference_price: float
    sl: float
    tp: float
    stop_distance: float
    equity: float
    budget_usd: float
    planned_loss_usd: float
    lot: float


class RiskGate:
    def __init__(self, cfg, news: NewsFilter | None):
        self.cfg = cfg
        self.news = news

    def plan(self, stamp, bid, ask, side, atr, equity, positions, *, market_fill=False):
        cfg = self.cfg
        if not positive_number(atr):
            return None, "ATR_UNAVAILABLE"
        if not (positive_number(bid) and positive_number(ask) and ask >= bid):
            return None, "INVALID_QUOTE"
        spread = spread_width(bid, ask)
        if spread / atr > cfg.max_spread_atr:
            return None, "SPREAD_ATR_LIMIT"
        if positions >= cfg.max_positions:
            return None, "POSITION_LIMIT"
        status = self.news(stamp) if self.news is not None else NewsStatus.UNKNOWN
        if status is not NewsStatus.CLEAR:
            return None, "NEWS_BLACKOUT" if status is NewsStatus.BLOCKED else "NEWS_UNAVAILABLE"
        if not positive_number(equity):
            return None, "EQUITY_UNAVAILABLE"
        reference = ask if side == 1 else bid
        reference += side * cfg.slippage if market_fill else 0
        distance = cfg.stop_atr * atr
        sl, tp = reference - side * distance, reference + side * distance * cfg.reward_multiple
        if (not all(positive_number(value) for value in (reference, sl, tp, distance))
                or distance <= spread + (cfg.slippage if market_fill else 0)
                or not isclose(side * (reference - sl), distance, rel_tol=1e-9)
                or not isclose(side * (tp - reference), distance * cfg.reward_multiple, rel_tol=1e-9)):
            return None, "INVALID_BRACKET"

        # Decimal configuration/quote units expressed as rationals avoid an
        # upward tolerance at lot boundaries and floor to the largest feasible lot.
        budget = Fraction(str(equity)) * Fraction(str(cfg.risk_pct)) / 100
        loss_per_lot = ((Fraction(str(distance)) + Fraction(str(cfg.slippage))) * int(CONTRACT_SIZE)
                        + Fraction(str(cfg.commission_per_lot)))
        step = Fraction(str(cfg.lot_step))
        lot = min(budget / loss_per_lot, Fraction(str(cfg.max_lot))) // step * step
        if lot < Fraction(str(cfg.min_lot)):
            return None, "UNDERSIZED_OR_OVER_BUDGET"
        loss = lot * loss_per_lot
        if not all(positive_number(float(value)) for value in (budget, loss, lot)):
            return None, "UNDERSIZED_OR_OVER_BUDGET"
        return RiskPlan(reference, sl, tp, distance, equity, float(budget), float(loss), float(lot)), None
