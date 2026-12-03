"""Serve the dashboard and the unmodified Phase 05A v2 API on one origin."""

from argparse import ArgumentParser
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

from xauusd.realtime.api_v2 import create_v2_app


def create_dashboard_app(database: Path):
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

    app.mount("/", StaticFiles(directory=assets, html=True))
    return app


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("--db must point to an existing v2 journal")
    if not (Path(__file__).resolve().parent / "dist" / "index.html").is_file():
        parser.error("Build the dashboard with npm --prefix web/quantlab run build")
    uvicorn.run(create_dashboard_app(args.db), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
