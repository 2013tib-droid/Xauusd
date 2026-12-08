# XAUUSD QuantLab · Phase 05B architecture

Phase 05B adds a TypeScript application under `web/quantlab/`. The audit found a buildless legacy HTML/JS backtester with an independent Pages pipeline and Python/JS parity harness. QuantLab uses native DOM controls and canvas, bundled with esbuild. Zod validates the typed endpoint projections. The legacy entry point and build are preserved.

`python -m web.quantlab.serve` mounts built assets on the unmodified Phase 05A v2 FastAPI app. API reads remain same-origin and read-only, with explicit GETs, no-store and a restrictive CSP. Runtime responses are rendered as DOM text, including reason codes. There is no browser storage for eligibility.

## Requests and consistency

The client checks `/openapi.json` for contract 2.0.0 and the six documented GETs. Zod validates their responses. A contractually valid 503 from `/health` conveys an unhealthy service, while malformed JSON, HTTP errors and schema failures withhold validation. Timeouts are 2.8 s with at most one retry on transient failures. The polling interval is configurable through the HTML `poll-ms` setting and defaults to 1.6 s. Polling waits for completion and obsolete chart/history requests are canceled and prevented from updating the UI.

Separate API requests do not form an atomic global snapshot. The client brackets concurrent health, market and latest reads with two system reads. It compares observed times, generation, journal event count, configuration, status and series identity before admitting a bundle. Config or journal discontinuity closes validation until another coherent read. The immutable history paginator retains the server's `snapshot_id` and forward cursors within a filter set. The candle chart uses a bounded forward scan from a recent journal range and draws up to 96 returned closed samples. Its x-axis labels represent returned candle timestamps, and market gaps are skipped between samples.

## Eligibility

A reference requires ELIGIBLE from the latest coherent bundle, a verified fixture stream, healthy service and account gates and bounded freshness. Client time only reduces the server's safe window. The effective window subtracts request time and is capped at 2.4 s, the server's remaining window, freshness gates and the entry deadline. Request failure, offline, visibility or active clock discontinuity withholds eligibility. Confirmed terminal states are sticky by config and signal identity for the tab session. History displays published facts from its endpoint and does not infer historical eligibility transitions.
