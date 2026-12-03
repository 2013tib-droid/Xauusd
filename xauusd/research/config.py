"""Versioned research hypotheses and reproducible configuration hashes."""

from dataclasses import asdict, dataclass
from datetime import time
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "configs/phase_03b.v1.json"
STANDALONE = ("S01", "S02", "S03", "S04")
EXPERIMENTS = STANDALONE + ("S05",)
TIMEFRAMES = (5, 15)


def canonical_json(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def positive_number(value):
    try:
        return type(value) in (int, float) and isfinite(value) and value > 0
    except OverflowError:
        return False


@dataclass(frozen=True)
class Config:
    version: str
    ema_fast: int
    ema_slow: int
    adx_period: int
    atr_period: int
    bollinger_period: int
    bollinger_multiplier: float
    donchian_period: int
    volatility_lookback: int
    contraction_ratio: float
    expansion_ratio: float
    trend_adx_min: float
    range_adx_max: float
    session_zone: str
    asian_start: str
    asian_end: str
    london_start: str
    london_end: str
    stop_atr: float
    reward_multiple: float
    max_hold_minutes: int
    max_spread_atr: float
    risk_pct: float
    max_positions: int
    max_candle_delay_seconds: int
    min_lot: float
    lot_step: float
    max_lot: float
    commission_per_lot: float
    slippage: float
    priority: tuple[str, ...]

    def __post_init__(self):
        if self.version != "1.0.0":
            raise ValueError("unsupported config version")
        periods = (self.ema_fast, self.ema_slow, self.adx_period, self.atr_period,
                   self.bollinger_period, self.donchian_period, self.volatility_lookback)
        if any(type(n) is not int or n < 2 for n in periods) or self.ema_fast >= self.ema_slow:
            raise ValueError("invalid indicator periods")
        positives = (self.bollinger_multiplier, self.stop_atr, self.reward_multiple,
                     self.max_spread_atr, self.risk_pct, self.lot_step, self.min_lot,
                     self.max_lot, self.contraction_ratio, self.expansion_ratio,
                     self.range_adx_max, self.trend_adx_min)
        if any(not positive_number(n) for n in positives):
            raise ValueError("thresholds and lot bounds must be finite and positive")
        if not (self.contraction_ratio < 1 < self.expansion_ratio
                and self.range_adx_max < self.trend_adx_min <= 100 and self.risk_pct <= 100):
            raise ValueError("invalid regime thresholds or risk")
        if type(self.max_hold_minutes) is not int or self.max_hold_minutes <= 0:
            raise ValueError("hold must be a positive number of minutes")
        if any(self.max_hold_minutes % tf for tf in TIMEFRAMES):
            raise ValueError("hold must align to M5 and M15 quote boundaries")
        if type(self.max_positions) is not int or self.max_positions < 1:
            raise ValueError("invalid position limit")
        if type(self.max_candle_delay_seconds) is not int or not 0 <= self.max_candle_delay_seconds < 300:
            raise ValueError("invalid availability delay")
        if self.min_lot > self.max_lot or any(
            not isfinite(n / self.lot_step) or abs(round(n / self.lot_step) - n / self.lot_step) > 1e-8
            for n in (self.min_lot, self.max_lot)
        ):
            raise ValueError("lot limits must be ordered multiples of lot_step")
        if any(n != 0 and not positive_number(n) or type(n) not in (int, float)
               for n in (self.commission_per_lot, self.slippage)):
            raise ValueError("costs must be finite and nonnegative")
        ZoneInfo(self.session_zone)
        windows = self.session_clocks()
        if not windows[0] < windows[1] <= windows[2] < windows[3]:
            raise ValueError("sessions must be ordered within a single civil day")
        if any(t.minute % 15 or t.second or t.microsecond or t.tzinfo for t in windows):
            raise ValueError("session boundaries must be local quarter hours")
        object.__setattr__(self, "priority", tuple(self.priority))
        if sorted(self.priority) != list(STANDALONE):
            raise ValueError("priority must list each standalone strategy once")

    def session_clocks(self):
        return tuple(time.fromisoformat(v) for v in
                     (self.asian_start, self.asian_end, self.london_start, self.london_end))

    @property
    def hash(self):
        return sha256(canonical_json(asdict(self)).encode()).hexdigest()


def load_config(path=DEFAULT_PATH):
    return Config(**json.loads(Path(path).read_text()))
