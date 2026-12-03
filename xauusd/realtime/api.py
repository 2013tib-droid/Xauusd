"""Read-only HTTP projections and OpenAPI 3.1 contract for Phase 05B."""

from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import json
import sqlite3
from typing import Annotated, Generic, Literal, TypeVar

from fastapi import FastAPI, HTTPException, Query, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict

from xauusd.research.market import UTC, utc

from .storage import ReconciliationError, read_database, snapshot

Experimental = Literal["EXPERIMENTAL"]
Qualification = Literal["NOT_QUALIFIED"]
Strategy = Literal["S01", "S02", "S03", "S04", "S05"]
SignalFrame = Literal["M5", "M15"]
Frame = Literal["M1", "M5", "M15", "H1"]
PageLimit = Annotated[int, Query(ge=1, le=200)]
Cursor = Annotated[int, Query(ge=0, le=2**63 - 1)]
SnapshotId = Annotated[int | None, Query(ge=0, le=2**63 - 1)]
Payload = TypeVar("Payload")


class ExperimentalView(BaseModel):
    experimental_status: Experimental


class Health(ExperimentalView):
    historical_qualification: Qualification
    ok: bool
    observed_at: AwareDatetime
    blocking_reasons: list[str]


class Source(BaseModel):
    provider: str
    symbol: str
    instrument: Literal["XAUUSD"]
    synthetic: bool


class InstrumentSpec(Source):
    contract_size: float
    tick_size: float
    min_lot: float
    lot_step: float
    max_lot: float
    quote_currency: str
    stream_verified: bool


class QuoteView(BaseModel):
    kind: Literal["QUOTE"]
    provider: str
    symbol: str
    bid: float
    ask: float
    market_at: AwareDatetime
    received_at: AwareDatetime
    sequence: str | None


class Market(ExperimentalView):
    source: InstrumentSpec
    latest_quote: QuoteView | None
    data_age_seconds: float | None
    usable: bool


class OHLCView(BaseModel):
    open: float
    high: float
    low: float
    close: float


class CandleView(BaseModel):
    timeframe: Frame
    opens_at: AwareDatetime
    closes_at: AwareDatetime
    available_at: AwareDatetime
    bid: OHLCView
    ask: OHLCView
    complete: Literal[True]


class RiskView(BaseModel):
    reference_price: float
    sl: float
    tp: float
    stop_distance: float
    equity: float
    budget_usd: float
    planned_loss_usd: float
    lot: float


class SignalView(ExperimentalView):
    historical_qualification: Qualification
    signal_id: str
    account_id: str
    generation: int
    timeframe: SignalFrame
    strategy_id: Strategy
    source_strategy_id: Strategy | None
    strategy_version: str
    strategy_hash: str
    config_hash: str
    engine_baseline: str
    reason_codes: list[str]
    direction: Literal["BUY", "SELL", "NO_TRADE"]
    entry_reference: float | None
    sl: float | None
    tp: float | None
    risk_plan: RiskView | None
    expires_at: AwareDatetime | None
    source: Source
    candle_open_at: AwareDatetime
    market_at: AwareDatetime
    available_at: AwareDatetime
    published_at: AwareDatetime
    quote_market_at: AwareDatetime | None
    quote_received_at: AwareDatetime | None
    data_age_seconds: float | None
    regime: str


class LatestSignal(SignalView):
    actionable_now: bool


class Page(ExperimentalView, Generic[Payload]):
    items: list[Payload]
    next_after: int | None
    snapshot_id: int


class Account(BaseModel):
    warmup_ready: bool
    missing_data_lock: bool
    account_id: str
    equity_usd: float


class System(Health):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["SIGNAL_ONLY"]
    connection: Literal["CONNECTING", "CONNECTED", "DISCONNECTED", "STOPPED"]
    circuit: Literal["CLOSED", "OPEN", "HALF_OPEN"]
    circuit_retry_at: AwareDatetime | None
    generation: int
    processed_events: int
    last_received_at: AwareDatetime | None
    last_heartbeat_at: AwareDatetime | None
    calendar: Literal["OPEN", "CLOSED", "UNKNOWN", "SESSION_BOUNDARY"]
    news: Literal["CLEAR", "BLOCKED", "UNKNOWN"]
    data_valid_until: AwareDatetime | None
    quote_valid_until: AwareDatetime | None
    heartbeat_valid_until: AwareDatetime | None
    calendar_valid_until: AwareDatetime | None
    news_valid_until: AwareDatetime | None
    accounts: dict[SignalFrame, Account]
    config_hash: str
    strategy_hash: str
    engine_baseline: str


def at(value):
    return datetime.fromisoformat(value) if value else None


def current_health(saved, now):
    status = saved["status"].copy()
    reasons = status["blocking_reasons"].copy()
    if status["last_received_at"] and now < at(status["last_received_at"]):
        reasons.append("OBSERVATION_CLOCK_BEHIND")
    for field, reason in (
        ("quote_valid_until", "MARKET_DATA_STALE"),
        ("heartbeat_valid_until", "CONNECTION_UNHEALTHY"),
        ("calendar_valid_until", "CALENDAR_RECHECK_REQUIRED"),
        ("news_valid_until", "NEWS_RECHECK_REQUIRED"),
    ):
        if status[field] and now >= at(status[field]):
            reasons.append(reason)
            if field == "calendar_valid_until":
                status["calendar"] = "UNKNOWN"
            elif field == "news_valid_until":
                status["news"] = "UNKNOWN"
    status.update(processed_events=saved["event_id"], observed_at=now, ok=not reasons,
                  blocking_reasons=list(dict.fromkeys(reasons)))
    return status


def page_rows(connection, table, limit, after, ceiling, *, timeframe=None, strategy_id=None, latest=False):
    latest_id = connection.execute(f"SELECT COALESCE(MAX(id), 0) FROM {table}").fetchone()[0]
    ceiling = latest_id if ceiling is None else ceiling
    if not after <= ceiling <= latest_id:
        raise HTTPException(422, "invalid cursor or snapshot_id")
    filters = ["id <= ?"]
    params = [ceiling]
    if timeframe:
        filters.append("timeframe = ?")
        params.append(timeframe)
    if strategy_id:
        filters.append("strategy_id = ?")
        params.append(strategy_id)
    where = " AND ".join(filters)
    # Choose latest rows inside the snapshot before applying the page cursor.
    if latest:
        where = f"id IN (SELECT MAX(id) FROM {table} WHERE {where} GROUP BY timeframe, strategy_id)"
    records = connection.execute(
        f"SELECT id, payload FROM {table} WHERE {where} AND id > ? ORDER BY id LIMIT ?",
        [*params, after, limit + 1],
    ).fetchall()
    return {
        "experimental_status": "EXPERIMENTAL", "items": [json.loads(row[1]) for row in records[:limit]],
        "next_after": records[limit - 1][0] if len(records) > limit else None, "snapshot_id": ceiling,
    }


@contextmanager
def get_view_context(database):
    try:
        with read_database(database) as connection:
            yield connection
    except (sqlite3.Error, ReconciliationError):
        raise HTTPException(503, "realtime storage unavailable") from None


def create_app(database: str | Path, *, clock=lambda: datetime.now(UTC)):
    app = FastAPI(title="XAUUSD QuantLab Phase 05A", version="1.0.0", docs_url=None, redoc_url=None)

    def read_snapshot():
        with get_view_context(database) as connection:
            return snapshot(connection)

    @app.get("/health", response_model=Health, responses={503: {"model": Health}})
    def health(response: Response):
        now = utc(clock())
        try:
            status = current_health(read_snapshot(), now)
        except HTTPException:
            status = {"experimental_status": "EXPERIMENTAL", "historical_qualification": "NOT_QUALIFIED",
                      "observed_at": now, "ok": False, "blocking_reasons": ["STORAGE_UNAVAILABLE"]}
        response.status_code = 200 if status["ok"] else 503
        return status

    @app.get("/api/v1/system/status", response_model=System)
    def system_status():
        return current_health(read_snapshot(), utc(clock()))

    @app.get("/api/v1/market", response_model=Market)
    def market():
        saved, now = read_snapshot(), utc(clock())
        result = saved["market"]
        quote = result["latest_quote"]
        result.update(usable=current_health(saved, now)["ok"],
                      data_age_seconds=(now - at(quote["market_at"])).total_seconds() if quote else None)
        return result

    @app.get("/api/v1/candles", response_model=Page[CandleView])
    def candles(timeframe: Frame | None = None, limit: PageLimit = 50, after: Cursor = 0,
                snapshot_id: SnapshotId = None):
        with get_view_context(database) as connection:
            return page_rows(connection, "candles", limit, after, snapshot_id, timeframe=timeframe)

    @app.get("/api/v1/signals/history", response_model=Page[SignalView])
    def signal_history(timeframe: SignalFrame | None = None, strategy_id: Strategy | None = None,
                       limit: PageLimit = 50, after: Cursor = 0, snapshot_id: SnapshotId = None):
        with get_view_context(database) as connection:
            return page_rows(connection, "signals", limit, after, snapshot_id,
                             timeframe=timeframe, strategy_id=strategy_id)

    @app.get("/api/v1/signals/latest", response_model=Page[LatestSignal])
    def signal_latest(timeframe: SignalFrame | None = None, strategy_id: Strategy | None = None,
                      limit: PageLimit = 50, after: Cursor = 0, snapshot_id: SnapshotId = None):
        with get_view_context(database) as connection:
            now = utc(clock())
            status = current_health(snapshot(connection), now)
            page = page_rows(connection, "signals", limit, after, snapshot_id, timeframe=timeframe,
                             strategy_id=strategy_id, latest=True)
            for row in page["items"]:
                account = status["accounts"][row["timeframe"]]
                current = connection.execute(
                    "SELECT signal_id FROM signals WHERE timeframe = ? AND strategy_id = ? ORDER BY id DESC LIMIT 1",
                    (row["timeframe"], row["strategy_id"]),
                ).fetchone()
                row["actionable_now"] = (status["ok"] and account["warmup_ready"] and not account["missing_data_lock"]
                                         and row["generation"] == status["generation"]
                                         and row["direction"] in ("BUY", "SELL") and row["expires_at"] is not None
                                         and current[0] == row["signal_id"]
                                         and at(row["published_at"]) <= now < at(row["expires_at"]))
            return page

    return app
