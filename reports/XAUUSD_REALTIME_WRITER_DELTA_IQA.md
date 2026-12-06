# XAUUSD realtime v2 — actual SQLite writer and latest API, independent delta QA (Track C)

> **Ringkasan (ID).** Penulis SQLite v2 yang sebenarnya, beserta API terbarunya, kini menahan kelayakan (*eligibility*) sampai ada *receipt* pasca-commit yang tepat waktu dan bukti jam yang masih dipercaya. Pengujian dilakukan pada jalur publikasi nyata, bukan fungsi bantu. Hasilnya: tidak ada entri kedaluwarsa atau tidak sah yang dapat terlihat ELIGIBLE melalui *race*, *restart*, transaksi setengah jadi, langkah jam, atau perusakan checkpoint/receipt. Satu-satunya cara memunculkannya kembali adalah **rollback seluruh berkas database** dalam sesi dan jendela 5 detik yang sama (perlu akses tulis lokal). Itu batasan *external watermark* yang memang sudah dinyatakan terbuka. Verdict: keselamatan writer **PASS WITH LIMITATIONS** (sintetis, Linux). Kelayakan integrasi sintetis **ELIGIBLE WITH LIMITATIONS**. Kesiapan native dan sinyal *actionable* **NO-GO**.

| Item | Value |
|---|---|
| Realtime candidate | `625e4f02e018acdd02ac3a5a0973a6f9ac590e8b` (`codex/coordinated-completion-realtime`) |
| Integrated candidate | `98950e3d194cbbfce5953ae4b4951ae242cf2d30` |
| Prior independent QA | `0f7d2cc548ce4ecc4fd751f5523ee3504c303f70` (candidate `16fe479b…`) |
| Independent delta tests | `scripts/coordinated_delta_iqa/test_dqa_realtime_writer.py` (36 cases) |
| Scope | Synthetic mock source, controlled clocks, Linux. No broker or MT5, no native clock. |

## 1. Pins, equivalence and CI

- `xauusd/realtime` (`84343e77…`) and `tests/realtime` (`bf380772…`) are tree-identical in `625e4f0` and `98950e3`. The delta from the previously audited `16fe479` adds `publication_v2.py` and `market_data/v2_handoff.py`, and changes `timing_v2.py`, `storage.py`, `api_v2.py` and `adapters_v2.py`.
- Hosted run [47659881966](https://github.com/2013tib-droid/Xauusd/actions/runs/47659881966): `head_sha=625e4f0…`, job `realtime` success. Log: **324 passed**, then **292 passed** from the untouched archive.
- Local: full `tests/` at `625e4f0` gives **996 passed** (the CI job runs a 324-assertion subset). Integrated `98950e3` gives **1,187 passed, 3 xfailed**.

## 2. Archived independent realtime suite (unchanged, from `0f7d2cc`)

| Pin | `--runxfail` | Strict markers |
|---|---|---|
| `625e4f0` | **292 passed** | 291 passed, 1 failed = `[XPASS(strict)] RT2-IQA-03` (tampering finding fixed) |
| `98950e3` | **292 passed** | same |

The 292 include all **162** latency-matrix cells (`test_reported_matrix_matches_oracle`, oracle-checked cell by cell, reproducing **76/162** eligible). They also include all **18** added deadline-diagonal cells and the v1 24/24 rejection reproduction. The in-tree copy under `tests/independent/phase05a_v2` differs from the archive only by the removed RT2-IQA-03 strict marker (verified by `diff`).

**Intentional eligibility change.** The matrix exercises event-time (virtual) eligibility and is unchanged. The *observed* writer additionally requires a timely post-commit receipt, current clock confidence and the same trusted-clock session in the reading API. So an event-time-eligible cell can be withheld on the observed path because of processing, storage or synchronization delay. A separate-process API never sees an observed entry as ELIGIBLE. That is fail-closed and consistent with the engineering report.

## 3. Design as implemented (code review)

1. `Journal.append` (one `BEGIN IMMEDIATE` transaction). It inserts the event, then `Publication.begin`, which verifies the writer epoch, **deletes the prior release** and samples sync followed by clock. Next come `processor.apply`, persist and checkpoint. `Publication.prepare` then runs a `Deadline` check at start and after processing for each fresh or previously released entry, against `min(expires_at, gate_recheck_at)`. COMMIT follows.
2. A second transaction rechecks that the checkpoint equals the staged one, then `Publication.release` re-verifies the epoch and **re-checks every pending deadline after the diagnostic commit**. Only then does it insert `v2_release` with the checkpoint, session and receipts.
3. `Deadline.check` rejects in these cases:
   - untrusted sync;
   - |offset| + uncertainty > max_error;
   - monotonic regression;
   - sync age ≥ max_age;
   - wall < last wall;
   - wall/monotonic disagreement + uncertainty > max_error;
   - `max(monotonic estimate, wall − offset) + uncertainty ≥ expiry` (equality expires).
4. The API (`signal_page`) runs only for ELIGIBLE or PENDING states. It verifies that the projection matches the latest committed audit transition and a fingerprint-checked market event. Then `released()` requires: a mode table, a release row whose checkpoint equals the current checkpoint (otherwise 503), a receipt for the signal, observed mode with the **same session**, both stored readings passing a fence rebuilt from the receipt, **a fresh sync and clock reading passing**, and the stored fence passing at the current reading. Otherwise the result is `INVALIDATED / WRITER_RECEIPT_UNAVAILABLE` with plan and reference withheld.
5. Restart: observed open replaces the epoch and deletes `v2_release` before replay. Replay is bounded at 50,000 events and 20 s. Virtual and observed modes cannot be swapped.

Durable storage is distinct from externally visible eligibility. A committed projection that says "ELIGIBLE" is never served as eligible without the separate post-commit receipt.

## 4. Independent adversarial results (actual writer, SQLite, API)

All 36 cases pass on `625e4f0` (and on `98950e3`, identical trees). Evidence: `evidence/dqa_realtime_writer_*.txt`.

| Required case | Test(s) | Outcome |
|---|---|---|
| Processing starts before expiry, ends after | `..._finishes_after_in_persist` (overrun injected in `_persist`, not `apply` as the implementer did) | No release row. Not actionable. |
| Commit starts before, completes after | `test_release_transaction_commit_crosses_expiry` (release COMMIT lands at expiry) | Not actionable at read |
| Reader during commit and post-commit validation | `test_reader_inside_processing_and_release_transactions_sees_no_eligibility` | In-processing, post-commit-pre-release and release-uncommitted all non-ELIGIBLE. ELIGIBLE only after the release commit. |
| Queue delay | `test_queue_backlog_older_event_never_released` | Withheld |
| Lock contention | `test_lock_contention_on_release_fails_closed` (foreign `BEGIN IMMEDIATE` between diagnostic and release transactions) | `OperationalError`. No receipt. Not actionable. |
| Wall-clock forward steps | `test_small_forward_wall_steps_shorten_window[1µs,900µs]`, `test_wall_step_beyond_error_budget…[±2ms,±1s]` | The window shortens by the step. Beyond the budget the entry is withdrawn. |
| Wall-clock backward steps | `test_any_backward_wall_step_against_fresh_sync_withdraws[−1µs,−900µs]`, `test_backward_wall_step_at_expiry_cannot_extend_window` | **Any** backward step against a fresh read-time sync withdraws, which is stricter than the error budget. Expiry is never extended. |
| Monotonic behaviour | `test_monotonic_regression_withdraws` (10 s back), `test_small_monotonic_regression_within_error_budget_withdraws` (100 µs back, inside the disagreement budget) | Withdrawn in both |
| Transient clock fault during processing | `test_transient_clock_fault_at_processing_finish_withholds` (5 ms wall/monotonic disagreement only at the processing-finish reading) | No release row. Not actionable. |
| Uncertain or expired clock evidence | `…_at_read[untrusted, uncertainty, offset, sync-stale]`, `test_uncertainty_shrinks_window_conservatively`, `test_receipt_ages_out_without_any_new_append` | Withdrawn. Uncertainty of 500 µs shortens the window by exactly 500 µs. A receipt whose sync anchor reaches `max_age` is withdrawn inside the open entry window without any new append. |
| Restart between commit and final disposition | `test_crash_between_commit_and_release_then_restart` (`KeyboardInterrupt` in release), `test_released_entry_withdrawn_on_restart_even_without_close`, `test_restart_never_renews_pre_restart_publication` | Never eligible again. Pre-restart publications cannot acquire receipts. |
| Checkpoint tampering | `test_checkpoint_tamper_detected_against_receipt` | 503 or not actionable |
| Receipt tampering | `test_receipt_tamper_cannot_outlive_current_clock` (forged future sync anchor) | Read-time live clock still expires it |
| Coordinated checkpoint + receipt tampering | `test_coordinated_checkpoint_and_receipt_tamper_bound_by_audit_journal` (an invalidated entry resurrected in both stores) | Refused. The latest committed audit transition disagrees. |
| Journal/checkpoint mismatch | `test_journal_checkpoint_offset_mismatch_is_503` | 503 |
| Replay / rollback | `test_virtual_writer_cannot_reopen_observed_journal…`, archived checkpoint-rollback regression, `test_file_rollback_to_released_state_after_invalidation` | Mode swap refused. A foreign or unbound session is not actionable. **Whole-file rollback → ELIGIBLE** (see RT-DQA-01). |
| Stale-state invalidation | `test_stale_state_invalidation_is_immediately_visible` | INVALIDATED immediately and the reference withheld |
| Concurrent writers and readers | `test_second_writer_fences_first`, `test_concurrent_readers_never_observe_eligible_after_expiry` (3 reader threads × 40 appends across expiry) | Older writer fenced. No reader saw ELIGIBLE at or after expiry. |

No invalid or expired entry became visible as ELIGIBLE through a race, restart, incomplete transaction, clock step or single-store tampering.

## 5. Mutation evidence (writer delta)

`mutate_delta.py --group realtime`: 21 single-substitution mutants on `timing_v2.py`, `publication_v2.py`, `storage.py` and `api_v2.py`. Each runs the implementer's focused suites (`test_phase_05a_writer_integration.py`, `test_collector_v2_handoff.py`, `tests/independent/phase05a_v2/test_checkpoint_delta.py`) and this independent file. Results are in `evidence/mutation_realtime.json`.

| Mutant | Implementer focused suites | Independent (first pass, 34 cases) | Independent (final, 36 cases) |
|---|---|---|---|
| R01 expiry equality not expired | KILLED | KILLED | KILLED |
| R02 wall estimate ignored (monotonic only) | SURVIVED | KILLED | KILLED |
| R03 monotonic estimate ignored (wall only) | SURVIVED | KILLED | KILLED |
| R04 trusted flag ignored | KILLED | KILLED | KILLED |
| R05 monotonic regression ignored | SURVIVED | SURVIVED | KILLED |
| R06 sync max_age ignored | SURVIVED | KILLED | KILLED |
| R07 wall/monotonic disagreement ignored | KILLED | KILLED | KILLED |
| R08 uncertainty not applied to expiry | SURVIVED | KILLED | KILLED |
| R09 processing-finish check skipped | SURVIVED | SURVIVED | KILLED |
| R10 post-commit check skipped | KILLED | KILLED | KILLED |
| R11 prior release not withdrawn at append | KILLED | KILLED | KILLED |
| R12 restart does not withdraw release | KILLED | KILLED | KILLED |
| R13 receipt not bound to checkpoint | SURVIVED | KILLED | KILLED |
| R14 receipt session not checked | SURVIVED | KILLED | KILLED |
| R15 read-time clock recheck skipped | SURVIVED | KILLED | KILLED |
| R16 API ignores receipt | KILLED | KILLED | KILLED |
| R17 API skips committed-transition binding | SURVIVED | KILLED | KILLED |
| R18 release not fenced on staged checkpoint | SURVIVED | KILLED | KILLED |
| R19 writer epoch not verified | KILLED | KILLED | KILLED |
| R20 virtual/observed mode switch allowed | KILLED | KILLED | KILLED |
| R21 previously released entries never renewed nor pruned | KILLED | KILLED | KILLED |

**Totals.** Implementer 10/21. Independent first pass 19/21. R05 and R09 then received targeted tests: `test_small_monotonic_regression_within_error_budget_withdraws` and `test_transient_clock_fault_at_processing_finish_withholds`. Both encode checks the implementation already declares; neither is a new acceptance criterion. Final independent result **21/21**, union **21/21** (`evidence/mutation_realtime_r05_r09.json`).

- R05: a 100 µs monotonic step back is inside the 1 ms disagreement budget, and expiry uses max(wall, monotonic). Removing the regression rule therefore cannot extend the window. It does, however, accept a clock reading the design says to reject. Not equivalent: killed by the new test.
- R09: the post-commit check is never earlier than processing finish, so expiry is still caught. A transient clock-confidence fault at the finish instant is not. Not equivalent: killed by the new test.
- The implementer's focused suites miss 11 of 21. These are the clock-rule mutants (R02, R03, R05, R06, R08, R15) and the receipt/API binding mutants (R13, R14, R17, R18), plus R09. Most of these are covered by the archived and in-tree independent realtime suites, which are not part of the focused set. This supports RT2-IQA-07's next action: adopt `test_dqa_realtime_writer.py` into CI.

## 6. Finding dispositions

| Finding | Previous | Independent verification | Status | Residual |
|---|---|---|---|---|
| RT2-IQA-01 processing/commit deadlines | MEDIUM | Enforced in the actual writer before and after processing and after the diagnostic COMMIT, and again at every read. Overruns injected at processing, persist, commit and release-commit are all withheld. | **CLOSED** (synthetic) | Native timing unmeasured |
| RT2-IQA-02 clock confidence | MEDIUM | Trusted flag, offset, uncertainty, max_age, monotonic regression, wall steps and wall/monotonic disagreement are all enforced at write and read. Equality expires. | **CLOSED** (synthetic) | OS/NTP clock qualification and cross-process trusted-clock distribution **OPEN** (native) |
| RT2-IQA-03 checkpoint integrity | MEDIUM | Archived reproduction is an XPASS. Single-store and coordinated checkpoint+receipt tampering are refused through audit-journal binding. | **CLOSED** for the reported vector | RT-DQA-01 whole-file rollback (LOW) |
| RT2-IQA-04 bounded recovery | LOW | Observed replay is capped at 50,000 events and 20 s, and the cap fails closed. Receipts are withdrawn before replay. | **PARTIAL** | The cap is a refusal, not incremental recovery. A journal >50k events cannot reopen in observed mode (RT-DQA-03). |
| RT2-IQA-05 native integration prerequisites | LOW | A synthetic completeness bridge reaches the actual writer and API. Faults (ACK, 150 ms, incomplete, stale generation) invalidate the served entry and stop the generation. | **PARTIAL** | No native collector→writer path exists (see collector report) |
| RT2-IQA-06 exact-close / predictive caveat | INFO | Unchanged by design | **ACCEPTED** | — |
| RT2-IQA-07 independent regression coverage | LOW | The archive runs in exact CI (292). The in-tree copy is verified identical bar the marker. The delta suite here adds 36 writer cases. | **CLOSED** | Adopt the delta suite into CI |

### New observations

- **RT-DQA-01 (LOW; same class as the declared "authenticated external high-watermark OPEN").** With local write access, restoring a complete earlier copy of the database (journal, checkpoint and receipt together), within the same in-process session and the 5 s window, makes an invalidated entry ELIGIBLE again. This happens even after the writer has closed and withdrawn its receipt in the live file. The API cannot distinguish a coherent older file from the present. Mitigation: an external monotonic high-watermark held outside the database, or by the API process, plus a writer-liveness check.
- **RT-DQA-02 (INFO).** Observed eligibility requires the API to share the writer's in-memory `WriterTiming` session. Any separate-process dashboard always shows `WRITER_RECEIPT_UNAVAILABLE`. That is fail-closed, but it constrains native architecture.
- **RT-DQA-03 (INFO).** `OBSERVED_RECOVERY_EVENTS = 50,000` is a lifetime cap on a journal's event count, not a recovery-time budget. At realistic tick rates an observed journal would become unopenable within hours. Native recovery needs incremental checkpoints.

## 7. Verdicts (Track C)

- **Realtime writer safety: PASS WITH LIMITATIONS.** Synthetic, Linux, controlled clocks. Limitations: RT-DQA-01, native clock and feed unqualified, an in-process-only trusted session, and recovery that is capped rather than incremental.
- **Synthetic integration eligibility: ELIGIBLE WITH LIMITATIONS.** The integrated pin reproduces the dashboard checks locally: 13/13 frontend tests and the Chromium signal-state and snapshot checks against a 23,826-event synthetic v2 journal. Eligibility is synthetic only.
- **Native operational readiness: NO-GO. Actionable signals: BLOCKED.**
