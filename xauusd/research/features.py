"""Causal features from complete bid candles and exact H1 partitions."""

from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import fsum, isfinite
from statistics import pstdev
from zoneinfo import ZoneInfo

from .calendar import MarketCalendar
from .config import TIMEFRAMES
from .market import OHLC, UTC, grid_floor, spread_width


class Wilder:
    def __init__(self, period):
        self.period = period
        self.seed = []
        self.value = None

    def update(self, value):
        if self.value is not None:
            self.value += (value - self.value) / self.period
        else:
            self.seed.append(value)
            if len(self.seed) == self.period:
                self.value = fsum(self.seed) / self.period
                self.seed.clear()
        return self.value


class Indicators:
    def __init__(self, cfg):
        self.cfg = cfg
        self.count = 0
        self.previous = None
        self.fast = self.slow = None
        self.atr = Wilder(cfg.atr_period)
        self.adx_tr = Wilder(cfg.adx_period)
        self.plus = Wilder(cfg.adx_period)
        self.minus = Wilder(cfg.adx_period)
        self.adx = Wilder(cfg.adx_period)

    def update(self, bid):
        cfg = self.cfg
        self.count += 1
        if self.previous is None:
            self.fast = self.slow = bid.close
        else:
            self.fast += (bid.close - self.fast) * (2 / (cfg.ema_fast + 1))
            self.slow += (bid.close - self.slow) * (2 / (cfg.ema_slow + 1))

        tr = bid.high - bid.low
        if self.previous is not None:
            tr = max(tr, abs(bid.high - self.previous.close), abs(bid.low - self.previous.close))
            up, down = bid.high - self.previous.high, self.previous.low - bid.low
            plus = self.plus.update(up if up > max(0, down) else 0.0)
            minus = self.minus.update(down if down > max(0, up) else 0.0)
            smoothed_tr = self.adx_tr.update(tr)
            if smoothed_tr is not None:
                plus_di = 100 * (plus / smoothed_tr) if smoothed_tr else 0
                minus_di = 100 * (minus / smoothed_tr) if smoothed_tr else 0
                total = plus_di + minus_di
                self.adx.update(100 * abs(plus_di - minus_di) / total if total else 0)
        self.previous = bid
        return {
            "ema_fast": self.fast if self.count >= cfg.ema_fast else None,
            "ema_slow": self.slow if self.count >= cfg.ema_slow else None,
            "atr": self.atr.update(tr),
            "adx": self.adx.value,
        }


def session_bounds(stamp, cfg):
    zone = ZoneInfo(cfg.session_zone)
    day = stamp.astimezone(zone).date()
    bounds = []
    for clock in cfg.session_clocks():
        wall = datetime.combine(day, clock)
        choices = {
            wall.replace(tzinfo=zone, fold=fold).astimezone(UTC)
            for fold in (0, 1)
        }
        valid = [t for t in choices if t.astimezone(zone).replace(tzinfo=None) == wall]
        if len(valid) != 1:
            return None
        bounds.append(valid[0])
    return tuple(bounds)


@dataclass(frozen=True)
class FeatureFrame:
    values: dict
    reasons: tuple[str, ...]
    london_end: datetime | None


class FeatureEngine:
    def __init__(self, config, timeframe, calendar=None):
        if type(timeframe) is not int or timeframe not in TIMEFRAMES:
            raise ValueError("timeframe must be M5 or M15")
        self.cfg = config
        self.calendar = calendar if calendar is not None else MarketCalendar()
        self.timeframe = timeframe
        self.step = timedelta(minutes=timeframe)
        self.last_event = None
        self.last_bar = None
        self._reset()

    def _reset(self):
        cfg = self.cfg
        self.ltf, self.htf = Indicators(cfg), Indicators(cfg)
        self.closes = deque(maxlen=cfg.bollinger_period)
        self.channel = deque(maxlen=cfg.donchian_period)
        self.atr_history = deque(maxlen=cfg.volatility_lookback + 1)
        self.session_bars = deque(maxlen=timedelta(hours=48) // self.step)
        self.hour = []
        self.hour_values = {}
        self.hour_closes_at = None
        self.previous = {}

    def _hourly(self, bar):
        hour_open = grid_floor(bar.opens_at, 60)
        if bar.opens_at == hour_open:
            self.hour = []
        self.hour.append(bar.bid)
        if bar.closes_at.minute != 0:
            return
        if len(self.hour) == 60 // self.timeframe:
            values = self.hour
            self.hour_values = self.htf.update(OHLC(
                values[0].open, max(v.high for v in values),
                min(v.low for v in values), values[-1].close,
            ))
            self.hour_closes_at = bar.closes_at
        self.hour = []

    def _session(self, bar, values):
        bounds = session_bounds(bar.opens_at, self.cfg)
        if bounds is None:
            return None
        start, end, london_start, london_end = bounds
        if not london_start <= bar.opens_at or bar.available_at >= london_end:
            return None
        asian = [b.bid for b in self.session_bars if start <= b.opens_at < end]
        if len(asian) != (end - start) // self.step:
            return None
        values["asian_high"] = max(b.high for b in asian)
        values["asian_low"] = min(b.low for b in asian)
        values["asian_closed_at"] = end.isoformat()
        return london_end

    def update(self, bar):
        """Consume one close event, in availability order. No revisions are accepted."""
        reasons = []
        values = {"candle_closed_at": bar.closes_at.isoformat()}
        if self.last_event is not None and bar.available_at < self.last_event:
            raise ValueError("availability clock moved backwards")
        self.last_event = bar.available_at
        if not bar.valid_interval(self.timeframe):
            return FeatureFrame(values, ("INVALID_OR_INCOMPLETE_CANDLE",), None)
        if self.calendar.overlaps(bar.opens_at, bar.closes_at, bar.available_at):
            return FeatureFrame(values, ("MARKET_CLOSED_INTERVAL",), None)
        if self.last_bar is not None and bar.opens_at <= self.last_bar:
            return FeatureFrame(values, ("OUT_OF_ORDER_CANDLE",), None)
        if self.last_bar is not None and bar.opens_at != self.last_bar + self.step:
            if self.calendar.covers(self.last_bar + self.step, bar.opens_at, bar.available_at):
                # Keep earned warmup across scheduled closures. A partial H1,
                # a prior-session range and close-to-close triggers cannot cross.
                self.hour.clear()
                self.hour_closes_at = None
                self.previous.clear()
                self.session_bars.clear()
                reasons.append("SCHEDULED_MARKET_REOPEN")
            else:
                self._reset()
                reasons.append("MISSING_CANDLE")
        self.last_bar = bar.opens_at

        if not bar.valid(self.timeframe):
            self._reset()
            return FeatureFrame(values, ("INVALID_OR_INCOMPLETE_CANDLE",), None)
        if bar.available_at - bar.closes_at > timedelta(seconds=self.cfg.max_candle_delay_seconds):
            self._reset()
            return FeatureFrame(values, ("STALE_CANDLE",), None)

        try:
            frame = self._calculate(bar, values.copy(), reasons)
            if all(isfinite(value) for value in frame.values.values() if isinstance(value, (int, float))):
                return frame
        except OverflowError:
            pass
        self._reset()
        return FeatureFrame(values, ("NONFINITE_FEATURE",), None)

    def _calculate(self, bar, values, reasons):
        cfg = self.cfg
        values.update(self.ltf.update(bar.bid))
        self._hourly(bar)
        hour_ready = self.hour_closes_at == grid_floor(bar.closes_at, 60)
        values.update({f"h1_{key}": self.hour_values.get(key) if hour_ready else None
                       for key in ("ema_fast", "ema_slow", "adx")})
        values["h1_closed_at"] = self.hour_closes_at.isoformat() if hour_ready and self.hour_closes_at else None
        values["close"] = bar.bid.close
        values["spread"] = spread_width(bar.bid.close, bar.ask.close)
        self.closes.append(bar.bid.close)
        if len(self.closes) == cfg.bollinger_period:
            mean = fsum(self.closes) / len(self.closes)
            width = cfg.bollinger_multiplier * pstdev(self.closes)
            values.update(bb_upper=mean + width, bb_lower=mean - width)
        if len(self.channel) == cfg.donchian_period:
            values.update(donchian_high=max(b.high for b in self.channel),
                          donchian_low=min(b.low for b in self.channel))
        self.channel.append(bar.bid)

        current_atr = values["atr"]
        if len(self.atr_history) == self.atr_history.maxlen:
            prior = self.atr_history[-1]
            baseline = fsum(list(self.atr_history)[:-1]) / cfg.volatility_lookback
            if baseline > 0 and prior > 0:
                values.update(contraction=prior / baseline, expansion=current_atr / prior)
        if current_atr is not None:
            self.atr_history.append(current_atr)
        for key in ("close", "ema_fast", "bb_upper", "bb_lower"):
            values[f"prev_{key}"] = self.previous.get(key)
        self.previous = values.copy()
        self.session_bars.append(bar)
        london_end = self._session(bar, values)

        if not hour_ready:
            reasons.append("INCOMPLETE_H1")
        elif any(values[key] is None for key in ("h1_ema_fast", "h1_ema_slow", "h1_adx")):
            reasons.append("WARMUP_H1")
        if (not current_atr or any(values.get(key) is None for key in
                                  ("ema_slow", "adx", "prev_ema_fast", "prev_bb_lower",
                                   "donchian_high", "contraction"))):
            reasons.append("WARMUP_LTF")
        return FeatureFrame(values, tuple(reasons), london_end)
