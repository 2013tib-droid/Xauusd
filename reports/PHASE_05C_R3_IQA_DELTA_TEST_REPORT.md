# Phase 05C-R3 independent delta test report

Candidate `0bcc8e0b2422cce642563644fcc24df8ac2c3e3c` (branch `codex/phase-05c-r3-operational-reliability`). The QA branch `claude/phase-05c-r3-independent-qa-i5w6t5` is based directly on the candidate. It adds this report set, `tests/realtime/test_phase_05c_r3_iqa_delta.py` and `tests/realtime/iqa_r3_storage_probe.py`. The candidate implementation is unchanged.

## Environment

The checks ran on Linux. They used a Python 3.12.3 virtual environment with the CI pins from `requirements-data.txt`, `requirements-realtime.txt`, `jsonschema==4.26.0`, `httpx==0.28.1` and `playwright==1.62.0`, plus SQLite 3.45.1 and Node 22.23.5. Chromium was the preinstalled build 1243, passed with `--chromium`. CI downloads build 1234 and runs on Ubuntu with Python 3.12 and Node 22. The first local attempt ran on the image's Python 3.13 without pinned packages: six modules failed to import and `PYTHONTZPATH=''` lacked `tzdata`. That attempt is discarded. All figures below come from the pinned environment. Windows, MT5, Firefox and a live broker were not available.

## Regression and inherited evidence

| Check | Command | Result |
| --- | --- | --- |
| Hosted CI | run 47127018522, job 144326108878 | success, head SHA equals candidate, all steps success |
| Hosted JUnit | artifact 15734087667 downloaded, ZIP SHA-256 equals GitHub digest | 809 tests, 0 failures, 0 errors, 0 skipped |
| JUnit composition | parsed by classname | 742 original (728 + 14 R tick capture), 25 original IQA, 19 R2 remediation, 15 R2 delta IQA, 8 R3 |
| Local Python suite at candidate | `python -m pytest -q tests/ scripts/test_phase_02b_alt2.py` | 809 passed after the dashboard was built. A run before `npm test` built `web/quantlab/dist` failed 4 dashboard tests, as expected when the build is missing. |
| Local Python suite with independent tests | same command on the QA branch | 858 cases: 854 passed, 4 strict xfail |
| R2 reproduction | R2 delta file from `08032f4` against a detached `657f78d` worktree | 3 failed, 12 passed. Same failures as reported: persistent forward step, recurring clock starvation, capacity. |
| Freeze guards | R3 at candidate; R2, R and base at their pinned SHAs | all PASS |
| Dataset commit guard | `python scripts/check_dataset_commit.py` | PASS |
| Parity | `node web/tests/parity.mjs`, `node web/tests/engine_regression.mjs` | PASS, 9 cases, 420 trades, 30,000 bars |
| Fixture freshness | `python web/tests/make_fixture.py` then `git diff --exit-code -- web/tests/` | no diff |
| Web build | `bash web/build.sh` | PASS |
| Dashboard units | `npm ci && npm test --prefix web/quantlab` | 13/13 |
| API smoke | `smoke_phase_05a_iqa.py`, `smoke_phase_05a_latency_v2.py` | 2/2 PASS |
| Browser | `browser.py`, `signal_browser`, `market_data_browser` against the CI fixture servers | 3/3 PASS, including all four viewports |

Assertion integrity: `git diff 08032f4 0bcc8e0 -- tests/` adds only `test_phase_05c_r3_reliability.py`. The original IQA file differs from its authored version (`fbe4252`) only by the three strict-xfail decorators that R2 removed, which the R2 QA already reviewed. The R2 delta assertions and the four R2 IQA reports are byte-identical.

The R3 freeze guard compares the working tree with an allowlist, so it fails on this QA branch because of the added reports and tests. That is expected. It passes at the candidate SHA. The R3 workflow runs only on the candidate branch.

## Independent delta suite

`tests/realtime/test_phase_05c_r3_iqa_delta.py` has 49 cases: 45 pass and 4 are strict xfails. Each strict xfail asserts the required property and was confirmed with `--runxfail` to fail for the stated reason. Three consecutive runs, together with the R3 and R2 delta files, gave 68 passed and 4 xfailed each time. Clock and journal tests use a deterministic simulated wall and monotonic clock with the real `collect` loop and the real SQLite journal. Supervised-path tests subclass `SupervisedBatchAdapter` to take the attestation and slot-budget code paths without spawning a process. Worker tests spawn real child processes.

### Clock trust and attestation

| Test | Result |
| --- | --- |
| `test_one_hour_forward_step_latches_without_progress_or_candles` | PASS. One fault, no further reads, cursor frozen across a second run. |
| `test_backward_500ms_step_between_samples_of_a_poll_latches` | PASS. `CLOCK_REGRESSION`. |
| `test_backward_500ms_step_during_poll_sleep_is_accepted_limitation` | PASS, characterises IQA-R3-04. Not latched; accepted time 500 ms early. |
| `test_cumulative_sub_tolerance_forward_steps_are_unbounded_limitation` | PASS, characterises IQA-R3-04. 15 s drift accepted. |
| `test_reconnect_does_not_clear_latch` | PASS |
| `test_supervised_restart_with_wrong_clock_and_true_reference_stays_latched` | PASS. No `CLOCK_ATTESTED`, no reads. |
| `test_supervised_stale_or_replayed_attestation_is_rejected` | PASS |
| `test_supervised_attestation_cannot_precede_accepted_time` | PASS |
| `test_self_attestation_from_wrong_local_clock_is_accepted_limitation` | PASS, characterises IQA-R3-03 |
| `test_valid_attestation_restores_and_repeated_fault_relatches` | PASS |
| `test_clock_step_immediately_before_publication_commits_nothing` | PASS |
| `test_worker_is_not_reconnected_while_latched` | PASS. One connect only. Also evidences IQA-R3-09. |
| `test_latch_write_is_atomic_with_fault_evidence_under_process_death[before,after]` | PASS. `os._exit` inside the transaction leaves neither fault nor latch. |
| `test_trusted_utc_must_carry_an_explicit_utc_offset` | PASS. Naive and +07:00 rejected. |
| `test_capture_cli_requires_trusted_utc_and_evidence` | PASS |
| `test_in_process_restart_without_attestation_accepts_stepped_clock_limitation` | PASS, characterises IQA-R3-08 |

### Recovery capacity, fairness and boundedness on SQLite

| Test | Result |
| --- | --- |
| `test_four_slot_policy_service_rate_matches_arrival_rate` | PASS. Polls 601–1,200: 3.00 attempts and 1.00 exhaustion per arriving interval, active 180, deferred 0. |
| `test_mixed_failures_book_attempts_and_preserve_rates` | PASS |
| `test_repeatedly_failing_oldest_interval_cannot_starve_later_work` | PASS. Oldest picked exactly 3 times and EXHAUSTED/UNVERIFIED; 300 or more later intervals received first attempts. |
| `test_deferred_backlog_drains_oldest_first_when_service_exceeds_arrival` | PASS. A 200 + 200 burst drains; first attempts in start order. |
| `test_active_bound_and_no_idle_capacity_while_deferred_exists` | PASS |
| `test_restart_during_backoff_preserves_due_time_and_deferred_state` | PASS |
| `test_exhaustion_never_implies_completeness_and_recovered_ticks_are_quarantined` | PASS. `RECOVERED` and `LATE_TICK` quality marks. |
| `test_global_clock_fault_during_recovery_does_not_book_an_attempt` | PASS. `global_recovery` true. |
| `test_shutdown_during_recovery_must_not_consume_interval_attempt` | XFAIL strict, IQA-R3-05 |

The cap matters to throughput. With the default policy an interval is in flight for at least 120 s, so steady state needs about 180 active intervals. A cap below that limits service to cap/120 per second, and the backlog then cannot drain. The production cap of 1,024 is adequate. Tests that lower the cap for speed keep it at 200 where draining is asserted.

### Storage, locking and replay

| Test | Result |
| --- | --- |
| `test_scheduler_queries_use_partial_indexes_not_table_scans` | PASS. First, active and deferred selection use `recovery_first`, `recovery_active` and `recovery_deferred`. The fullness check is a covering scan of `recovery_active` bounded by `OFFSET 1023`. No temp B-tree. |
| `test_large_deferred_backlog_keeps_restart_and_scheduling_bounded` | PASS. 100,000 deferred rows. |
| `test_disk_exhaustion_fails_closed_with_consistent_journal` | PASS. `SQLITE_FULL` propagates; integrity ok; contiguous input IDs; replay succeeds. |
| `test_database_lock_fails_closed_without_partial_input` | PASS. Lock timeout after about 5 s; no new input. |
| `test_replay_reconstructs_trust_and_deferred_state` | PASS. `coverage_intervals` and `clock_trust` identical after replay. |

The bounded probe `PYTHONPATH=. python tests/realtime/iqa_r3_storage_probe.py 1800 0,4` measured the following on local disk. The 30-day figures extrapolate the measured slope at one poll per second.

| Workload | Bytes per poll | 30-day projection | Payload share | WAL | Slowest poll |
| --- | --- | --- | --- | --- | --- |
| Empty replies, four slots | 1,101 | 2.85 GB | 54% | 4.2 MB | 13 ms |
| 4 ticks/s, four slots | 13,808 | 35.8 GB | 64% | 4.2 MB | 41 ms |

| Deferred rows | File | Open | Select p50 / p99 | Recover p50 / p99 | Exhaust + promote p50 | `recovery_metrics` | Coalesced view |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10,000 | 1.2 MB | 1.5 ms | 15 / 59 µs | 0.30 / 0.98 ms | 0.32 ms | 4 ms | 19 ms |
| 100,000 | 10.2 MB | 0.9 ms | 15 / 75 µs | 0.33 / 0.74 ms | 0.35 ms | 44 ms | 0.31 s |
| 1,000,000 | 100 MB | 1.0 ms | 15 / 56 µs | 0.37 / 1.34 ms | 0.39 ms | 0.42 s | 2.06 s |

Scheduling cost is independent of backlog size. Interval rows cost about 100 bytes each with their indexes. The reported 9,503,646-row overload case would therefore need roughly 1 GB for scheduling state alone. Monitoring aggregates are full scans.

### Worker containment (Linux, spawned processes)

| Test | Result |
| --- | --- |
| `test_hostile_transport_is_contained_and_worker_replaced[1-SDK_INTERRUPTED_IPC]` | PASS. Partial frame, then child death. |
| `[2-SDK_INTERRUPTED_IPC]` | PASS. Frame header above 8 MiB. |
| `[3-SDK_INTERRUPTED_IPC]` | PASS. Non-pickle bytes. |
| `[5-SDK_STALE_REPLY]` | PASS. Earlier token on the pipe. |
| `[7-SDK_TIMEOUT]` | PASS. C `sleep(60)` through `ctypes.PyDLL`, holding the child GIL. |
| `test_oversized_result_is_refused_without_replacing_worker` | PASS. `SDK_REPLY_LIMIT`; worker kept. |
| `test_worker_startup_failure_is_bounded` | PASS |
| `test_restart_budget_never_replenishes_after_success_limitation` | PASS, characterises IQA-R3-02 |
| `test_structurally_malformed_reply_is_a_transport_failure` | XFAIL strict, IQA-R3-06. `ValueError: not enough values to unpack`. |
| `test_unknown_reply_status_is_rejected` | XFAIL strict, IQA-R3-06. Value returned as success. |
| `test_parent_death_reaps_worker_blocked_in_gil_holding_call` | PASS. Supervisor SIGKILL; child gone or zombie within 5 s. |
| `test_stop_during_gil_holding_call_is_bounded` | PASS |
| `test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts` | XFAIL strict, IQA-R3-01. Recovery failures `[None, None, None, 'SDK_TIMEOUT'] x 4`, then `SDK_RESTART_EXHAUSTED`. |

Supporting probe (scratch, real spawned worker, real `collect`, one-second cadence, 30 s cap):

| SDK recovery latency | Commit latency | Outcome |
| --- | --- | --- |
| 120 ms | 20 ms | 32 recoveries in 12 s, no timeout |
| 120 ms | 50 ms | exhausted in 19.5 s |
| 130 ms | 30 ms | exhausted in 19.5 s |
| 140 ms | 20 ms | exhausted in 19.4 s |
| 145 ms | 0 ms | no timeout in 12 s (fast tmp storage) |
| 100 ms | 0 ms, 50 ms sleep slices | one `SDK_TIMEOUT` under fast polling in 14 s |

### Cross-component combinations

| Test | Result |
| --- | --- |
| `test_clock_step_with_worker_timeout_books_no_attempt_and_latches` | PASS |
| `test_clock_step_during_reconnect_storm_is_detected_on_reconnection` | PASS. Six failed connects, then `CLOCK_*`. |
| `test_recovery_saturation_with_worker_replacement_keeps_bounds` | PASS. Cap 6, every third read times out. |
| `test_database_full_during_worker_replacement_fails_closed` | PASS |
| `test_restart_with_untrusted_clock_and_deferred_backlog` | PASS. Wrong clock keeps the latch; valid attestation resumes at the oldest interval. |
| Shutdown while capture and recovery pending | Covered by `test_stop_during_gil_holding_call_is_bounded` and IQA-R3-05 |

Previously verified properties are preserved. The same-millisecond ambiguity and atomic replay publication assertions from the R2 delta file pass unchanged at the candidate.

## Not verified

Native Windows process, Job Object and MT5 behaviour; live connectivity; the independent UTC source on the target host; power-loss durability; Firefox; actual tick completeness; provider qualification; historical validation; Owner UAT; profitability; production readiness.
