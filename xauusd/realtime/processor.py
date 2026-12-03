"""State machine shared by ingestion and restart replay."""

from dataclasses import asdict, dataclass, field
from datetime import timedelta

from xauusd.research.config import EXPERIMENTS
from xauusd.research.market import grid_floor
from xauusd.research.risk import NewsStatus
from xauusd.research.signals import SignalEngine

from .candles import CandleBuilder
from .eligibility import SignalEligibility
from .gates import Session, VerifiedMarketCalendar, VerifiedNews
from .models import BASELINE, EXPERIMENTAL, QUALIFICATION, digest

EPSILON = timedelta(microseconds=1)
WARMUP_REASONS = {"INCOMPLETE_H1", "WARMUP_H1", "WARMUP_LTF", "MISSING_CANDLE",
                  "SCHEDULED_MARKET_REOPEN", "INVALID_OR_INCOMPLETE_CANDLE", "STALE_CANDLE",
                  "NONFINITE_FEATURE", "OUT_OF_ORDER_CANDLE", "MARKET_CLOSED_INTERVAL"}
FRAMES = ("M5", "M15")


@dataclass
class Projection:
    candles: list = field(default_factory=list)
    signals: list = field(default_factory=list)
    health: list = field(default_factory=list)
    audit: list = field(default_factory=list)


class Processor:
    def __init__(self, instrument, policy, strategy, calendar: VerifiedMarketCalendar, news: VerifiedNews):
        if strategy.hash != policy.strategy_hash:
            raise ValueError("strategy differs from the approved v1 configuration")
        self.instrument, self.policy, self.strategy = instrument, policy, strategy
        self.calendar, self.news = calendar, news
        self.manifest = {
            "journal_version": 2, "baseline": BASELINE, "strategy": asdict(strategy),
            "strategy_hash": strategy.hash,
            "policy": asdict(policy), "instrument": asdict(instrument),
            "calendar": calendar.identity(), "news": news.identity(),
        }
        self.config_hash = digest(self.manifest)
        self.builder = CandleBuilder(calendar)
        self.clock = self.pulse = self.quote = None
        self.quote_trusted = False
        self.connection = "DISCONNECTED"
        self.circuit_until = None
        self.probe_count = self.failures = self.generation = 0
        self._reset_features()

    def _reset_features(self):
        self.eligibility = {}
        self.gap_locked = set(FRAMES)
        self.warmup = dict.fromkeys(FRAMES, False)
        self.engines = {
            (tf, name): SignalEngine(self.strategy, int(tf[1:]), name, self.news,
                                     calendar=self.calendar)
            for tf in FRAMES for name in EXPERIMENTS
        }

    def _interrupt(self):
        self.generation += 1
        self._reset_features()
        self.builder.begin(self.clock)

    def _fault(self, result, reason):
        self._interrupt()
        self.quote_trusted = False
        self.failures += 1
        if self.failures >= self.policy.circuit_failure_limit:
            self.circuit_until = self.clock + timedelta(seconds=self.policy.circuit_cooldown_seconds)
            self.probe_count = 0
        result.audit.append({"code": reason, "observed_at": self.clock})

    def _good_quote(self, event):
        if self.quote is not None and event.order <= self.quote.order:
            return
        self.quote = event
        self.quote_trusted = True
        if self.circuit_until is None:
            self.failures = 0
        elif self.clock >= self.circuit_until:
            self.probe_count += 1
            if self.probe_count >= self.policy.circuit_probe_quotes:
                self.circuit_until = None
                self.failures = self.probe_count = 0

    def _fresh(self, now):
        if self.quote is None or now is None:
            return False
        age = now - self.quote.market_at
        return timedelta(0) <= age < timedelta(seconds=self.policy.max_quote_age_seconds)

    def _online(self, now):
        if self.connection != "CONNECTED" or self.pulse is None or now is None:
            return False
        return self.pulse <= now < self.pulse + timedelta(seconds=self.policy.heartbeat_timeout_seconds)

    def _session(self, now):
        return self.calendar.status(now, now + EPSILON, now) if now else Session.UNKNOWN

    def _gates(self, now):
        session = self._session(now)
        reasons = []
        if not self._online(now):
            reasons.append("CONNECTION_UNHEALTHY")
        if self.circuit_until is not None:
            reasons.append("CIRCUIT_BREAKER")
        if not self._fresh(now):
            reasons.append("MARKET_DATA_STALE")
        elif not self.quote_trusted:
            reasons.append("QUOTE_REVALIDATION_REQUIRED")
        elif session is Session.OPEN and self.calendar.status(
                self.quote.market_at, now + EPSILON, now) is not Session.OPEN:
            reasons.append("QUOTE_OUTSIDE_OPEN_SESSION")
        if session is not Session.OPEN:
            reasons.append("MARKET_CLOSED" if session is Session.CLOSED else "CALENDAR_UNKNOWN")
        news = self.news(now) if now else NewsStatus.UNKNOWN
        if news is not NewsStatus.CLEAR:
            reasons.append("NEWS_BLACKOUT" if news is NewsStatus.BLOCKED else "NEWS_UNAVAILABLE")
        if not self.instrument.stream_verified:
            reasons.append("UNVERIFIED_MARKET_STREAM")
        if not self.instrument.supports(self.strategy):
            reasons.append("INSTRUMENT_SPEC_MISMATCH")
        return reasons, session, news

    def status(self):
        now = self.clock
        reasons, session, news = self._gates(now)
        limits = {
            "quote_valid_until": self.quote.market_at + timedelta(seconds=self.policy.max_quote_age_seconds)
            if self.quote else None,
            "heartbeat_valid_until": self.pulse + timedelta(seconds=self.policy.heartbeat_timeout_seconds)
            if self.pulse else None,
            "calendar_valid_until": self.calendar.valid_until(now) if now else None,
            "news_valid_until": self.news.valid_until(now) if now else None,
        }
        valid_until = min(limits.values()) if not reasons and all(limits.values()) else None
        return {
            "experimental_status": EXPERIMENTAL, "historical_qualification": QUALIFICATION,
            "mode": "SIGNAL_ONLY", "connection": self.connection,
            "circuit": ("CLOSED" if self.circuit_until is None else
                        "OPEN" if now < self.circuit_until else "HALF_OPEN"),
            "circuit_retry_at": self.circuit_until, "generation": self.generation,
            "last_received_at": now, "last_heartbeat_at": self.pulse,
            "calendar": session.value, "news": news.value, "blocking_reasons": reasons,
            "data_valid_until": valid_until, **limits,
            "accounts": {tf: {"warmup_ready": self.warmup[tf], "missing_data_lock": tf in self.gap_locked,
                              "account_id": f"experimental-{tf}", "equity_usd": self.policy.equity(tf)}
                         for tf in FRAMES},
            "config_hash": self.config_hash, "strategy_hash": self.strategy.hash,
            "engine_baseline": BASELINE,
        }

    def market(self):
        return {"experimental_status": EXPERIMENTAL, "source": asdict(self.instrument),
                "latest_quote": asdict(self.quote) if self.quote else None,
                "signal_eligibility": {item.signal_id: item.reason for item in self.eligibility.values()}}

    def apply(self, event):
        result = Projection()
        previous = self.status()
        if self.clock is not None and event.received_at < self.clock:
            self._fault(result, "ARRIVAL_CLOCK_REGRESSION")
        else:
            self._apply_at(event, result)
        current = self.status()
        fields = ("connection", "circuit", "calendar", "news", "blocking_reasons", "accounts", "generation")
        if any(previous[key] != current[key] for key in fields):
            result.health.append(current)
        return result

    def _apply_at(self, event, result):
        before, self.clock = self.clock, event.received_at
        now = self.clock
        if event.kind in ("CONNECTING", "CONNECTED", "DISCONNECTED", "STOPPED"):
            prior_state = self.connection
            self.connection = event.kind
            self.pulse = now if event.kind == "CONNECTED" else None
            self.quote = None
            self.quote_trusted = False
            if event.kind == "DISCONNECTED":
                self._fault(result, event.reason or "TRANSPORT_DISCONNECTED")
            elif event.kind != "STOPPED" or prior_state == "CONNECTED":
                self._interrupt()
            result.audit.append({"code": event.kind, "observed_at": now})
            return
        if event.kind == "FAULT":
            self._fault(result, event.reason or "ADAPTER_FAULT")
            return
        if self.connection != "CONNECTED":
            result.audit.append({"code": "EVENT_WHILE_DISCONNECTED", "observed_at": now})
            return
        if not self._online(now):
            # Only an explicit transport reconnection can restore a timed-out heartbeat.
            self.connection = "DISCONNECTED"
            self._fault(result, "HEARTBEAT_TIMEOUT")
            return
        if (self.quote is not None and not self._fresh(now)
                and self._fresh(before) and before < now
                and self.calendar.status(before, now + EPSILON, now) is Session.OPEN):
            self._fault(result, "STALE_MARKET_DATA")
        self.pulse = now
        accepted_quote = event.kind == "QUOTE" and self._accept_quote(event, result)
        for closed in self.builder.advance(now):
            if closed.gap:
                reason, start, end = closed.gap
                self.generation += 1
                self._reset_features()
                result.audit.append({"code": reason, "start": start, "end": end, "observed_at": now})
            for tf, bar in closed.candles.items():
                result.candles.append({"timeframe": tf, **asdict(bar)})
                if tf in FRAMES:
                    self._evaluate(tf, bar, result)
        if accepted_quote:
            self.builder.add(event)

    def _accept_quote(self, event, result):
        now = self.clock
        minute = grid_floor(event.market_at, 1)
        if minute < self.builder.cursor or minute < grid_floor(now, 1):
            self._fault(result, "LATE_QUOTE")
            return False
        if now - event.market_at > timedelta(seconds=self.policy.max_transport_delay_seconds):
            self._fault(result, "QUOTE_TRANSPORT_DELAY")
            return False
        session = self.calendar.status(event.market_at, event.market_at + EPSILON, now)
        if session is not Session.OPEN:
            result.audit.append({"code": "QUOTE_" + session.value, "observed_at": now})
            return False
        if self.quote is not None and event.order < self.quote.order:
            result.audit.append({"code": "OUT_OF_ORDER_QUOTE_ACCEPTED", "observed_at": now})
        self._good_quote(event)
        for eligibility in self.eligibility.values():
            eligibility.check(event, self.strategy, self.instrument.contract_size)
        return True

    def _evaluate(self, tf, bar, result):
        now = self.clock
        gates, _, _ = self._gates(now)
        following = bar.closes_at + timedelta(minutes=int(tf[1:]))
        next_session = self.calendar.status(bar.closes_at, following, now)
        if next_session is not Session.OPEN:
            gates.append("CALENDAR_UNKNOWN" if next_session is Session.UNKNOWN else "MARKET_CLOSED_ENTRY")
        if bar.available_at != bar.closes_at:
            gates.append("ENTRY_BOUNDARY_MISSED")

        for name in EXPERIMENTS:
            decision = self.engines[tf, name].on_candle(bar, equity=self.policy.equity(tf), positions=0)
            self.warmup[tf] = not WARMUP_REASONS.intersection(decision.reason_codes)
            if self.warmup[tf]:
                self.gap_locked.discard(tf)
            reasons = list(dict.fromkeys(gates + (["MISSING_DATA_LOCK"] if tf in self.gap_locked else [])
                                         + list(decision.reason_codes)))
            risk = decision.risk if not gates and tf not in self.gap_locked else None
            expiry = None
            if risk:
                valid_until = self.status()["data_valid_until"]
                if valid_until is None or valid_until <= now:
                    reasons.append("FRESHNESS_DEADLINE_UNKNOWN")
                    risk = None
                else:
                    expiry = min(now + timedelta(seconds=self.policy.signal_ttl_seconds),
                                 valid_until, decision.session_end or following)
            identity = (self.config_hash, tf, name, bar.opens_at)
            signal_id = digest(identity)
            self.eligibility.pop((tf, name), None)
            if risk:
                eligibility = SignalEligibility(
                    signal_id, now, decision.direction, risk, decision.feature_snapshot["atr"],
                )
                if (self.quote is None or self.quote.market_at != now or self.quote.received_at != now):
                    eligibility.reason = "ENTRY_QUOTE_UNAVAILABLE"
                else:
                    eligibility.check(self.quote, self.strategy, self.instrument.contract_size)
                self.eligibility[tf, name] = eligibility
            row = {
                "signal_id": signal_id, "experimental_status": EXPERIMENTAL,
                "historical_qualification": QUALIFICATION, "generation": self.generation,
                "account_id": f"experimental-{tf}", "timeframe": tf, "strategy_id": name,
                "source_strategy_id": decision.source_strategy_id, "strategy_version": decision.config_version,
                "strategy_hash": decision.config_hash, "config_hash": self.config_hash,
                "engine_baseline": BASELINE, "reason_codes": reasons,
                "direction": {"LONG": "BUY", "SHORT": "SELL"}[decision.direction] if risk else "NO_TRADE",
                "entry_reference": risk.reference_price if risk else None,
                "sl": risk.sl if risk else None, "tp": risk.tp if risk else None,
                "risk_plan": asdict(risk) if risk else None, "expires_at": expiry,
                "source": {"provider": self.instrument.provider, "symbol": self.instrument.symbol,
                           "instrument": self.instrument.instrument, "synthetic": self.instrument.synthetic},
                "candle_open_at": bar.opens_at, "market_at": bar.closes_at,
                "available_at": bar.available_at, "published_at": now,
                "quote_market_at": self.quote.market_at if self.quote else None,
                "quote_received_at": self.quote.received_at if self.quote else None,
                "data_age_seconds": (now - self.quote.market_at).total_seconds() if self.quote else None,
                "regime": decision.regime,
            }
            result.signals.append(row)
