"""Read-only dashboard contract for execution v2 journals."""

from datetime import datetime
import json
from typing import Generic, Literal, TypeVar

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import ResponseValidationError
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, FiniteFloat

from xauusd.research.market import UTC, utc

from .api import (CandleView, Cursor, ExperimentalView, Frame, Health, InstrumentSpec, Market, Page,
                  PageLimit, Qualification, QuoteView, RiskView, SignalFrame, SnapshotId,
                  Source, Strategy, System, check_page_query, current_health,
                  get_view_context, page_rows)
from .execution_v2 import EPSILON, VERSION
from .models import MarketEvent
from .storage import ReconciliationError, snapshot


class Identity(BaseModel):
    execution_contract_version: Literal["2.0.0"]
    config_hash: str


Payload = TypeVar("Payload")


class V2Page(Page[Payload], Identity, Generic[Payload]):
    pass


class V2Health(Health):
    execution_contract_version: Literal["2.0.0"]
    config_hash: str | None


class V2System(System, Identity):
    dashboard_scope: Literal["SYNTHETIC_ONLY"]
    live_broker_signal_readiness: Literal["BLOCKED"]
    live_broker_connectivity: Literal["NOT_VERIFIED"]


class EntryView(BaseModel):
    reason: str | None
    candidate_entry_plan: RiskView | None
    first_quote: QuoteView | None
    first_quote_order: int | None
    gate_recheck_at: AwareDatetime | None


class MarketState(Identity, ExperimentalView):
    source: InstrumentSpec
    latest_quote: QuoteView | None
    entries: dict[str, EntryView]


class V2Market(Market, Identity):
    pass


class SignalHistory(Identity, ExperimentalView):
    historical_qualification: Qualification
    signal_id: str
    experiment_id: str
    account_id: str
    generation: int
    timeframe: SignalFrame
    strategy_id: Strategy
    source_strategy_id: Strategy | None
    strategy_version: str
    strategy_hash: str
    engine_baseline: str
    reason_codes: list[str]
    regime: str
    published_direction: Literal["BUY", "SELL", "NO_TRADE"]
    publication_invalidation_reason: str | None
    close_side_reference: FiniteFloat | None
    candle_open_at: AwareDatetime
    candle_closed_at: AwareDatetime
    candle_available_at: AwareDatetime
    published_at: AwareDatetime
    publication_event_order: int
    publication_delay_us: int
    entry_deadline: AwareDatetime
    expires_at: AwareDatetime | None
    source: Source


class ExecutableReference(BaseModel):
    price: FiniteFloat
    market_at: AwareDatetime
    received_at: AwareDatetime
    event_order: int
    transport_delay_us: int


class SignalLatest(SignalHistory):
    current_eligibility: Literal["NO_SIGNAL", "INVALIDATED", "EXPIRED", "PENDING", "ELIGIBLE"]
    candidate_entry_plan: RiskView | None
    validated_executable_reference: ExecutableReference | None
    remaining_entry_window_us: int
    invalidation_reason: str | None


def eligibility(row, entry, status, now, is_latest):
    if row.published_direction == "NO_TRADE":
        return "NO_SIGNAL", None
    if not is_latest:
        return "INVALIDATED", "SUPERSEDED"
    reason = row.publication_invalidation_reason or (entry.reason if entry else None)
    if reason:
        state = "EXPIRED" if reason in ("ENTRY_WINDOW_EXPIRED", "ENTRY_QUOTE_MISSING") else "INVALIDATED"
        return state, reason
    if entry is None or row.expires_at is None:
        return "INVALIDATED", "ELIGIBILITY_UNAVAILABLE"
    if now < row.published_at or "OBSERVATION_CLOCK_BEHIND" in status["blocking_reasons"]:
        return "INVALIDATED", "OBSERVATION_CLOCK_BEHIND"
    if now >= row.expires_at:
        return "EXPIRED", "ENTRY_WINDOW_EXPIRED" if entry.candidate_entry_plan else "ENTRY_QUOTE_MISSING"
    if row.generation != status["generation"]:
        return "INVALIDATED", "GENERATION_CHANGED"
    if entry.gate_recheck_at is None or now >= entry.gate_recheck_at:
        return "INVALIDATED", "GATE_RECHECK_REQUIRED"
    account = status["accounts"][row.timeframe]
    if not status["ok"] or account["missing_data_lock"] or not account["warmup_ready"]:
        return "INVALIDATED", "DATA_UNAVAILABLE"
    return ("ELIGIBLE" if entry.candidate_entry_plan else "PENDING"), None


def verify_committed_entry(connection, row, raw_entry, checkpoint_offset):
    """Match an eligibility projection against the latest committed entry transition."""
    committed = connection.execute(
        """SELECT a.event_id, a.payload, m.event_key, m.fingerprint, m.payload
           FROM audit_logs a JOIN market_events m ON m.id = a.event_id
           WHERE json_extract(a.payload, '$.signal_id') = ?
           ORDER BY a.id DESC LIMIT 1""", (row.signal_id,),
    ).fetchone()
    if committed is None:
        raise ReconciliationError("entry transition is missing")
    event_id, payload, key, fingerprint, event_payload = committed
    transition = json.loads(payload)
    try:
        event = MarketEvent.from_payload(json.loads(event_payload))
    except (TypeError, ValueError, KeyError):
        raise ReconciliationError("entry event is invalid") from None
    if (event_id > checkpoint_offset or event.key != key or event.fingerprint != fingerprint
            or transition.get("experiment_id") != row.experiment_id
            or transition.get("config_hash") != row.config_hash
            or transition.get("execution_contract_version") != VERSION
            or transition.get("event_order") != event_id
            or any(transition.get(field) != value for field, value in raw_entry.items())
            or transition.get("code") not in ("ENTRY_PENDING", "ENTRY_VALIDATED")):
        raise ReconciliationError("entry projection differs from the committed transition")


def create_v2_app(database, *, clock=lambda: datetime.now(UTC), writer_timing=None):
    from .publication_v2 import released

    app = FastAPI(title="XAUUSD QuantLab Execution v2", version=VERSION, docs_url=None, redoc_url=None)

    @app.exception_handler(ResponseValidationError)
    def corrupt_projection(_request, _error):
        return JSONResponse(status_code=503, content={"detail": "realtime storage unavailable"})

    def read(connection, now):
        saved = snapshot(connection)
        if not isinstance(saved["status"], dict):
            raise ReconciliationError("invalid v2 checkpoint status")
        status = V2System.model_validate({
            **saved["status"], "processed_events": saved["event_id"], "observed_at": now, "ok": False,
        })
        market = MarketState.model_validate(saved["market"])
        checkpoint_hash, = connection.execute("SELECT config_hash FROM checkpoint").fetchone()
        if (status.config_hash != checkpoint_hash or market.config_hash != checkpoint_hash
                or set(status.accounts) != {"M5", "M15"}):
            raise ReconciliationError("invalid v2 checkpoint identity")
        return current_health({**saved, "status": status.model_dump(mode="json")}, now), market, saved

    @app.get("/health", response_model=V2Health, responses={503: {"model": V2Health}})
    def health(response: Response):
        now = utc(clock())
        try:
            with get_view_context(database) as connection:
                status, _, _ = read(connection, now)
        except HTTPException:
            status = {
                "experimental_status": "EXPERIMENTAL", "historical_qualification": "NOT_QUALIFIED",
                "execution_contract_version": VERSION, "config_hash": None, "observed_at": now,
                "ok": False, "blocking_reasons": ["STORAGE_UNAVAILABLE"],
            }
        response.status_code = 200 if status["ok"] else 503
        return status

    @app.get("/api/v2/system/status", response_model=V2System)
    def system_status():
        with get_view_context(database) as connection:
            status, _, _ = read(connection, utc(clock()))
            return status

    @app.get("/api/v2/market", response_model=V2Market)
    def market_view():
        now = utc(clock())
        with get_view_context(database) as connection:
            status, market, saved = read(connection, now)
            result = market.model_dump(exclude={"entries"})
            quote = market.latest_quote
            result.update(usable=status["ok"],
                          data_age_seconds=(now - quote.market_at).total_seconds() if quote else None)
            return result

    @app.get("/api/v2/candles", response_model=V2Page[CandleView])
    def candles(request: Request, timeframe: Frame | None = None, limit: PageLimit = 50,
                after: Cursor = 0, snapshot_id: SnapshotId = None):
        check_page_query(request, "timeframe")
        with get_view_context(database) as connection:
            status, _, _ = read(connection, utc(clock()))
            page = page_rows(connection, "candles", limit, after, snapshot_id, timeframe=timeframe)
            return {**page, "config_hash": status["config_hash"], "execution_contract_version": VERSION}

    def signal_page(request, timeframe, strategy_id, limit, after, snapshot_id, *, latest):
        check_page_query(request, "timeframe", "strategy_id")
        now = utc(clock())
        with get_view_context(database) as connection:
            status, market, saved = read(connection, now)
            page = page_rows(connection, "signals", limit, after, snapshot_id, timeframe=timeframe,
                             strategy_id=strategy_id, latest=latest)
            for payload in page["items"]:
                row = SignalHistory.model_validate(payload)
                if row.config_hash != market.config_hash:
                    raise ReconciliationError("signal belongs to a different configuration")
                if not latest:
                    continue
                current = connection.execute(
                    "SELECT signal_id FROM signals WHERE timeframe = ? AND strategy_id = ? ORDER BY id DESC LIMIT 1",
                    (row.timeframe, row.strategy_id),
                ).fetchone()
                entry = market.entries.get(row.signal_id)
                is_latest = current is not None and current[0] == row.signal_id
                state, reason = eligibility(row, entry, status, now, is_latest)
                plan = entry.candidate_entry_plan if entry else None
                reference = None
                remaining = 0
                if state in ("ELIGIBLE", "PENDING"):
                    verify_committed_entry(connection, row, saved["market"]["entries"][row.signal_id],
                                           saved["event_id"])
                    cutoff = min(row.expires_at, entry.gate_recheck_at)
                    if released(connection, row.signal_id, cutoff, writer_timing):
                        remaining = (cutoff - now) // EPSILON
                    else:
                        state, reason = "INVALIDATED", "WRITER_RECEIPT_UNAVAILABLE"
                        plan = None
                if writer_timing is not None and state != "ELIGIBLE":
                    plan = None
                if state == "ELIGIBLE":
                    quote = entry.first_quote
                    if quote is None or entry.first_quote_order is None:
                        raise ReconciliationError("executable reference missing")
                    reference = {
                        "price": plan.reference_price, "market_at": quote.market_at,
                        "received_at": quote.received_at, "event_order": entry.first_quote_order,
                        "transport_delay_us": (quote.received_at - quote.market_at) // EPSILON,
                    }
                payload.update(current_eligibility=state, invalidation_reason=reason,
                               candidate_entry_plan=plan, validated_executable_reference=reference,
                               remaining_entry_window_us=remaining)
            return {**page, "config_hash": market.config_hash, "execution_contract_version": VERSION}

    @app.get("/api/v2/signals/history", response_model=V2Page[SignalHistory])
    def history(request: Request, timeframe: SignalFrame | None = None, strategy_id: Strategy | None = None,
                limit: PageLimit = 50, after: Cursor = 0, snapshot_id: SnapshotId = None):
        return signal_page(request, timeframe, strategy_id, limit, after, snapshot_id, latest=False)

    @app.get("/api/v2/signals/latest", response_model=V2Page[SignalLatest])
    def latest(request: Request, timeframe: SignalFrame | None = None, strategy_id: Strategy | None = None,
               limit: PageLimit = 50, after: Cursor = 0, snapshot_id: SnapshotId = None):
        return signal_page(request, timeframe, strategy_id, limit, after, snapshot_id, latest=True)

    return app
