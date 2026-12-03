"""Synthetic event replay for executable bid/ask brackets."""

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta

from xauusd.engine import CONTRACT_SIZE

from .config import positive_number
from .market import Candle, Quote, grid_floor
from .risk import RiskGate, RiskPlan
from .signals import SignalEngine


@dataclass
class Position:
    trade_id: int
    side: int
    opened_at: datetime
    deadline: datetime
    covered_until: datetime
    plan: RiskPlan


class Execution:
    def __init__(self, cfg, timeframe, initial_equity, news):
        if not positive_number(initial_equity):
            raise ValueError("initial equity must be finite and positive")
        self.cfg = cfg
        self.timeframe = timeframe
        self.balance = initial_equity
        self.risk = RiskGate(cfg, news)
        self.positions = []
        self.events = []
        self.last_open = None
        self.next_id = 1

    def equity(self, bid, ask):
        return self.balance + sum(
            p.plan.lot * (
                (p.side * ((bid if p.side == 1 else ask) - p.plan.reference_price)
                 - self.cfg.slippage) * CONTRACT_SIZE - self.cfg.commission_per_lot
            )
            for p in self.positions
        )

    def _exit(self, position, price, reason, observed_at, *, at_open=False):
        plan = position.plan
        self.balance += plan.lot * (
            position.side * (price - plan.reference_price) * CONTRACT_SIZE - self.cfg.commission_per_lot
        )
        self.positions.remove(position)
        self.events.append({
            "event": "EXIT", "trade_id": position.trade_id, "reason": reason, "price": price,
            "observed_at": observed_at.isoformat(), "at_open": at_open,
        })

    def on_candle(self, bar):
        if (not bar.valid(self.timeframe) or
                bar.available_at - bar.closes_at > timedelta(seconds=self.cfg.max_candle_delay_seconds)):
            return
        q = self.last_open
        if (q is None or not q.valid() or q.timestamp != bar.opens_at
                or (q.bid, q.ask) != (bar.bid.open, bar.ask.open)):
            return
        for position in self.positions[:]:
            if position.covered_until != bar.opens_at or bar.opens_at >= position.deadline:
                continue
            side, plan = position.side, position.plan
            adverse = bar.bid.low if side == 1 else bar.ask.high
            favorable = bar.bid.high if side == 1 else bar.ask.low
            if side * (adverse - plan.sl) <= 0:
                self._exit(position, plan.sl - side * self.cfg.slippage, "STOP", bar.available_at)
            elif side * (favorable - plan.tp) >= 0:
                self._exit(position, plan.tp, "TARGET", bar.available_at)
            else:
                position.covered_until = bar.closes_at

    def on_quote(self, quote, signal):
        cfg = self.cfg
        if grid_floor(quote.timestamp, self.timeframe) != quote.timestamp:
            raise ValueError("entry and exit quotes must be on timeframe boundaries")
        self.last_open = quote
        stamp = quote.timestamp
        actionable = (signal is not None and signal.entry_at == stamp and signal.timestamp <= stamp
                      and signal.direction in ("LONG", "SHORT"))
        carried = bool(self.positions)
        if not quote.valid():
            reason = "INVALID_QUOTE"
        else:
            data_gap = False
            for position in self.positions[:]:
                side, plan = position.side, position.plan
                price = quote.bid if side == 1 else quote.ask
                market_exit = price - side * cfg.slippage
                if position.covered_until != stamp:
                    data_gap = True
                    self._exit(position, market_exit, "DATA_GAP", stamp, at_open=True)
                elif side * (price - plan.sl) <= 0:
                    self._exit(position, market_exit, "STOP_GAP", stamp, at_open=True)
                elif side * (price - plan.tp) >= 0:
                    self._exit(position, plan.tp, "TARGET_GAP", stamp, at_open=True)
                elif stamp >= position.deadline:
                    self._exit(position, market_exit, "TIME_STOP", stamp, at_open=True)
            if not actionable:
                return
            reason = None
            if data_gap:
                reason = "DATA_GAP"
            elif carried and cfg.max_positions == 1:
                reason = "POSITION_RESERVED_AT_OPEN"
            elif signal.session_end is not None and stamp >= signal.session_end:
                reason = "SESSION_EXPIRED"
            else:
                side = 1 if signal.direction == "LONG" else -1
                plan, reason = self.risk.plan(
                    stamp, quote.bid, quote.ask, side, signal.feature_snapshot["atr"],
                    self.equity(quote.bid, quote.ask), len(self.positions), market_fill=True,
                )
                if plan:
                    deadline = stamp + timedelta(minutes=cfg.max_hold_minutes)
                    self.positions.append(Position(self.next_id, side, stamp, deadline, stamp, plan))
                    self.events.append({
                        "event": "ENTRY", "trade_id": self.next_id, "timestamp": stamp.isoformat(),
                        "signal_timestamp": signal.timestamp.isoformat(),
                        "strategy_id": signal.strategy_id, "source_strategy_id": signal.source_strategy_id,
                        "config_hash": signal.config_hash, "direction": signal.direction, **asdict(plan),
                    })
                    self.next_id += 1
                    return
        if actionable:
            self.events.append({
                "event": "REJECTED", "timestamp": stamp.isoformat(),
                "signal_timestamp": signal.timestamp.isoformat(), "reason": reason,
            })


class Replay:
    """One independent experiment and timeframe, fed in availability order."""

    def __init__(self, cfg, timeframe, strategy_id, *, initial_equity, news=None):
        self.signal_engine = SignalEngine(cfg, timeframe, strategy_id, news)
        self.execution = Execution(cfg, timeframe, initial_equity, news)
        self.signals = []
        self.pending = None
        self.clock = None

    def feed(self, event):
        if not isinstance(event, (Candle, Quote)):
            raise TypeError("replay requires a Candle or Quote")
        # Closes at a shared timestamp are published before the open quote.
        key = (event.available_at, 0, event.opens_at) if isinstance(event, Candle) else (
            event.timestamp, 1, event.timestamp
        )
        if self.clock is not None and key <= self.clock:
            raise ValueError("events must increase in availability, close-before-open order")
        self.clock = key
        if isinstance(event, Quote):
            if self.pending and self.pending.entry_at < event.timestamp:
                self.execution.events.append({
                    "event": "REJECTED", "timestamp": event.timestamp.isoformat(),
                    "signal_timestamp": self.pending.timestamp.isoformat(), "reason": "ENTRY_QUOTE_MISSING",
                })
            self.execution.on_quote(event, self.pending)
            self.pending = None
            return
        opening = self.execution.last_open
        if opening is not None and opening.timestamp == event.opens_at and (
            not opening.valid() or (opening.bid, opening.ask) != (event.bid.open, event.ask.open)
        ):
            event = replace(event, complete=False)
        self.execution.on_candle(event)
        equity = (self.execution.equity(event.bid.close, event.ask.close)
                  if event.valid(self.execution.timeframe) else self.execution.balance)
        signal = self.signal_engine.on_candle(event, equity=equity, positions=len(self.execution.positions))
        self.signals.append(signal)
        if self.pending and self.pending.entry_at < signal.timestamp:
            self.execution.events.append({
                "event": "REJECTED", "timestamp": signal.timestamp.isoformat(),
                "signal_timestamp": self.pending.timestamp.isoformat(), "reason": "ENTRY_QUOTE_MISSING",
            })
        self.pending = signal if signal.entry_at is not None else None
