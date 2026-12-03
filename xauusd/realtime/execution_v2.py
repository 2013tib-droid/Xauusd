"""Causal execution eligibility for the synthetic Phase 05A v2 contract."""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json
from pathlib import Path

from xauusd.research.config import EXPERIMENTS
from xauusd.research.features import FeatureEngine
from xauusd.research.market import grid_floor, spread_width
from xauusd.research.risk import NewsStatus, RiskGate, RiskPlan
from xauusd.research.strategies import classify, propose

from .candles import MINUTE, Minute
from .gates import Session
from .models import BASELINE, EXPERIMENTAL, QUALIFICATION, MarketEvent, digest, load_policy
from .processor import EPSILON, FRAMES, WARMUP_REASONS, Processor

VERSION = "2.0.0"
CONFIG = Path(__file__).resolve().parents[2] / "configs" / "phase_05a.v2.json"


@dataclass(frozen=True)
class ExecutionContract:
    execution_contract_version: str
    max_candle_publication_delay_seconds: int
    entry_window_seconds: int
    max_quote_transport_delay_seconds: int
    entry_drift_policy: str
    coverage_protocol: str

    def __post_init__(self):
        delays = (self.max_candle_publication_delay_seconds, self.entry_window_seconds,
                  self.max_quote_transport_delay_seconds)
        if (self.execution_contract_version != VERSION
                or any(type(delay) is not int or delay != 5 for delay in delays)
                or self.entry_drift_policy != "EXACT_EXECUTABLE_SIDE"
                or self.coverage_protocol != "SYNTHETIC_HEARTBEAT_WATERMARK_V2"):
            raise ValueError("unsupported execution v2 contract")


def load_contract(path=CONFIG):
    return ExecutionContract(**json.loads(Path(path).read_text(encoding="utf-8")))


@dataclass
class Entry:
    signal_id: str
    direction: int
    publication_order: int
    published_at: datetime
    expires_at: datetime
    reference_price: float
    atr: float
    gate_recheck_at: datetime | None
    first_quote: MarketEvent | None = None
    first_quote_order: int | None = None
    plan: RiskPlan | None = None
    reason: str | None = None

    def view(self):
        return {
            "reason": self.reason,
            "candidate_entry_plan": asdict(self.plan) if self.plan else None,
            "first_quote": asdict(self.first_quote) if self.first_quote else None,
            "first_quote_order": self.first_quote_order,
            "gate_recheck_at": self.gate_recheck_at,
        }


class ProcessorV2(Processor):
    """One implementation for online ingestion, offline event replay and journal recovery."""

    def __init__(self, instrument, policy, strategy, calendar, news, *, contract=None):
        if not instrument.synthetic:
            raise ValueError("execution v2 requires a synthetic source")
        if policy != load_policy():
            raise ValueError("execution v2 requires the approved Phase 05A risk and health policy")
        self.contract = contract if contract is not None else load_contract()
        self.event_order = 0
        self.entries = {}
        self.next_minute = None
        super().__init__(instrument, policy, strategy, calendar, news)
        self.manifest.update(journal_version=3, execution_contract=asdict(self.contract),
                             execution_contract_version=VERSION)
        self.config_hash = digest(self.manifest)
        self.risk = RiskGate(strategy, news)
        self.experiment_ids = {(tf, name): digest((VERSION, self.config_hash, tf, name))
                               for tf in FRAMES for name in EXPERIMENTS}

    def _reset_features(self):
        self.gap_locked = set(FRAMES)
        self.warmup = dict.fromkeys(FRAMES, False)
        self.features = {tf: FeatureEngine(self.strategy, int(tf[1:]), self.calendar) for tf in FRAMES}

    def _interrupt(self):
        self.next_minute = None
        super()._interrupt()

    def _record(self, result, code, key, entry):
        result.audit.append({
            "code": code, "observed_at": self.clock, "signal_id": entry.signal_id,
            "experiment_id": self.experiment_ids[key], **entry.view(),
        })

    def _invalidate(self, result, code, key, entry):
        if entry.reason is None:
            entry.reason = code
            self._record(result, code, key, entry)

    def _invalidate_all(self, result, code):
        for key, entry in self.entries.items():
            self._invalidate(result, code, key, entry)

    def _fault(self, result, reason):
        self._invalidate_all(result, reason)
        super()._fault(result, reason)

    def status(self):
        return {**super().status(), "execution_contract_version": VERSION,
                "dashboard_scope": "SYNTHETIC_ONLY", "live_broker_signal_readiness": "BLOCKED",
                "live_broker_connectivity": "NOT_VERIFIED"}

    def market(self):
        return {
            "experimental_status": EXPERIMENTAL, "source": asdict(self.instrument),
            "latest_quote": asdict(self.quote) if self.quote else None,
            "config_hash": self.config_hash, "execution_contract_version": VERSION,
            "entries": {entry.signal_id: entry.view() for entry in self.entries.values()},
        }

    def apply(self, event):
        self.event_order += 1
        result = super().apply(event)
        for record in result.audit:
            record.update(config_hash=self.config_hash, execution_contract_version=VERSION,
                          event_order=self.event_order)
        return result

    def _check_entry_clocks(self, result):
        for key, entry in self.entries.items():
            if self.clock >= entry.expires_at:
                reason = "ENTRY_WINDOW_EXPIRED" if entry.plan else "ENTRY_QUOTE_MISSING"
                self._invalidate(result, reason, key, entry)
            elif entry.gate_recheck_at is not None and self.clock >= entry.gate_recheck_at:
                reasons, _ = self._context(self.clock)
                self._invalidate(result, reasons[0] if reasons else "GATE_RECHECK_REQUIRED", key, entry)

    def _apply_at(self, event, result):
        before, self.clock = self.clock, event.received_at
        now = self.clock
        self._check_entry_clocks(result)
        if event.kind in ("CONNECTING", "CONNECTED", "DISCONNECTED", "STOPPED", "FAULT"):
            if event.kind in ("CONNECTING", "CONNECTED", "STOPPED"):
                self._invalidate_all(result, "CONNECTION_UNHEALTHY")
            super()._apply_at(event, result)
            return
        if self.connection != "CONNECTED":
            result.audit.append({"code": "EVENT_WHILE_DISCONNECTED", "observed_at": now})
            return
        if not self._online(now):
            self.connection = "DISCONNECTED"
            self._fault(result, "HEARTBEAT_TIMEOUT")
            return
        if (self.quote is not None and not self._fresh(now) and self._fresh(before)
                and before < now and self.calendar.status(before, now + EPSILON, now) is Session.OPEN):
            self._fault(result, "STALE_MARKET_DATA")
        self.pulse = now
        if event.kind == "HEARTBEAT":
            self._seal(result)
        else:
            self._observe_quote(event, result)

    def _seal(self, result):
        target = grid_floor(self.clock, 1)
        cursor = self.builder.cursor
        if self.next_minute and target > cursor + MINUTE:
            self._fault(result, "MISSING_HEARTBEAT_WATERMARK")
            return
        for closed in self.builder.advance(self.clock):
            if closed.gap:
                reason, start, end = closed.gap
                self._invalidate_all(result, reason)
                self.generation += 1
                self._reset_features()
                result.audit.append({"code": reason, "start": start, "end": end, "observed_at": self.clock})
            for tf, bar in closed.candles.items():
                result.candles.append({"timeframe": tf, **asdict(bar)})
                if tf in FRAMES:
                    self._publish(tf, bar, result)
        if self.next_minute and target > cursor:
            self.builder.minute, self.next_minute = self.next_minute, None

    def _context(self, now):
        """Publication requires verified context but does not need an entry quote."""
        reasons, session, news = self._gates(now)
        quote_only = {"MARKET_DATA_STALE", "QUOTE_REVALIDATION_REQUIRED", "QUOTE_OUTSIDE_OPEN_SESSION"}
        reasons = [reason for reason in reasons if reason not in quote_only]
        cutoff = None
        if session is Session.OPEN and news is NewsStatus.CLEAR:
            calendar_until, news_until = self.calendar.valid_until(now), self.news.valid_until(now)
            if calendar_until and news_until and min(calendar_until, news_until) > now:
                cutoff = min(calendar_until, news_until)
            else:
                reasons.append("GATE_COVERAGE_UNAVAILABLE")
        return reasons, cutoff

    def _publish(self, tf, bar, result):
        now = self.clock
        gates, cutoff = self._context(now)
        following = bar.closes_at + timedelta(minutes=int(tf[1:]))
        session = self.calendar.status(bar.closes_at, following, now)
        if session is not Session.OPEN:
            gates.append("CALENDAR_UNKNOWN" if session is Session.UNKNOWN else "MARKET_CLOSED_ENTRY")
        entry_deadline = bar.closes_at + timedelta(seconds=self.contract.entry_window_seconds)
        delay = bar.available_at - bar.closes_at
        if delay > timedelta(seconds=self.contract.max_candle_publication_delay_seconds):
            gates.append("CANDLE_PUBLICATION_DELAY")
        elif now >= entry_deadline:
            gates.append("ENTRY_DEADLINE_ELAPSED")

        frame = self.features[tf].update(bar)
        regime = classify(frame.values, self.strategy)
        self.warmup[tf] = not WARMUP_REASONS.intersection(frame.reasons)
        if self.warmup[tf]:
            self.gap_locked.discard(tf)
        if tf in self.gap_locked:
            gates.append("MISSING_DATA_LOCK")

        for name in EXPERIMENTS:
            key = tf, name
            prior = self.entries.pop(key, None)
            if prior:
                self._invalidate(result, "SUPERSEDED", key, prior)
            reasons = list(frame.reasons)
            if regime == "DISLOCATED":
                reasons.append("SPREAD_ATR_LIMIT")
            winner = None
            if not reasons:
                winner, reason, _ = propose(name, regime, frame.values, self.strategy)
                if reason:
                    reasons.append(reason)

            experiment_id = self.experiment_ids[key]
            signal_id = digest((VERSION, self.config_hash, experiment_id, bar.opens_at))
            expires_at = publication_reason = close_reference = None
            if winner:
                reasons.append(winner.reason)
                expires_at = (min(entry_deadline, frame.london_end)
                              if winner.strategy_id == "S04" and frame.london_end else entry_deadline)
                if now >= expires_at and not gates:
                    reasons.append("SESSION_EXPIRED")
                close_reference = bar.ask.close if winner.side == 1 else bar.bid.close
                publication_reason = gates[0] if gates else "SESSION_EXPIRED" if now >= expires_at else None
                entry = Entry(signal_id, winner.side, self.event_order, now, expires_at, close_reference,
                              frame.values["atr"], cutoff, reason=publication_reason)
                self.entries[key] = entry
                self._record(result, publication_reason or "ENTRY_PENDING", key, entry)
            result.signals.append({
                "signal_id": signal_id, "experimental_status": EXPERIMENTAL,
                "historical_qualification": QUALIFICATION, "generation": self.generation,
                "account_id": f"experimental-{tf}", "timeframe": tf, "strategy_id": name,
                "source_strategy_id": winner.strategy_id if winner else None,
                "strategy_version": self.strategy.version, "strategy_hash": self.strategy.hash,
                "engine_baseline": BASELINE, "execution_contract_version": VERSION,
                "config_hash": self.config_hash, "experiment_id": experiment_id,
                "reason_codes": list(dict.fromkeys(reasons + gates)), "regime": regime,
                "published_direction": ("BUY" if winner.side == 1 else "SELL") if winner else "NO_TRADE",
                "publication_invalidation_reason": publication_reason,
                "close_side_reference": close_reference,
                "candle_open_at": bar.opens_at, "candle_closed_at": bar.closes_at,
                "candle_available_at": bar.available_at, "published_at": now,
                "publication_event_order": self.event_order, "publication_delay_us": delay // EPSILON,
                "entry_deadline": entry_deadline, "expires_at": expires_at,
                "source": {"provider": self.instrument.provider, "symbol": self.instrument.symbol,
                           "instrument": self.instrument.instrument, "synthetic": self.instrument.synthetic},
            })

    def _observe_quote(self, event, result):
        now = self.clock
        minute = grid_floor(event.market_at, 1)
        cursor = self.builder.cursor
        if now - event.market_at > timedelta(seconds=self.contract.max_quote_transport_delay_seconds):
            self._fault(result, "QUOTE_TRANSPORT_DELAY")
            return
        if minute < cursor:
            self._fault(result, "QUOTE_AFTER_SEAL")
            return
        if minute > cursor + MINUTE:
            self._fault(result, "MISSING_HEARTBEAT_WATERMARK")
            return
        if not self.instrument.stream_verified:
            self._invalidate_all(result, "UNVERIFIED_MARKET_STREAM")
        session = self.calendar.status(event.market_at, now + EPSILON, now)
        if session is not Session.OPEN:
            self._invalidate_all(result, "CALENDAR_UNKNOWN" if session is Session.UNKNOWN else "QUOTE_OUTSIDE_OPEN_SESSION")
            result.audit.append({"code": "QUOTE_" + session.value, "observed_at": now})
            return
        ordered = self.quote is None or event.order > self.quote.order
        if ordered:
            self._good_quote(event)
        for key, entry in self.entries.items():
            if (entry.reason is None and self.event_order > entry.publication_order
                    and event.market_at >= entry.published_at):
                self._check_quote(event, ordered, key, entry, result)
        if minute == cursor:
            self.builder.add(event)
        else:
            if self.next_minute is None:
                self.next_minute = Minute()
            self.next_minute.add(event)

    def _check_quote(self, quote, ordered, key, entry, result):
        now = self.clock
        if entry.first_quote is None:
            entry.first_quote, entry.first_quote_order = quote, self.event_order
        buy = entry.direction == 1
        price = quote.ask if buy else quote.bid
        gates, _, _ = self._gates(now)
        tf, _ = key
        reason = gates[0] if gates else None
        if reason is None:
            if tf in self.gap_locked or not self.warmup[tf]:
                reason = "MISSING_DATA_LOCK"
            elif not ordered:
                reason = "QUOTE_OUT_OF_ORDER"
            elif spread_width(quote.bid, quote.ask) / entry.atr > self.strategy.max_spread_atr:
                reason = "SPREAD_ATR_LIMIT"
            elif price != entry.reference_price:
                reason = "ENTRY_PRICE_DRIFT"
        if reason is None and entry.plan is None:
            entry.plan, reason = self.risk.plan(
                now, quote.bid, quote.ask, entry.direction, entry.atr, self.policy.equity(tf), 0,
            )
            if entry.plan is not None:
                self._record(result, "ENTRY_VALIDATED", key, entry)
        if reason:
            self._invalidate(result, reason, key, entry)
