"""Independent GET projection for market-data diagnostics."""

from datetime import datetime
import sqlite3
from typing import Annotated, Literal

from fastapi import HTTPException, Query, Response

from xauusd.research.market import UTC

from .journal import snapshot

PATH = "/api/market-data/v1/snapshot"


def add_market_data_route(app, database, *, clock=lambda: datetime.now(UTC)):
    @app.get(PATH)
    def market_data(response: Response, frame: Literal["M1", "M5", "M15"] = "M5",
                    limit: Annotated[int, Query(ge=1, le=200)] = 96):
        response.headers["Cache-Control"] = "no-store"
        try:
            return snapshot(database, int(frame[1:]), limit, clock())
        except (ValueError, TypeError, KeyError, sqlite3.Error) as exc:
            raise HTTPException(503, "Market data journal unavailable",
                                headers={"Cache-Control": "no-store"}) from exc
