"""Point-in-time gates and shared XAUUSD lot sizing."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Protocol

from xauusd.engine import CONTRACT_SIZE, size_position

from .config import positive_number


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
        spread = ask - bid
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
        if min(reference, sl, tp) <= 0 or distance <= spread + (cfg.slippage if market_fill else 0):
            return None, "INVALID_BRACKET"
        lot, loss = size_position(
            equity, distance, risk_pct=cfg.risk_pct, min_lot=cfg.min_lot,
            lot_step=cfg.lot_step, max_lot=cfg.max_lot,
            cost_per_lot=cfg.commission_per_lot + cfg.slippage * CONTRACT_SIZE,
        )
        budget = equity * cfg.risk_pct / 100
        if lot <= 0 or loss > budget + 1e-10:
            return None, "UNDERSIZED_OR_OVER_BUDGET"
        return RiskPlan(reference, sl, tp, distance, equity, budget, loss, lot), None
