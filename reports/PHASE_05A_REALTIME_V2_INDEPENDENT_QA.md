# Phase 05A Realtime v2 — Independent QA

> **Ringkasan (ID).** Kandidat realtime v2 `16fe479b…` diaudit secara independen dengan bukti sintetis offline. Logika deadline, batas waktu, dan fail-closed **benar** untuk lingkup sintetis: matriks 76/162 direproduksi sel demi sel oleh oracle independen, kegagalan v1 asli (31 reproduksi dan 24/24 penolakan latensi) direproduksi, dan API tidak pernah menampilkan entry sebagai actionable sesudah deadline. Tiga temuan MEDIUM menahan kesiapan non-sintetis. Writer tidak punya jam proses. "Drift" yang diklaim di log master adalah drift **harga**, bukan drift jam. API mempercayai checkpoint yang bisa dimanipulasi. Verdict: rekayasa v2 **PASS WITH LIMITATIONS** (sintetis), Windows/MT5 **NOT VERIFIED**, sinyal actionable **BLOCKED**. Disposisi independen berubah dari HOLD menjadi PASS WITH LIMITATIONS untuk rekayasa sintetis saja; tidak ada otorisasi operasional.

## 1. Audited identity

| Item | Value |
|---|---|
| Candidate (abbrev. `16fe479`) | `16fe479b3c2d280f906d64a4cee2e32996ab92f6` — "Add latency-aware execution contract v2 for synthetic Phase 05A", author Aziz, 2026-12-03 10:39 +0700 |
| Branch | `codex/phase-05a-latency-v2` (tip equal to the candidate at audit time) |
| Parent / ancestry | `16fe479` ← `ab2088d19e04…` (Phase 05A IQA v1, `codex/phase-05a-iqa`) ← `683fff5f1107…` (original realtime candidate, `codex/phase-05a-realtime-infrastructure`) ← `4d0b52b1ef15…` (approved research baseline) |
| Candidate scope vs `ab2088d` | 14 files, +1 339/−16: `execution_v2.py` (338), `api_v2.py` (242), `adapters_v2.py` (30), `__main__.py`, `configs/phase_05a.v2.json`, spec/API docs, R1 reports, v2 tests (396) plus smoke script, freeze check, workflow. `xauusd/research/**` and `xauusd/engine.py` are unchanged from `4d0b52b`. |
| On `main`? | **No.** Not an ancestor of `origin/main` (`cc41001`), of consolidated readiness `db34963`, or of targeted IQA `7428e84`. It **is** an ancestor of dashboard/collector reconciliation `69b4506`, where `xauusd/realtime/**` (excluding `market_data/`), the v1/v2 configs and `xauusd/research/**` are byte-identical to the candidate. |
| Hosted CI | Run [47029345555](https://github.com/2013tib-droid/Xauusd/actions/runs/47029345555), workflow `phase-05a.yml`, push, `head_sha` = candidate, attempt 1, **success**. Job 143990064811: all 14 steps succeeded. Log: v2 suite **195 passed**, full suite **719 passed**, Phase 02B gates 12/6/14 passed, v1 and v2 loopback smoke (v2 recorded 6 events, mock 23 826 events; data routes 200; `/health` 503 on the stale fixture clock). Artifact `15682702797` exists, but its blob host is blocked by this environment's proxy; counts were taken from the job log ([extract](phase_05a_v2_iqa/evidence/ci-47029345555-extract.log)). |
| Local re-run | Python 3.12.3 with pinned requirements: full suite **719 passed**, v2 suite passed, freeze check and dataset guard passed ([log](phase_05a_v2_iqa/evidence/candidate-regression-local.log)). |
| Master log read | `XAUUSD_MASTER_PROJECT_LOG.md` v1.5 at `cc41001` (not modified). Reference checkpoints `a3d19ac`, `7428e84`, `69b4506` and `db34963` resolved. |

## 2. Verdicts

| Decision | Verdict | Basis |
|---|---|---|
| **Realtime v2 engineering correctness** | **PASS WITH LIMITATIONS** (synthetic scope) | Independent suites 291 passed + 1 strict xfail; v1 failures reproduced and corrected; mutation 30/31 killed (1 equivalent). Open: RT2-IQA-01/02/03 (MEDIUM), 04/05/07 (LOW). |
| **Synthetic latency verification** | **PASS** (deterministic) / **INDICATIVE ONLY** (empirical, Linux) | Deadline and boundary logic exact to 1 µs; 76/162 reproduced cell by cell. Host timings ≪ 5 s at steady state, but restart > 5 s. |
| **Clock and timestamp integrity** | **PASS WITH LIMITATIONS** (synthetic) / **NOT VERIFIED** (native) | UTC normalisation, grid alignment, regression, ordering, sealing and watermark all hold. No clock-offset or drift measurement and no monotonic clock (RT2-IQA-02); writer has no processing clock (RT2-IQA-01). |
| **Fail-closed guarantees** | **PASS WITH LIMITATIONS** | 24 of the 25 rows in the safety matrix fail closed with no revival. The exception is the API reading a tampered checkpoint (RT2-IQA-03). |
| **Integration eligibility** | **ELIGIBLE WITH LIMITATIONS — synthetic dashboard only** | The dashboard at `69b4506` consumes the unmodified `api_v2` and adds stricter client-side aging. There is no collector→v2 bridge and no native v2 adapter (RT2-IQA-05). Research dependency: 03BC remediation will invalidate the freeze baseline. |
| **Native Windows/MT5 readiness** | **NOT VERIFIED / BLOCKED** | v2 refuses non-synthetic sources by design. No native timing, clock-sync or watermark evidence exists. |
| **Actionable signal readiness** | **BLOCKED** | No qualified strategy; no authorization gate; RT2-IQA-01/03; owner authorization absent. |

Engineering approval here is **not** operational authorization. Nothing in this review authorizes a pilot, demo verification, historical execution, actionable signals, orders, merge or deployment.

Independence: written by a separate Claude QA session. Oracles, assertions, adversarial cases, mutation operators and timing harness are original to this QA. Only the warm-up fixture builders (`warm_input`, `warm_processor`, `publish`, `entry_quote`, `warmed_replay_boundary`) were imported from the implementer's tests, so that the starting state matches the state the implementer reported on. Implementer suites were used as a regression baseline only.

## 3. Track A — prior latency findings

| Prior claim | Independent result |
|---|---|
| Original candidate `683fff5` failed 31 IQA reproductions | **Reproduced exactly:** the `ab2088d` IQA file at `683fff5` gives **31 failed**; the same 31 give **31 passed** at `16fe479` ([before](phase_05a_v2_iqa/evidence/repro-original-683fff5.log), [after](phase_05a_v2_iqa/evidence/repro-corrected-16fe479.log)). |
| v1 strict contract rejects 24/24 positive publication delays | **Reproduced** by an independent counting test (`test_iqa_v1_reproduction.py`): 24/24 `NO_TRADE` + `ENTRY_BOUNDARY_MISSED`; the exact boundary is accepted for quote and heartbeat triggers. |
| Root cause | v1 required `available_at == closes_at` and a boundary quote, which is impossible with any positive latency (`processor.py:246-247,273`). |
| v2 remediation | Heartbeat watermark seals the candle; direction is published separately from eligibility; the first post-publication quote (journal order **and** `market_at ≥ published_at`) inside `close + 5 s` is checked for exact close-side price, and the plan is recomputed from that quote. The same delays (1 µs–2 s) become eligible under v2 (10/10). |
| 76/162 eligible | Arithmetically correct and **implementation agrees with the independent oracle in 162/162 cells and 18/18 extra diagonal cells**. The count alone is not evidence: it depends on the chosen grid and on fixtures priced exactly at the close (RT2-IQA-06). |
| close + 5 s deadline | Verified exclusive on `received_at`, inclusive transport limit, with publication at exactly +5 s → `ENTRY_DEADLINE_ELAPSED` and > 5 s → `CANDLE_PUBLICATION_DELAY`. |
| "Clock drift rejection" / "fail-closed drift handling" | **Mislabelled.** The code rejects *price* drift. Clock protections are regression, market-after-receipt, transport ≤ 5 s, heartbeat 45 s, quote age 30 s and API `OBSERVATION_CLOCK_BEHIND`. No clock offset or drift is measured (RT2-IQA-02). |
| Rejected, expired and ineligible semantics | API states: `NO_SIGNAL`, `PENDING`, `ELIGIBLE`, `INVALIDATED`, `EXPIRED`. `EXPIRED` only for `ENTRY_WINDOW_EXPIRED` and `ENTRY_QUOTE_MISSING`; everything else is `INVALIDATED`; terminal states are sticky per `signal_id` (`_invalidate` writes only once). Verified. |

## 4. Tracks B–D — summary

Details are in the [latency evidence](PHASE_05A_REALTIME_V2_LATENCY_EVIDENCE.md) and the [safety gate review](PHASE_05A_REALTIME_V2_SAFETY_GATE_REVIEW.md).

- **UTC and timezones:** `utc()` rejects naive datetimes and normalises offsets (`Etc/GMT-3` → UTC verified). Grid alignment: M5/M15 rows close on multiples of 5/15 minutes and span exactly one timeframe.
- **Event time vs processing time:** all writer logic uses `received_at`. The API uses the server wall clock. No monotonic clock is used anywhere in v2. The dashboard (outside the candidate) does use `performance.now()` against `Date.now()` to detect browser clock steps.
- **Out of order, duplicates, missing candles, late and stale quotes:** all fail closed (see the safety matrix).
- **Deadline guarantee:** actionability is never shown after the deadline (deterministic, including 4 concurrent readers during writes). The writer can still record validation after the real deadline (RT2-IQA-01).
- **Restart:** pending state is reconstructed exactly. A late resume goes stale. Full-replay recovery takes about 6 s (RT2-IQA-04).

## 5. Track E — independent testing and mutation

| Suite | Result |
|---|---|
| `tests/test_iqa_realtime_v2.py` | **280 passed, 1 xfailed (strict, RT2-IQA-03)** — 162 matrix, 18 diagonal, 100 boundary/clock/safety/journal/API/config/isolation |
| `tests/test_iqa_v1_reproduction.py` | **11 passed** |
| Original-failure reproduction | 31 failed @ `683fff5` → 31 passed @ `16fe479` |
| Implementer regression | 719 passed (local and hosted) |
| Skips | None in the independent suites. The implementer suite has 0 skips locally. |
| Focused mutation (31 operators on deadline, clock, timestamp, ordering, sealing, fail-closed, contract, isolation and API read-time checks) | Round 1 (initial suite): **24/31** killed; survivors M09, M12, M18, M23, M27, M28, M29. Round 2 (tests added for spread and news after validation, a transiently unverified stream, and a read-time `eligibility()` unit test): 6/7 survivors killed, giving **30/31**. M09 (`>` → `>=` on journal order) is **equivalent**: only a heartbeat can publish, so no quote can share the publication ordinal. Comparator: the implementer's 195-test v2 suite kills **17/31**. It misses M11, M14, M16, M17, M18, M21, M22, M25, M27, M28, M29, M30, M31 and the equivalent M09 (RT2-IQA-07). Raw data: [`evidence/mutation-*.json`](phase_05a_v2_iqa/evidence/). |

Environment limitations: Linux x86_64 container, Python 3.12.3 (CI 3.12.14), SQLite 3.45.1; no Windows, no MT5 terminal, no network clock; CI artifact blob not downloadable (counts from job log). Expected failures: 1 strict xfail (RT2-IQA-03). Skipped work: no native timing, no multi-hour soak, no load test above the measured single-writer rates.

## 6. Track F — integration boundaries

| Boundary | Finding |
|---|---|
| Backtesting/research engine | v2 imports `FeatureEngine`, `classify`, `propose` and `RiskGate` from `xauusd/research`, unchanged since `4d0b52b` (freeze check: "Approved baseline protected · 44 scoped additions"). **Dependency:** IQA-03BC-01/02/04/05/06 remediation by Codex will change research code, so the v2 freeze check and the 76/162 matrix must be re-run on the re-frozen baseline. IQA-03BC-06 (duplicated sizing) applies to v2 because `RiskGate.plan` is the research sizing path, not `engine.size_position`. |
| Strategy contract | Strategy hash and policy pinned. v2 adds `experiment_id`/`config_hash`; v1 and v2 journals and APIs do not cross-read (verified 503/503/`ReconciliationError`). |
| Dashboard diagnostic routes | `69b4506` serves `create_v2_app` unmodified. `web/quantlab/src/api.ts` validates `/api/v2/*` with zod refinements, and `safety.ts` re-ages `ELIGIBLE` client-side (hard deadline, monotonic vs wall check, feed lease), which is stricter than the API. RT2-IQA-03 propagates to the dashboard because it trusts the API row. |
| Collector publication and fencing (R5.1) | The collector (`xauusd/realtime/market_data/**`) has its own journal and **no path into `ProcessorV2`**. DC-IQA-01 and R51-IQA-01/02/03 therefore do not change v2 behaviour today. **Required before any bridge:** prove that collector publication fencing yields a monotone `received_at` sequence, a verified completeness watermark per minute, and fail-closed propagation of recovery-deadline misses (150 ms) and acknowledgment failures as v2 `FAULT`/`DISCONNECTED` events. Re-run this suite and the timing harness on the bridged path. The collector was not modified or re-audited. |

## 7. Findings

| ID | Sev. | Area | Reproducibility | Minimum remediation |
|---|---|---|---|---|
| RT2-IQA-01 | MEDIUM | Writer has no processing or commit clock | Deterministic | Stamp a trusted processing time (monotonic-anchored) at append. Reject `ENTRY_VALIDATED` when the commit time ≥ `expires_at`. Persist processing latency in audit. |
| RT2-IQA-02 | MEDIUM | No clock offset or drift control; "drift" mislabelled | Deterministic | Correct the master log wording. Add a clock-sync gate (offset bound vs a reference, monotonic step detection) before any native v2 use. |
| RT2-IQA-03 | MEDIUM | API trusts a mutable checkpoint | Deterministic (strict xfail) | Cross-check `entries` against committed audit rows (`ENTRY_VALIDATED` with matching `signal_id`, plan and event order), or a checkpoint digest bound to the event journal, before serving `ELIGIBLE`. |
| RT2-IQA-04 | LOW | Recovery 6 s > 5 s window, O(N) | Empirical | Snapshot/compaction or a bounded recovery budget; document that a restart forfeits entries. |
| RT2-IQA-05 | LOW | Watermark is synthetic-only; no native v2 ingest | Source | Define and verify a native completeness watermark before any non-synthetic v2. |
| RT2-IQA-06 | INFO | Exact-price policy; 76/162 not informative for real markets | Spec | Disclose. |
| RT2-IQA-07 | LOW | The implementer's v2 suite misses 13 non-equivalent critical mutants (clock regression, heartbeat timeout, both watermark checks, reconnect invalidation, out-of-order, unverified stream, API observation clock, read-time gates, market-after-receipt, naive timestamps). Some are covered by the older v1 suites, but not for the v2 path. | Deterministic (mutation) | Adopt or port the independent cases into the implementer suite. |

[Latency evidence](PHASE_05A_REALTIME_V2_LATENCY_EVIDENCE.md) · [Safety gate review](PHASE_05A_REALTIME_V2_SAFETY_GATE_REVIEW.md) · [Handoff](PHASE_05A_REALTIME_V2_IQA_HANDOFF.md) · [Tests, tools, evidence](phase_05a_v2_iqa/)
