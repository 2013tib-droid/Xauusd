# XAUUSD low-storage — safety gate matrix (independent QA)

Candidate `78d9498cd527903fae2960a1f0fdd8697a10701e` · baseline `3eb7bd9a3f6eb6c228287c0b916f04819af2755b` ·
architecture `81c4550fa7ec84e815691f0a61d4e8c43c6e3f22` · hosted CI run `47709589374`.
Evidence column cites the independent tests in `scripts/low_storage_iqa/` (prefix `A`/`B`/`C`/`D` = file
`test_a_storage.py`, `test_b_integrity.py`, `test_c_archive.py`, `test_d_replay.py`) and mutants in
`reports/xauusd_low_storage_iqa/evidence/mutation.json`.

Status meanings: **VERIFIED (synthetic)** = independently reproduced with synthetic/mock inputs, mutation-killed
where listed; **VERIFIED (local measured)** = reproduced against real Linux volumes (tmpfs, bind mount, ENOSPC);
**PARTIAL** = holds for what is enforced, with a stated gap; **OPEN (native)** = needs the native check named in
the [native handoff](XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md).

## Track A — storage safety

| # | Control | Configured or measured | Status | Evidence | Mutants killed |
|---|---|---|---|---|---|
| A1 | 50/75/100 GB single volume, 9 + 3 GB budgets, 20 GB reserve → 18/43/68 GB headroom | configured fixture | VERIFIED (synthetic) | A `test_single_volume_matrix`, `test_three_volume_matrix` | S3 |
| A2 | Per-volume aggregation of reserve + staging + cache | configured fixture | VERIFIED (synthetic) | A `test_aliased_paths_are_summed_per_volume`, `test_alias_uses_minimum_reported_free` | S1, S2 |
| A3 | Decimal reserve, exact boundary (need == free passes; need − 1 refuses) | configured | VERIFIED (synthetic) | A `test_reserve_is_decimal_and_boundary_exact` | S3 |
| A4 | Staging/cache budgets include existing usage | configured | VERIFIED (synthetic) | A `test_budget_not_capacity_is_the_binding_limit`, Java `test_java_bounded_existing_staging_counts` | S5, J1 |
| A5 | Fail closed when storage cannot be measured (no identity, None/negative/float/bool/str free, probe error, missing path) | measured (Linux) + fixture | VERIFIED | A `test_unmeasurable_storage_fails_closed`, `test_probe_exception_propagates`, `test_real_probe_same_device_aggregates` | S4, S7 |
| A6 | Actual free space overrides a larger configured budget | **measured, real 4 MiB tmpfs** | VERIFIED (local measured) | A `test_actual_capacity_overrides_configured_budget` | — |
| A7 | Python identity aggregates a bind-mount alias of one volume | **measured, real bind mount** | VERIFIED (local measured, Linux `st_dev`) | A `test_bind_alias_aggregated_by_python_probe` | — |
| A8 | Java in-run re-check aggregates an alias | **measured, real bind mount** | **PARTIAL — LS-IQA-02** (Java admits 24 hours where Python refuses) | A `test_java_bounded_does_not_aggregate_bind_alias` | — |
| A9 | Windows volume GUID identity | not measurable here | OPEN (native N1.1/N1.2) | — | — |
| A10 | Disk exhaustion mid-write, restart | **measured, real ENOSPC on tmpfs**; falling-free fixture | VERIFIED | B `test_real_enospc_then_restart`, `test_falling_free_space_refuses_mid_write` | P3 |
| A11 | Java Bounded approval binds budgets, SystemRoot, cache path, day; rejects missing/tampered approval and sub-minimum staging | synthetic Java harness | VERIFIED (synthetic) | A `test_java_bounded_requires_bound_approval`, `..._rejects_staging_below_day_minimum`, `..._system_path_must_match_systemroot`, `..._cache_inside_staging_refused` | J3, J4, J5 |
| A12 | Dense hour above `hour_bytes` refused; partial ≤ `hour_bytes` retained; retry deterministic | synthetic Java harness | VERIFIED (synthetic); operational note LS-IQA-07 | A `test_java_bounded_dense_hour_refused_and_retained` | J2 |
| A13 | Vendor cache growth inside one `getTicks` | synthetic | PARTIAL — detected **after** the call only (LS-IQA-06: 200,000 B used vs 150,000 B budget) | A `test_java_bounded_vendor_cache_growth_detected_only_after_call` | J1 |
| A14 | Day admission precedes native prerequisite checks | fixture | VERIFIED (synthetic) | A `test_prepare_admits_before_any_native_prerequisite` | — |
| A15 | Resume after stop yields byte-identical raw CSVs | synthetic Java harness | VERIFIED (synthetic) | A `test_java_bounded_resume_after_stop_is_identical` | — |
| A16 | Legacy 250 GiB full-acquisition gate preserved | source + git diff | VERIFIED | A `test_legacy_full_gate_preserved`; empty protected-path diff | — |
| A17 | Cloud 50 GB floor per object write | fixture | VERIFIED (synthetic) | A `test_cloud_floor`, C `test_quota_exhaustion_and_reserve` | S6, C15 |
| A18 | JForex cache limit enforceable natively; peak memory/disk of densest hour | — | OPEN (native N2, N3) | Linux synthetic reference only (`measure_20k.json`) | — |

## Track B — data integrity

| # | Control | Status | Evidence | Mutants killed |
|---|---|---|---|---|
| B1 | HDR2 receipts written by the **actual exporter in stage Bounded** accepted by inventory/convert | VERIFIED (synthetic) | B `test_exporter_receipts_accepted_and_parquet_is_exact` | — |
| B2 | Exact CSV→Parquet parity: lexemes, order, multiplicity, int64 ms, per-hour ordinal, schema | VERIFIED (synthetic) | B same test (independent pyarrow reader vs independent CSV reader); `test_writer_corruption_caught_by_readback_compare` | P1 |
| B3 | Bid/ask and volume lexemes preserved (`1.0E-4`, `1.0E-7`, `1930.3000000000002`, `0.0`, `1234567.0`) | VERIFIED | B same test | P1 |
| B4 | UTC day boundary ownership (00:00:00.000 → next day; 23:59:59.999 → current) | VERIFIED | B `test_utc_day_boundaries_owned_by_correct_day` | — |
| B5 | Altered custody refused with no output: byte flip, receipt count, missing seal, missing commitment, extra CSV, symlink, scope edit, missing store, consistent re-seal forgery | VERIFIED (9/9) | B `test_altered_custody_refused_without_output` | — |
| B6 | Missing hours / out-of-window vendor rows refused | VERIFIED | B `test_missing_hours_refused`, `test_out_of_window_vendor_rows_refused` | P2 |
| B7 | Idempotent reconversion; second capture of same day refused (duplicate partition) | VERIFIED | B `test_idempotent_and_duplicate_day_conflict` | P4 |
| B8 | Tampered manifest or substituted valid Parquet refused | VERIFIED | B `test_existing_manifest_or_partition_tamper_refused`, `test_load_partition_detects_swapped_file` | P4 |
| B9 | Interrupted conversion (4 crash points) and crash between rename and manifest | VERIFIED | B `test_interrupted_conversion_restart_matches_clean`, `test_crash_between_partition_rename_and_manifest` | — |
| B10 | Parquet peak limit | VERIFIED | B `test_parquet_peak_limit_enforced` | — |
| B11 | Manifest custody covers every original file with SHA-256; custody change during conversion blocks the manifest | VERIFIED | B first test (`custody == expected`), `test_custody_change_during_conversion_refused` | P5 |

## Track C — Google Drive archive (independent deterministic double, no network)

| # | Control | Status | Evidence | Mutants killed |
|---|---|---|---|---|
| C1 | Full SHA-256 readback before publication; upload success alone never publishes | VERIFIED | C `test_upload_success_with_corrupt_storage_never_publishes`, `test_corrupt_reads_refused`, `test_competing_object_appearing_during_upload_refused` | C1, C9, C13 (C17 masked by post-transfer digest re-check) |
| C2 | Resumable upload at server-confirmed offset (partial acceptance) | VERIFIED | C `test_partial_server_acceptance_resumes_at_confirmed_offset` | — |
| C3 | Remote fault sweep (crash before/after call, lost response, timeout) incl. manifest publication | VERIFIED (stratified 109 points × 4 faults) | C `test_remote_fault_sweep_restart_is_exact` | — |
| C4 | Local durable-write crash sweep (every journal/manifest/catalog write) | VERIFIED | C `test_local_write_crash_sweep` | — |
| C5 | Remote identity: parents, trashed, appProperties, permission widening, size, version | VERIFIED | C `test_identity_changes_refused`, `test_folder_permission_widened_refused_before_upload` | C2, C4 |
| C6 | Substituted object (version bump or same version) | VERIFIED | C `test_substituted_remote_object_detected_on_restart` | C2, C1 |
| C7 | Duplicate prevention | **PARTIAL — LS-IQA-03** (journal loss + search lag publishes alongside a duplicate; later runs refuse) | C `test_preexisting_duplicate_key_refused`, `test_journal_loss_with_search_lag_creates_duplicate`, `test_planted_wrong_object_under_key_is_not_trusted` | C3, C13 (C16 masked by `find` duplicate + C13) |
| C8 | Expired authorization, quota exhaustion, unlimited-quota report, bounded retry | VERIFIED (synthetic) | C `test_expired_authorization_then_recovery`, `test_quota_exhaustion_and_reserve`, `test_unlimited_quota_report_fails_closed`, `test_bounded_retry_with_backoff` | C7, C8 |
| C9 | Exclusive writer | VERIFIED | C `test_exclusive_writer_lock` | — |
| C10 | Restore verification (wrong/short/long/empty restore never marks backup) | VERIFIED | C `test_failed_or_wrong_restore_never_marks_backup` | C10, C14 |
| C11 | Backup **independence evidence** | **VERIFIED (synthetic, LS-IQA-01); operational backup NOT ESTABLISHED** | [Final independent acceptance](XAUUSD_LS_IQA_FINAL_ACCEPTANCE.md) §§3.1–3.5. Google Drive identity is provider-derived. Only a pinned commercial AWS S3 bucket/account and verifier Ed25519 key qualify; the signed full restore must match the inventory plus manifest, bind the expected bucket owner, attest primary access disabled and expire within 900 s. Offline copies leave the software status at `BACKUP_NOT_ESTABLISHED`. Owner evidence and native N6 establish actual separation and isolation (FA-04). | B1–B10, R1, R8 across the final targeted suite |
| C12 | Source deletion never authorized; no `DELETE`; custody bytes unchanged | VERIFIED | C `test_source_deletion_never_authorized`, `test_static_deletion_surface` | C12 |
| C13 | Download resume, corrupt partial discarded, cache admission, version pin | VERIFIED | C `test_interrupted_download_resumes_and_verifies`, `test_corrupt_partial_is_discarded_not_promoted`, `test_download_refuses_without_cache_capacity`, `test_download_detects_version_change_and_unpinned` | C5, C6 |
| C14 | Real OAuth, `drive.file` permission visibility, real resumable semantics, pooled quota, search lag | OPEN (native N4, N5) | — | — |

## Track D — partition replay

| # | Control | Status | Evidence | Mutants killed |
|---|---|---|---|---|
| D1 | Partitioned M1/M5/M15 == independent oracle (raw lexemes, no candidate code) over 3 days | VERIFIED | D `test_partitioned_equals_independent_oracle` | — |
| D2 | Partitioned == monolithic `aggregate_day` built from raw CSVs (full bar dicts incl. flags, coverage) | VERIFIED | D `test_partitioned_equals_monolithic_from_raw` | — |
| D3 | Gap accounting == independent minute count with closures/unknown/unexpected-observed | VERIFIED | D `test_gap_accounting_matches_independent_count` | — |
| D4 | Cross-midnight bars separate at every timeframe | VERIFIED | D `test_cross_midnight_bars_are_separate` | — |
| D5 | Order, duplicates (same-ms bursts) and source lexemes preserved through iterator | VERIFIED | D `test_iterator_preserves_order_and_duplicates` | D1 |
| D6 | Missing/duplicate/reordered/extra/hash-mismatch/window partitions refused; self-consistent forged partitions (dropped row, wrong row count, wrong day) refused by replay's own checks | VERIFIED | D `test_catalog_partition_errors_refused`, `test_forged_*` | D2, D3, D4 (D7 unreachable) |
| D7 | Memory row bound exact | VERIFIED | D `test_row_bound_is_exact` | D6 |
| D8 | Unsorted vendor hour / crossed quote | PARTIAL — converted, replay refuses whole window (LS-IQA-08) | D `test_unsorted_vendor_hour_is_converted_but_replay_refuses`, `test_crossed_quote_blocks_whole_replay` | D1, D5 |
| D9 | CLI `--partition-catalog` end to end, digest refusal, mixed-mode refusal | VERIFIED with configured tzdata 2026.6; **refuses under CI pin 2025.2 (LS-IQA-04)** | D `test_cli_partition_diagnostic_end_to_end` | D8 |
| D10 | Windows path-separator limitation | Confined to legacy `validate_broker_history.py --reference`; fails closed; not used by new workflow (LS-IQA-10) | D `test_legacy_reference_with_windows_keys_fails_closed`, `test_new_pipeline_does_not_use_legacy_fingerprints`, `test_new_artifacts_are_separator_neutral` | — |

## Mutation summary

42 targeted mutants, each after a passing unmutated control: independent suite **39/42 killed**, implementer's
`test_low_storage.py` **15/42** (0/5 Java, 0/5 conversion, 0/8 replay). Survivors: D7 (unreachable — ticks are
bounded to catalog days before the trailing check), C16 (masked by `find` duplicate refusal and the post-upload
uniqueness check), C17 (masked by the post-transfer local digest re-check). Six survivors of the first pass
(P1, P5, D2, D3, D4, C13) were closed by targeted tests added in this cycle.

## Verdict roll-up

| Area | Verdict |
|---|---|
| Synthetic engineering | PASS WITH LIMITATIONS |
| Storage safety | PASS WITH LIMITATIONS (synthetic + local Linux measured); native volume identity/cache OPEN |
| Archive integrity | PASS WITH LIMITATIONS (mock only); C11 evidence validation VERIFIED (synthetic); independent backup NOT ESTABLISHED |
| Partition replay | PASS WITH LIMITATIONS (synthetic) |
| Windows readiness | NO-GO (native checks N1–N3 not executed) |
| Google Drive native readiness | NO-GO (N4–N6 not executed) |
| Historical pilot readiness | NO-GO |
| Provider qualification | BLOCKED |
