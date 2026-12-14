# Phase 05C-R independent quantitative QA

## Decision

**Overall engineering verdict — FAIL. Approval withheld.** The candidate preserves atomic capture writes and isolates its diagnostic output from execution. A killed replay can expose a partial journal at the requested destination. A late conflicting quote can produce a correction with an unflagged ambiguous close, and a short backward wall-clock step can pass page validation. A successful empty or truncated terminal reply can advance the scan cursor across an omitted observation beyond practical reach of the rolling overlap. Coverage remains unqualified throughout.

| Gate | Verdict | Scope |
| --- | --- | --- |
| Tick ingestion engineering | FAIL | Multiset accounting, contract rejects and bounded saturation pass. Silent short reads can leave permanent holes behind the scan cursor. IQA-04 |
| Temporal integrity | FAIL | Closed M1, receipt and decision time, replay prefix and immutable candles pass on the tested fixtures. Clock rollback and late same-millisecond correction ambiguity fail. IQA-01, IQA-02 |
| Transactional durability | FAIL | Capture atomicity passes under process exit, failed writes and lock contention. Replay destination publication fails on hard process exit. IQA-03 |
| Recovery safety | PASS WITH LIMITATIONS | Quarantine survives restart, incomplete saturated reads halt the cursor, and observational backfill stays ineligible. Recovery of rows outside terminal history remains unresolved. IQA-04 |
| Candle reconciliation | PASS WITH LIMITATIONS | Independent bid and ask M1 OHLC oracle matches on synthetic input. Native BID comparison is stub-tested. Native ask and live broker agreement are NOT VERIFIED |
| Execution isolation | PASS | Repository paths and synthetic API/dashboard checks preserve the diagnostic boundary |
| Live connectivity | NOT VERIFIED | Windows MT5 IPC, terminal restarts in a real session and broker connections were outside the Linux fixture environment |
| Tick completeness | NOT VERIFIED | No provider sequence or independent coverage evidence. A stub demonstrated silent omission |
| Provider qualification | NOT VERIFIED | Broker terms, timestamp behavior, retention, sessions and independent coverage evidence remain outstanding |
| Production readiness | FAIL | Engineering findings remain open. Live deployment readiness and Owner UAT are NOT VERIFIED |

## Provenance

- GitHub repository `2013tib-droid/Xauusd`, repository ID `1321796175`. Local fetch and push remote both match the supplied repository. The remote candidate branch resolved to `74648128f17e15bd7afa704b7f4a94dda088f5ed`, the exact commit tested.
- Git commit metadata shows one parent, `d6931bd0c1e76dccd4144f8946eb75631354a684`. The merge base is the same SHA. GitHub comparison independently reports one commit ahead and zero behind.
- The parent diff contains 11 files and 1,269 additions with zero deletions. Three new batch modules, one test module, one freeze script, one workflow and three reports were added. Two documents received additions. The protected implementation and inherited data paths have an empty diff. `git diff --check` passed.
- CI run `47083889552` reports `completed / success` on the pinned SHA and branch. GitHub reported successful regression, baseline, build, Python/parity, browser and artifact upload steps. The GitHub connector retrieved the run's JUnit artifact (ID 15708620535). It records 742 tests, zero failures, zero errors, zero skips, and 14 cases in the Phase 05C-R module. Local regression results are recorded separately. [GitHub Actions run](https://github.com/2013tib-droid/Xauusd/actions/runs/47083889552)
- Audited all three requested Phase 05C-R reports and the Phase 05C architecture and Windows deployment documents at the pinned SHA. Used the Git diff, implementation, source-level tracing and independent fixtures as primary technical evidence.

## Cursor, time and durability

`batch.py` retains full normalized MT5 records and the maximum observed multiplicity over intersecting pages. Distinct prices at one millisecond survive. A reordered short reply changes neither tick identity nor first receipt when replayed consistently. An observed identical multiplicity is ambiguous and degrades coverage. Loss of precision before the SDK provides matching epoch fields is intrinsically invisible to the adapter. Fractional millisecond fields and disagreement between epoch seconds and milliseconds fail closed.

The adapter guards terminal and account state on both sides of the read. An interrupted read, oversaturated second or exhausted pagination budget prevents that batch from committing. A full sorted page with an exclusive-end witness can be sliced without counting the witness itself. The fixed 32-call budget limits each retrieval attempt. The collector can continue retrying with backoff until stopped. Short reads prove only what was returned. During partial or unavailable backfill the scan can advance and persist quarantine while the missing raw observations remain unknown.

Epoch milliseconds select the UTC bucket; page receipt is the first observed time committed for each fingerprint; candle availability records the decision time before SQLite commit. Commit is the earliest time another connection can read the row. The batch collector emits M1 only. The inherited snapshot path separately produces aligned M1, M5 and M15 bars. Closed-bar comparisons use the half-open event bucket and availability cutoff. Future observations fail adapter validation. Late corrections leave the published candle untouched. The correction tie and first-page rollback findings limit the temporal verdict.

The capture transaction uses `BEGIN IMMEDIATE`, a checkpoint comparison, WAL and full synchronization. Mainline process exits after application but before commit and just after commit produced the expected respective rollback and durable recovery. SQLite contention and stale writers preserved the checkpoint. Replay deterministically reconstructs the tested full input stream, including late corrections. Output publication has a separate hard-exit defect. These tests cover local SQLite process failures, while power loss, storage faults and Windows filesystem behavior are NOT VERIFIED.

## Execution boundary

- Batch CLI `tick_capture.py:21` writes `TickJournal`. Its schema in `tick_journal.py:20` stores fingerprints, diagnostic candles, quality, corrections and reconciliation. Diagnostic health and quality views emit both eligibility flags as zero. There is no batch consumer that creates a `MarketEvent`, inserts a signal, or emits a reference.
- `xauusd/realtime/__main__.py:45` feeds the execution journal with mock or recorded synthetic inputs through `adapters_v2.py:22`. `execution_v2.py:74` enforces the synthetic instrument gate. The processor publishes signals and validates the side-specific first quote against its entry plan at `execution_v2.py:208` and `:313`. `storage.py:184` and `:204` commit execution events and derived projections. The existing v1 MT5 ingest command uses its own transport and writes a different journal contract. The v2 API reads the synthetic journal and emits a validated executable reference only through its eligibility path at `api_v2.py:197` and `:214`.
- The dashboard keeps the v2 journal and optional market-data journal as separate arguments at `web/quantlab/serve.py:14`. Its diagnostic GET uses the inherited sampled journal contract and rejects a batch database with 503. Signal and candle responses were compared with and without a batch attachment. The browser execution reference uses the v2 payload and its safety gate in `web/quantlab/src/safety.ts`. The sampled projection independently emits both eligibility flags as false.
- The historical research replay `xauusd/research/replay.py:152` consumes explicit replay inputs. The baseline has no batch journal import, conversion or data registration. The candidate diff preserves that separation. This audit covers supported repository paths and configuration, including a batch DB attached to the diagnostic route.

## Approval boundary

Resolve IQA-01 through IQA-03 on a new engineering candidate and rerun the raw failing assertions. For IQA-04, make unresolved coverage explicit independently of scan progress and exercise a quarantined backfill outside normal overlap. Live qualification requires a separate authorized Windows and broker exercise with independent evidence. Historical strategy validation, trading profitability and Owner UAT remain NOT VERIFIED.

The independent QA branch is `codex/phase-05c-r-independent-qa`. It contains only the four QA reports and independent tests. The [adversarial test report](PHASE_05C_R_IQA_ADVERSARIAL_TEST_REPORT.md), [findings](PHASE_05C_R_IQA_FINDINGS.json) and [gate matrix](PHASE_05C_R_IQA_GATE_MATRIX.json) contain the reproducible evidence.
