"""Pure strategy rules and deterministic regime routing."""

from dataclasses import dataclass
from typing import Callable

from .config import EXPERIMENTS


@dataclass(frozen=True)
class Proposal:
    strategy_id: str
    side: int
    reason: str


Strategy = Callable[[dict, object], Proposal | None]


def classify(values, cfg):
    atr = values.get("atr")
    if atr and values["spread"] / atr > cfg.max_spread_atr:
        return "DISLOCATED"
    if any(values.get(key) is None for key in ("h1_adx", "h1_ema_fast", "h1_ema_slow", "expansion")):
        return "UNKNOWN"
    if values["expansion"] >= cfg.expansion_ratio:
        return "VOLATILITY_EXPANSION"
    if values["h1_adx"] >= cfg.trend_adx_min and values["h1_ema_fast"] != values["h1_ema_slow"]:
        return "TRENDING"
    if values["h1_adx"] <= cfg.range_adx_max:
        return "RANGING"
    return "UNKNOWN"


def trend(v, cfg):
    if v["h1_adx"] < cfg.trend_adx_min:
        return None
    if (v["h1_ema_fast"] > v["h1_ema_slow"] and
            v["prev_close"] <= v["prev_ema_fast"] and v["close"] > v["ema_fast"]):
        return Proposal("S01", 1, "EMA_RECLAIM_LONG")
    if (v["h1_ema_fast"] < v["h1_ema_slow"] and
            v["prev_close"] >= v["prev_ema_fast"] and v["close"] < v["ema_fast"]):
        return Proposal("S01", -1, "EMA_RECLAIM_SHORT")
    return None


def mean_reversion(v, cfg):
    if v["h1_adx"] > cfg.range_adx_max or v["bb_upper"] <= v["bb_lower"]:
        return None
    if v["bb_lower"] <= v["close"] <= v["bb_upper"]:
        if v["prev_close"] < v["prev_bb_lower"]:
            return Proposal("S02", 1, "BOLLINGER_REENTRY_LONG")
        if v["prev_close"] > v["prev_bb_upper"]:
            return Proposal("S02", -1, "BOLLINGER_REENTRY_SHORT")
    return None


def volatility_breakout(v, cfg):
    if v["contraction"] > cfg.contraction_ratio:
        return None
    if v["close"] > v["donchian_high"]:
        return Proposal("S03", 1, "DONCHIAN_BREAKOUT_LONG")
    if v["close"] < v["donchian_low"]:
        return Proposal("S03", -1, "DONCHIAN_BREAKOUT_SHORT")
    return None


def session_breakout(v, cfg):
    if "asian_high" not in v:
        return None
    if v["prev_close"] <= v["asian_high"] < v["close"]:
        return Proposal("S04", 1, "ASIAN_RANGE_BREAKOUT_LONG")
    if v["prev_close"] >= v["asian_low"] > v["close"]:
        return Proposal("S04", -1, "ASIAN_RANGE_BREAKOUT_SHORT")
    return None


STRATEGIES: dict[str, Strategy] = {
    "S01": trend, "S02": mean_reversion, "S03": volatility_breakout, "S04": session_breakout,
}
ROUTES = {
    "TRENDING": ("S01",),
    "RANGING": ("S02",),
    "VOLATILITY_EXPANSION": ("S03", "S04"),
}


def arbitrate(proposals, priority):
    if len({p.side for p in proposals}) > 1:
        return None, "OPPOSING_SIGNALS"
    if not proposals:
        return None, "NO_SETUP"
    winner = min(proposals, key=lambda p: priority.index(p.strategy_id))
    return winner, "PRIORITY_SELECTED" if len(proposals) > 1 else None


def propose(strategy_id, regime, values, cfg):
    if strategy_id not in EXPERIMENTS:
        raise ValueError("unknown research strategy")
    route = ROUTES.get(regime, ()) if strategy_id == "S05" else (strategy_id,)
    if not route:
        return None, "REGIME_NOT_ROUTABLE", ()
    if route == ("S04",) and "asian_high" not in values:
        return None, "SESSION_RANGE_UNAVAILABLE", ()
    proposals = tuple(p for name in route if (p := STRATEGIES[name](values, cfg)) is not None)
    winner, reason = arbitrate(proposals, cfg.priority)
    return winner, reason, proposals
