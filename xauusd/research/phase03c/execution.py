"""Availability-ordered execution of unchanged v1 signals on independent accounts."""

from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from math import isfinite
from zoneinfo import ZoneInfo

from xauusd.engine import CONTRACT_SIZE

from ..calendar import MarketCalendar
from ..market import Candle, Quote, grid_floor, utc
from ..risk import RiskGate, RiskPlan
from ..signals import Signal, SignalEngine

MINUTE = timedelta(minutes=1)


@dataclass
class OpenTrade:
    signal: Signal
    quote: Quote
    plan: RiskPlan
    side: int
    covered: datetime
    mae: float = 0
    mfe: float = 0
    used_m1: bool = False
    stop_covered_until: datetime = field(init=False)

    def __post_init__(self):
        self.stop_covered_until = self.covered


class Replay:
    """One standalone v1 strategy. Use research.replay.Replay for legacy."""

    def __init__(self, cfg, timeframe, strategy, *, initial_equity, news=None,
                 calendar=None, resolution="tick", entry_wait=MINUTE, tick_gap=MINUTE):
        if (timeframe not in (5, 15) or resolution not in ("tick", "M1")
                or not isfinite(initial_equity) or initial_equity <= 0
                or entry_wait <= timedelta(0) or tick_gap <= timedelta(0)):
            raise ValueError("invalid execution configuration")
        self.cfg = cfg
        self.calendar = calendar or MarketCalendar()
        self.engine = SignalEngine(cfg, timeframe, strategy, news, calendar=self.calendar)
        self.gate = RiskGate(cfg, news)
        self.resolution = resolution
        self.entry_wait = entry_wait
        self.tick_gap = tick_gap
        self.balance = initial_equity
        self.position = self.pending = self.clock = self.opening = None
        self.events = []
        self.trades = []
        self.signals = []
        self.finished = False
        self.valuation = None

    def _record(self, event, **fields):
        self.events.append(dict(event=event, observed_at=self.clock[0].isoformat(), **fields))

    def _reject(self, reason):
        self._record("REJECTED", reason=reason, signal_timestamp=self.pending.timestamp.isoformat(),
                     resolution=self.resolution)
        self.pending = None

    def _expiry(self):
        deadline = self.pending.entry_at + self.entry_wait
        return min(deadline, self.pending.session_end or deadline)

    def feed(self, event, *, sequence=0):
        """A Candle is a strategy candle. An M1 execution candle uses feed_minute."""
        if isinstance(event, Quote):
            if type(sequence) is not int or sequence < 0:
                raise ValueError("native sequence must be a nonnegative integer")
            if self.resolution == "M1" and event.observed_at == event.timestamp and event.valid():
                if grid_floor(event.timestamp, 1) != event.timestamp:
                    raise ValueError("M1 execution requires minute opening quotes")
                if self.opening is not None and self.opening.timestamp == event.timestamp:
                    raise ValueError("duplicate or conflicting M1 opening quote")
            self._advance((event.observed_at, 2, event.timestamp, sequence))
            self._quote(event)
        elif isinstance(event, Candle):
            self._advance((event.available_at, 1, event.opens_at, 0))
            signal = self.engine.on_candle(event, equity=self.balance,
                                           positions=int(self.position is not None))
            self.signals.append(signal)
            if signal.entry_at is not None:
                if self.pending:
                    self._reject("SUPERSEDED")
                self.pending = signal
        else:
            raise TypeError("expected a Quote or strategy Candle")

    def _advance(self, key):
        if self.finished or (self.clock is not None and key <= self.clock):
            raise ValueError("events must increase by availability, type, timestamp and sequence")
        self.clock = key
        if self.pending and key[0] >= self._expiry():
            reason = "SESSION_EXPIRED" if self.pending.session_end == self._expiry() else "ENTRY_QUOTE_MISSING"
            self._reject(reason)

    def _mark(self, price):
        p = self.position
        excursion = p.side * (price - p.plan.reference_price) * p.plan.lot * CONTRACT_SIZE
        p.mae = min(p.mae, excursion)
        p.mfe = max(p.mfe, excursion)

    def _exit(self, price, reason, *, slip=0, ambiguous=False, fallback=None,
              midpoint=None):
        p = self.position
        plan = p.plan
        size = plan.lot * CONTRACT_SIZE
        stamp = self.clock[0]
        entry_mid = (p.quote.bid + p.quote.ask) / 2
        entry_side = p.quote.ask if p.side == 1 else p.quote.bid
        gross = None
        if midpoint is not None:
            gross = p.side * (midpoint - entry_mid) * size
            spread = (p.side * (entry_side - entry_mid) + p.side * (midpoint - price)) * size
        else:
            spread = None
        executable_gross = p.side * (price - entry_side) * size
        slippage = (self.cfg.slippage + slip) * size
        commission = self.cfg.commission_per_lot * plan.lot
        net = executable_gross - slippage - commission
        trade = dict(trade_id=len(self.trades) + 1, strategy=p.signal.strategy_id, timeframe=p.signal.timeframe,
                     regime=p.signal.regime, session="London" if p.signal.session_end else
                     session_name(p.quote.timestamp, self.cfg), direction=p.signal.direction,
                     opened=p.quote.timestamp, closed=stamp, gross=gross, net=net,
                     executable_gross=executable_gross, risk=plan.planned_loss_usd,
                     spread=spread, slippage=slippage, commission=commission,
                     mae=p.mae, mfe=p.mfe, resolution=self.resolution,
                     excursion_resolution="M1_BOUNDS" if p.used_m1 else
                     ("TICK_OBSERVED" if self.resolution == "tick" else "M1_OPEN_ONLY"))
        self.trades.append(trade)
        self.balance += net
        self._record("EXIT", reason=reason, resolution=self.resolution, ambiguous=ambiguous,
                     fallback=fallback, price=price - p.side * slip, trade_id=len(self.trades))
        self.position = None

    def _quote(self, q):
        now = q.observed_at
        if now != q.timestamp or not q.valid():
            p = self.position
            if (self.resolution == "tick" and p is not None and q.valid()
                    and p.quote.timestamp <= q.timestamp < now
                    and not self.calendar.overlaps(q.timestamp, q.timestamp + timedelta(microseconds=1), now)):
                price = q.bid if p.side == 1 else q.ask
                if p.side * (price - p.plan.sl) <= 0:
                    # The historical side price bounds the model; no receipt-time fill is known.
                    self._mark(price)
                    self._exit(price, "STOP", slip=self.cfg.slippage,
                               fallback="LATE_TICK_STOP_MODEL")
                    return
            self._record("QUOTE_IGNORED", reason="LATE_QUOTE" if now != q.timestamp else "INVALID_QUOTE")
            return
        if self.calendar.overlaps(now, now + timedelta(microseconds=1), now):
            if self.pending and now >= self.pending.entry_at:
                self._reject("MARKET_CLOSED_ENTRY")
            return
        self.opening = q
        self.valuation = (q.bid, q.ask)
        carried = self.position is not None
        if carried:
            p = self.position
            price = q.bid if p.side == 1 else q.ask
            mid = (q.bid + q.ask) / 2
            self._mark(price)
            elapsed = now - p.covered
            gap = elapsed > (self.tick_gap if self.resolution == "tick" else timedelta(0))
            scheduled = self.calendar.covers(p.covered, now, now)
            if gap and not scheduled:
                self._exit(price, "DATA_GAP", slip=self.cfg.slippage, midpoint=mid,
                           fallback="EXECUTION_COVERAGE_MISSING")
            elif p.side * (price - p.plan.sl) <= 0:
                self._exit(price, "STOP_GAP" if scheduled or self.resolution == "M1" else "STOP",
                           slip=self.cfg.slippage, midpoint=mid)
            elif p.side * (price - p.plan.tp) >= 0:
                self._exit(p.plan.tp, "TARGET", midpoint=p.plan.tp + (mid - price))
            elif now >= p.quote.timestamp + timedelta(minutes=self.cfg.max_hold_minutes):
                self._exit(price, "TIME_STOP", slip=self.cfg.slippage, midpoint=mid)
            else:
                p.covered = now
                if self.resolution == "M1":
                    p.stop_covered_until = now
        if not self.pending or now < max(self.pending.timestamp, self.pending.entry_at):
            return
        if q.timestamp < self.pending.timestamp:
            return
        if carried:
            self._reject("POSITION_RESERVED_AT_QUOTE")
            return
        horizon = MINUTE if self.resolution == "M1" else timedelta(microseconds=1)
        if self.calendar.overlaps(now, now + horizon, now):
            self._reject("MARKET_CLOSED_ENTRY")
            return
        signal = self.pending
        side = 1 if signal.direction == "LONG" else -1
        plan, reason = self.gate.plan(now, q.bid, q.ask, side, signal.feature_snapshot["atr"],
                                      self.balance, 0, market_fill=True)
        if plan is None:
            self._reject(reason)
            return
        self.position = OpenTrade(signal, q, plan, side, now)
        self._mark(q.bid if side == 1 else q.ask)
        self._record("ENTRY", price=plan.reference_price, trade_id=len(self.trades) + 1,
                     signal_timestamp=signal.timestamp.isoformat(), resolution=self.resolution,
                     strategy=signal.strategy_id, timeframe=signal.timeframe, regime=signal.regime,
                     direction=signal.direction, config_hash=signal.config_hash, plan=asdict(plan))
        self.pending = None

    def feed_minute(self, bar):
        if self.resolution != "M1":
            raise ValueError("M1 fallback requires an explicitly selected M1 stream")
        self._advance((bar.available_at, 0, bar.opens_at, 0))
        p, q = self.position, self.opening
        if not p:
            return
        timely = (q is not None and q.timestamp == bar.opens_at
                  and (q.bid, q.ask) == (bar.bid.open, bar.ask.open)
                  and p.covered == bar.opens_at)
        if (not bar.valid(1) or bar.available_at != bar.closes_at
                or self.calendar.overlaps(bar.opens_at, bar.closes_at, bar.available_at)
                or not self.calendar.contiguous(p.stop_covered_until, bar.opens_at)
                or bar.closes_at > p.quote.timestamp + timedelta(minutes=self.cfg.max_hold_minutes)):
            self._record("MINUTE_IGNORED", reason="M1_COVERAGE_UNVERIFIED", resolution="M1")
            return
        p.used_m1 = True
        series = bar.bid if p.side == 1 else bar.ask
        adverse, favorable = (series.low, series.high) if p.side == 1 else (series.high, series.low)
        stop = p.side * (adverse - p.plan.sl) <= 0
        target = p.side * (favorable - p.plan.tp) >= 0
        if not stop:
            # Advance only stop evidence until the opening quote is corroborated.
            p.stop_covered_until = bar.closes_at
        if not timely and not stop:
            self._record("MINUTE_IGNORED", reason="M1_COVERAGE_UNVERIFIED", resolution="M1")
            return
        # Whole-bar extremes bound excursions, including extrema that may follow the exit.
        self._mark(adverse)
        self._mark(favorable)
        if stop or target:
            stop_model = series.open if p.side * (series.open - p.plan.sl) < 0 else p.plan.sl
            self._exit(stop_model if stop else p.plan.tp, "STOP" if stop else "TARGET",
                       slip=self.cfg.slippage if stop else 0, ambiguous=stop and target,
                       fallback="TICK_ORDER_UNAVAILABLE" if timely else "OHLC_STOP_MODEL")
        else:
            p.covered = bar.closes_at
            self.valuation = (bar.bid.close, bar.ask.close)

    def equity(self):
        """Last accepted quote, marked to market with estimated close costs."""
        if self.position is None:
            return self.balance
        p = self.position
        bid, ask = self.valuation
        price = bid if p.side == 1 else ask
        return self.balance + p.plan.lot * (
            (p.side * (price - p.plan.reference_price) - self.cfg.slippage) * CONTRACT_SIZE
            - self.cfg.commission_per_lot
        )

    def intervals(self):
        """Exposure includes open positions up to the current observation horizon."""
        intervals = [(trade["opened"], trade["closed"]) for trade in self.trades]
        if self.position is not None:
            intervals.append((self.position.quote.timestamp, self.clock[0]))
        return intervals

    def finish(self, as_of):
        self._advance((utc(as_of), 3, utc(as_of), 0))
        if self.pending:
            self._reject("ENTRY_QUOTE_MISSING" if self.clock[0] >= self._expiry() else "INPUT_ENDED_PENDING")
        if self.position:
            signal = self.position.signal
            self._record("INCOMPLETE", reason="INPUT_ENDED_OPEN", resolution=self.resolution,
                         trade_id=len(self.trades) + 1, signal_timestamp=signal.timestamp.isoformat(),
                         direction=signal.direction)
        self.finished = True


def session_name(stamp, cfg):
    local = stamp.astimezone(ZoneInfo(cfg.session_zone)).strftime("%H:%M")
    if cfg.asian_start <= local < cfg.asian_end:
        return "Asia"
    if cfg.london_start <= local < cfg.london_end:
        return "London"
    return "Other"
