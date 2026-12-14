"""Validate the published bracket against observed executable quotes."""

from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction

from xauusd.research.market import spread_width
from xauusd.research.risk import RiskPlan


@dataclass
class SignalEligibility:
    signal_id: str
    published_at: datetime
    side: str
    risk: RiskPlan
    atr: float
    entry_price: float | None = None
    reason: str | None = None

    def check(self, quote, strategy, contract_size):
        if self.reason is not None or quote.market_at < self.published_at:
            return
        buy = self.side == "LONG"
        entry = quote.ask if buy else quote.bid
        risk = self.risk
        if (buy and quote.bid <= risk.sl) or (not buy and quote.ask >= risk.sl):
            self.reason = "STOP_ALREADY_REACHED"
        elif (buy and quote.ask >= risk.tp) or (not buy and quote.bid <= risk.tp):
            self.reason = "TARGET_ALREADY_REACHED"
        elif spread_width(quote.bid, quote.ask) / self.atr > strategy.max_spread_atr:
            self.reason = "SPREAD_ATR_LIMIT"
        elif self.entry_price is not None:
            if entry != self.entry_price:
                self.reason = "ENTRY_PRICE_CHANGED"
        else:
            # Use the approved loss model and the existing lot, SL and budget.
            # The published close-based risk plan remains immutable.
            remaining_stop = abs(Fraction(str(entry)) - Fraction(str(risk.sl)))
            loss_distance = max(Fraction(str(risk.stop_distance)), remaining_stop)
            loss = ((loss_distance + Fraction(str(strategy.slippage))) * Fraction(str(contract_size))
                    + Fraction(str(strategy.commission_per_lot))) * Fraction(str(risk.lot))
            if loss > Fraction(str(risk.budget_usd)):
                self.reason = "ENTRY_RISK_BUDGET_EXCEEDED"
            else:
                self.entry_price = entry
