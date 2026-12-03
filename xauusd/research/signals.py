"""Structured decisions without execution side effects."""

from dataclasses import asdict, dataclass
from datetime import datetime

from .config import EXPERIMENTS
from .features import FeatureEngine
from .risk import RiskGate, RiskPlan
from .strategies import Proposal, classify, propose


@dataclass(frozen=True)
class Signal:
    timestamp: datetime
    strategy_id: str
    timeframe: str
    regime: str
    feature_snapshot: dict
    reason_codes: tuple[str, ...]
    candidates: tuple[Proposal, ...]
    source_strategy_id: str | None
    direction: str
    score: int | None
    sl: float | None
    tp: float | None
    risk: RiskPlan | None
    config_version: str
    config_hash: str
    entry_at: datetime | None
    session_end: datetime | None
    schema_version: str = "1.0.0"

    def as_json(self):
        result = asdict(self)
        result["reason_codes"] = list(self.reason_codes)
        result["candidates"] = [asdict(candidate) for candidate in self.candidates]
        for key in ("timestamp", "entry_at", "session_end"):
            stamp = result[key]
            result[key] = stamp.isoformat() if stamp is not None else None
        return result


class SignalEngine:
    def __init__(self, cfg, timeframe, strategy_id, news=None):
        if strategy_id not in EXPERIMENTS:
            raise ValueError("unknown research strategy")
        self.cfg = cfg
        self.config_hash = cfg.hash
        self.features = FeatureEngine(cfg, timeframe)
        self.strategy_id = strategy_id
        self.risk = RiskGate(cfg, news)

    def on_candle(self, bar, *, equity, positions):
        frame = self.features.update(bar)
        regime = classify(frame.values, self.cfg)
        reasons = list(frame.reasons)
        candidates = ()
        winner = plan = None
        if regime == "DISLOCATED":
            reasons.append("SPREAD_ATR_LIMIT")
        if not reasons:
            winner, reason, candidates = propose(self.strategy_id, regime, frame.values, self.cfg)
            if reason:
                reasons.append(reason)
        if winner:
            reasons.append(winner.reason)
            if bar.available_at != bar.closes_at:
                reasons.append("ENTRY_BOUNDARY_MISSED")
            else:
                plan, reason = self.risk.plan(
                    bar.available_at, bar.bid.close, bar.ask.close, winner.side,
                    frame.values["atr"], equity, positions,
                )
                if reason:
                    reasons.append(reason)

        return Signal(
            timestamp=bar.available_at, strategy_id=self.strategy_id,
            timeframe=f"M{self.features.timeframe}", regime=regime,
            feature_snapshot=frame.values, reason_codes=tuple(reasons), candidates=candidates,
            source_strategy_id=winner.strategy_id if winner else None,
            direction=("LONG" if winner.side == 1 else "SHORT") if plan else "NO_TRADE",
            score=1 if plan else None, sl=plan.sl if plan else None, tp=plan.tp if plan else None,
            risk=plan, config_version=self.cfg.version, config_hash=self.config_hash,
            entry_at=bar.closes_at if plan else None,
            session_end=frame.london_end if winner and winner.strategy_id == "S04" else None,
        )
