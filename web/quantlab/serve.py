"""Serve the dashboard and the unmodified Phase 05A v2 API on one origin."""

from argparse import ArgumentParser
from pathlib import Path

import uvicorn
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from xauusd.realtime.api_v2 import create_v2_app
from xauusd.realtime.market_data.api import add_market_data_route


def create_dashboard_app(database: Path, market_data_database: Path | None = None):
    app = create_v2_app(database)
    assets = Path(__file__).resolve().parent / "dist"

    @app.middleware("http")
    async def dashboard_headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src 'self' data:; base-uri 'none'; "
            "form-action 'none'; frame-ancestors 'self'"
        )
        return response

    if market_data_database is not None:
        add_market_data_route(app, market_data_database)

        @app.get("/market-data", include_in_schema=False)
        def market_data_page():
            return FileResponse(assets / "market-data.html")

    app.mount("/", StaticFiles(directory=assets, html=True))
    return app


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--market-data-db", type=Path)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("--db must point to an existing v2 journal")
    if not (Path(__file__).resolve().parent / "dist" / "index.html").is_file():
        parser.error("Build the dashboard with npm --prefix web/quantlab run build")
    if args.market_data_db is not None and not args.market_data_db.is_file():
        parser.error("--market-data-db must point to an existing Phase 05C journal")
    uvicorn.run(create_dashboard_app(args.db, args.market_data_db), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
