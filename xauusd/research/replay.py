"""Synthetic event replay for executable bid/ask brackets."""

from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timedelta

from xauusd.engine import CONTRACT_SIZE

from .calendar import MarketCalendar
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
    stop_covered_until: datetime = field(init=False)

    def __post_init__(self):
        self.stop_covered_until = self.covered_until


class Execution:
    def __init__(self, cfg, timeframe, initial_equity, news, calendar=None):
        if not positive_number(initial_equity):
            raise ValueError("initial equity must be finite and positive")
        self.cfg = cfg
        self.timeframe = timeframe
        self.step = timedelta(minutes=timeframe)
        self.calendar = calendar if calendar is not None else MarketCalendar()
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

    def _exit(self, position, price, reason, observed_at, *, at_open=False, modeled=False):
        plan = position.plan
        self.balance += plan.lot * (
            position.side * (price - plan.reference_price) * CONTRACT_SIZE - self.cfg.commission_per_lot
        )
        self.positions.remove(position)
        self.events.append({
            "event": "EXIT", "trade_id": position.trade_id, "reason": reason, "price": price,
            "observed_at": observed_at.isoformat(), "at_open": at_open,
            **({"fill_basis": "OHLC_STOP_MODEL"} if modeled else {}),
        })

    def on_candle(self, bar):
        if (not bar.valid(self.timeframe) or
                bar.available_at - bar.closes_at > timedelta(seconds=self.cfg.max_candle_delay_seconds)
                or self.calendar.overlaps(bar.opens_at, bar.closes_at, bar.available_at)):
            return
        q = self.last_open
        timely = (q is not None and q.valid() and q.timestamp == bar.opens_at
                  and (q.bid, q.ask) == (bar.bid.open, bar.ask.open))
        for position in self.positions[:]:
            if (not self.calendar.contiguous(position.stop_covered_until, bar.opens_at)
                    or bar.opens_at >= position.deadline):
                continue
            side, plan = position.side, position.plan
            adverse = bar.bid.low if side == 1 else bar.ask.high
            favorable = bar.bid.high if side == 1 else bar.ask.low
            if side * (adverse - plan.sl) <= 0:
                opening = bar.bid.open if side == 1 else bar.ask.open
                base = opening if side * (opening - plan.sl) < 0 else plan.sl
                self._exit(position, base - side * self.cfg.slippage, "STOP", bar.available_at, modeled=True)
                continue
            # Contiguous OHLC evidence rules out a stop even without a timely open.
            position.stop_covered_until = bar.closes_at
            if not timely or position.covered_until != bar.opens_at:
                continue
            if side * (favorable - plan.tp) >= 0:
                self._exit(position, plan.tp, "TARGET", bar.available_at)
            else:
                position.covered_until = bar.closes_at

    def on_quote(self, quote, signal):
        cfg = self.cfg
        if grid_floor(quote.timestamp, self.timeframe) != quote.timestamp:
            raise ValueError("entry and exit quotes must be on timeframe boundaries")
        stamp = quote.timestamp
        if quote.observed_at != stamp:
            return
        actionable = (signal is not None and signal.entry_at == stamp and signal.timestamp <= stamp
                      and signal.direction in ("LONG", "SHORT"))
        carried = bool(self.positions)
        if self.calendar.overlaps(stamp, stamp + timedelta(microseconds=1), stamp):
            reason = "MARKET_CLOSED_ENTRY"
        elif not quote.valid():
            self.last_open = quote
            reason = "INVALID_QUOTE"
        else:
            self.last_open = quote
            data_gap = False
            for position in self.positions[:]:
                side, plan = position.side, position.plan
                price = quote.bid if side == 1 else quote.ask
                market_exit = price - side * cfg.slippage
                scheduled = self.calendar.covers(position.covered_until, stamp, stamp)
                if position.covered_until != stamp and not scheduled:
                    data_gap = True
                    self._exit(position, market_exit, "DATA_GAP", stamp, at_open=True)
                elif side * (price - plan.sl) <= 0:
                    self._exit(position, market_exit, "STOP_GAP", stamp, at_open=True)
                elif side * (price - plan.tp) >= 0:
                    self._exit(position, plan.tp, "TARGET_GAP", stamp, at_open=True)
                elif stamp >= position.deadline:
                    self._exit(position, market_exit, "TIME_STOP", stamp, at_open=True)
                else:
                    # A valid quote after a known closure resumes both evidence cursors, as in 03C M1;
                    # otherwise the first bar after the reopen would be skipped, stop included.
                    position.covered_until = position.stop_covered_until = stamp
            if not actionable:
                return
            reason = None
            if data_gap:
                reason = "DATA_GAP"
            elif carried and cfg.max_positions == 1:
                reason = "POSITION_RESERVED_AT_OPEN"
            elif signal.session_end is not None and stamp >= signal.session_end:
                reason = "SESSION_EXPIRED"
            elif self.calendar.overlaps(stamp, stamp + self.step, stamp):
                reason = "MARKET_CLOSED_ENTRY"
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

    def __init__(self, cfg, timeframe, strategy_id, *, initial_equity, news=None, calendar=None):
        self.signal_engine = SignalEngine(cfg, timeframe, strategy_id, news, calendar=calendar)
        self.execution = Execution(cfg, timeframe, initial_equity, news, calendar)
        self.signals = []
        self.pending = None
        self.clock = None

    def feed(self, event):
        if not isinstance(event, (Candle, Quote)):
            raise TypeError("replay requires a Candle or Quote")
        # Closes at a shared timestamp are published before the open quote.
        if isinstance(event, Quote):
            if grid_floor(event.timestamp, self.execution.timeframe) != event.timestamp:
                raise ValueError("entry and exit quotes must be on timeframe boundaries")
            key = (event.observed_at, 1, event.timestamp)
        else:
            key = (event.available_at, 0, event.opens_at)
        if self.clock is not None and key <= self.clock:
            raise ValueError("events must increase in availability, close-before-open order")
        self.clock = key
        if self.pending and self.pending.entry_at < key[0]:
            stale = isinstance(event, Quote) and self.pending.entry_at == event.timestamp
            self.execution.events.append({
                "event": "REJECTED", "timestamp": key[0].isoformat(),
                "signal_timestamp": self.pending.timestamp.isoformat(),
                "reason": "STALE_ENTRY_QUOTE" if stale else "ENTRY_QUOTE_MISSING",
            })
            self.pending = None
        if isinstance(event, Quote):
            if event.observed_at == event.timestamp:
                self.execution.on_quote(event, self.pending)
                self.pending = None
            return
        self.execution.on_candle(event)
        opening = self.execution.last_open
        if (event.valid(self.execution.timeframe) and opening is not None
                and opening.timestamp == event.opens_at
                and (not opening.valid() or (opening.bid, opening.ask) != (event.bid.open, event.ask.open))):
            event = replace(event, complete=False)
        equity = (self.execution.equity(event.bid.close, event.ask.close)
                  if event.valid(self.execution.timeframe) else self.execution.balance)
        signal = self.signal_engine.on_candle(event, equity=equity, positions=len(self.execution.positions))
        self.signals.append(signal)
        if signal.entry_at is not None:
            self.pending = signal
