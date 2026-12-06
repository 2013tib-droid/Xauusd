# Phase 05A Realtime v2 — Safety Gate Review (Independent QA)

> **Ringkasan (ID).** Semua jalur fail-closed yang bisa diuji secara sintetis bekerja: data tidak valid, jam mundur, quote basi atau terlambat, out-of-order, duplikat yang bertentangan, watermark hilang, putus koneksi, stream tak terverifikasi, berita tak diketahui atau blackout, drift harga, dan spread melebar — semuanya menolak signal, dan signal yang sudah gugur tidak bisa hidup lagi. Tidak ada jalur order di kode realtime, dan v2 menolak sumber non-sintetis. Satu celah nyata: API baca saja mempercayai checkpoint yang bisa diubah, sehingga file DB yang dimanipulasi bisa ditampilkan sebagai `ELIGIBLE` (RT2-IQA-03, MEDIUM). Kesiapan sinyal actionable tetap **BLOCKED**; tidak ada gerbang otorisasi pemilik di kode, karena memang tidak ada jalur actionable.

Audited candidate: `16fe479b3c2d280f906d64a4cee2e32996ab92f6`. All attempts used synthetic fixtures offline.

## 1. Fail-closed matrix

Each row is a test in [`phase_05a_v2_iqa/tests/test_iqa_realtime_v2.py`](phase_05a_v2_iqa/tests/test_iqa_realtime_v2.py), run for both BUY M5 and SELL M15 unless stated otherwise.

| Condition injected | Observed | Revival after normal input? |
|---|---|---|
| Arrival clock moves backward by 1 µs (pending and eligible) | `ARRIVAL_CLOCK_REGRESSION` fault, entry invalidated | No |
| Arrival clock jumps ≥ heartbeat timeout (45 s) | `HEARTBEAT_TIMEOUT`, entry invalid | No |
| `market_at > received_at` (broker clock ahead) | Rejected at `MarketEvent` construction | n/a |
| Naive or string timestamps | Rejected | n/a |
| Quote received exactly at deadline | `ENTRY_QUOTE_MISSING` | No |
| Quote formed before publication, received after | Never becomes first quote | — |
| Quote received before publication at the same timestamp | Never used | — |
| Out-of-order quote after validation | `QUOTE_OUT_OF_ORDER` | No |
| Quote for an already sealed minute | `QUOTE_AFTER_SEAL` fault | No |
| Transport delay > 5 s | `QUOTE_TRANSPORT_DELAY` fault | No |
| Heartbeat/quote skipping a minute with next minute unsealed | `MISSING_HEARTBEAT_WATERMARK` fault | No |
| Price drift ±0.01 either side | `ENTRY_PRICE_DRIFT` | No |
| Spread > `max_spread_atr` × ATR, on the first quote and on a later quote after validation | `SPREAD_ATR_LIMIT` | No |
| `DISCONNECTED` / `CONNECTED` / `CONNECTING` / `STOPPED` / `FAULT` after validation | Invalidated; reconnect plus a fresh quote does not revive it | No |
| `stream_verified=false` before or after publication | `UNVERIFIED_MARKET_STREAM`, no plan | — |
| `stream_verified` false only transiently, then restored | Stays `UNVERIFIED_MARKET_STREAM` | No |
| News coverage lost, or blackout at quote time, before or after validation | `NEWS_UNAVAILABLE` / `NEWS_BLACKOUT` | No |
| Read-time degraded state (generation changed, gate recheck due or unknown, health not ok, missing-data lock, warmup lost) | `INVALIDATED` (unit test of `api_v2.eligibility`) | — |
| Duplicate quote (same key and fingerprint) | Idempotent: offset and event order unchanged | — |
| Conflicting duplicate (same sequence, different price) | Fault, entry invalidated | No |
| Second writer on the same journal | `ReconciliationError` | — |
| Tampered checkpoint, then writer reopen | `ReconciliationError` | — |
| Tampered checkpoint, read by the **API** | **Served as `ELIGIBLE`** with a drifted reference (RT2-IQA-03, strict xfail) | — |
| Restart while `PENDING` | Entries reconstructed exactly; resume after 60 s → stale, invalid | No |
| v1 journal read by v2 API, v2 journal read by v1 API, v1 journal opened by a v2 writer | 503 / 503 / `ReconciliationError` | — |
| POST/PUT/PATCH/DELETE on `/api/v2/signals/latest` | 405 | — |

## 2. Configuration and mode isolation (adversarial)

| Bypass attempt | Result |
|---|---|
| Contract with window 4 or 6, `5.0`, `True`, `"5"`, transport 10, publication 0, drift policy `TOLERANCE_0_05`, protocol `BROKER_STREAM`, versions `2.0.1`/`1.0.0` | All rejected (`ValueError`) |
| Contract missing a key, or with an extra key (`allow_live`) | Rejected (`TypeError`) |
| `ProcessorV2` with `synthetic=False` instrument | Rejected |
| `ProcessorV2` with a tampered policy (heartbeat 60 s) | Rejected (policy must equal the approved file) |
| CLI `mt5 --execution-contract v2` | argparse exit ≠ 0; the `mt5` subcommand has no v2 option |
| `processor_factory(non-synthetic, execution_contract="v2")` | Factory builds; construction raises `ValueError` |
| Order-routing symbols in `xauusd/realtime/**` (`order_send`, `order_check`, `positions_get`, `TRADE_ACTION`, `ORDER_TYPE`, `order_calc`) | None present |

Diagnostic and actionable separation: v2 publishes every setup as `EXPERIMENTAL` / `NOT_QUALIFIED`. System status hard-codes `dashboard_scope=SYNTHETIC_ONLY`, `live_broker_signal_readiness=BLOCKED` and `live_broker_connectivity=NOT_VERIFIED`, and the API schema fixes these as `Literal`s. "ELIGIBLE" is a synthetic analytic state, not an order instruction.

Unqualified strategy restriction: the strategy hash and policy are pinned (`models.STRATEGY_HASH`, `ProcessorV2.__init__`). No strategy is qualified, and no code path changes `NOT_QUALIFIED`.

Owner authorization gates: **none exist in code.** None are needed today, because there is no actionable or order path, and v2 cannot ingest a non-synthetic source. Any future change that enables a live source for v2 must add an explicit, tested authorization gate. That work is listed as a blocker, not credited as present.

## 3. Findings (safety-relevant)

| ID | Sev. | Summary | Reproducibility | Blocks |
|---|---|---|---|---|
| RT2-IQA-01 | MEDIUM | The writer decides eligibility on adapter-stamped `received_at` only. It has no wall-clock or monotonic input, records no processing or commit time, and so can record `ENTRY_VALIDATED` after the real deadline. Actionability is protected only at read time (verified). | Deterministic (source `execution_v2.py:142,150,283`; test `test_api_observation_clock_decides_actionability`) | Native readiness, actionable readiness |
| RT2-IQA-02 | MEDIUM | "Fail-closed drift handling" in the master log refers to **price** drift (`ENTRY_PRICE_DRIFT`). There is no clock offset or drift measurement, no NTP or broker clock check, and no monotonic clock. A broker clock behind by ≤ 5 s is indistinguishable from transport delay. `market_at ≥ published_at` compares two clock domains. A forward wall-clock step smaller than the window is undetectable (test). | Deterministic | Native readiness; record correction |
| RT2-IQA-03 | MEDIUM | `api_v2` serves the checkpoint `market.entries` without checking them against the event journal or audit. Edited entries are served as `ELIGIBLE` with an arbitrary plan. The writer detects the tamper only on reopen. Needs local write access to the DB. | Deterministic, strict xfail `test_api_rejects_tampered_checkpoint_eligibility` | Actionable readiness |
| RT2-IQA-04 | LOW | Restart recovery is a full O(N) replay: about 6.0 s for about 25.8k events on this host, longer than the 5 s window. A restart always loses in-flight entries (fail-closed). Recovery time is unbounded as the journal grows. | Empirical, this host | Native readiness (sizing) |
| RT2-IQA-05 | LOW | The heartbeat watermark is an adapter assertion. Only `WatermarkedMockAdapter` and the recorded fixture produce it. No native adapter, and no collector bridge, emits v2 watermarks; the `mt5` CLI path is v1 only. | Source inspection | Integration eligibility (native) |
| RT2-IQA-06 | INFO | The exact-side drift policy (`EXACT_EXECUTABLE_SIDE`) makes synthetic eligibility depend on fixtures tuned to the close price (the implementer's test report says so). On a real feed, eligibility is expected to be rare. This is fail-closed, not a defect, but the 76/162 figure carries no information about real-market eligibility. | Spec plus test report | Disclosure |

No defect was found that turns an invalid, expired, stale, unverified or superseded synthetic signal into an `ELIGIBLE` API response through malformed configuration, stale state, timing races or the ordinary diagnostic paths. The only bypass found (RT2-IQA-03) requires writing to the journal file directly.

[Main report](PHASE_05A_REALTIME_V2_INDEPENDENT_QA.md) · [Latency evidence](PHASE_05A_REALTIME_V2_LATENCY_EVIDENCE.md) · [Handoff](PHASE_05A_REALTIME_V2_IQA_HANDOFF.md)
