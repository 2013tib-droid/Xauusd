# XAUUSD Phase 05C collector residuals — independent delta QA (Track D)

> **Ringkasan (ID).** R51-IQA-01/02/03 terverifikasi tertutup di kode kolektor. Kegagalan *acknowledgement* kini diklasifikasikan (`CAPTURE_ACK_FAILED`) dan menghentikan sesi. Klien lama tidak lagi bisa mengekspor jurnal yang dikarantina. Commit *recovery* tunduk pada tenggat capture. Ketiga karakterisasi arsip kini gagal, artinya cacatnya sudah tidak muncul lagi, dan tiga mutan yang mengembalikannya terbunuh oleh tes implementer. Kontrak serah-terima kolektor→v2 hanya berupa kontrak *standalone*: kolektor sendiri belum menghasilkan bukti per menit, dan kandidat terintegrasi tidak memuat kolektor 05C sama sekali. Tenggat 150 ms dan penghentian sesi *fail-closed* tidak berubah. DC-IQA-01: lihat §4. Perbandingan terkendali di host yang sama sudah dijalankan, tetapi DC-IQA-01 tetap **OPEN** karena bukti host target (Windows/MT5) tidak ada.

| Item | Value |
|---|---|
| Collector contract candidate | `a417d0cb0945ba11b04ba76b96ef78ad89a9e318` (`codex/coordinated-collector`) |
| Collector implementation | byte-identical to `6e2608d3606c370e38e149f414faf08a1bebf0f1` (a417d0c adds only `v2_handoff.py`, its test and a workflow) |
| R5.1 baseline for DC-IQA-01 | `69b45062ebb8b615b46f200c28a078e71b4e503c` (source of the prior 3/7,642 observation) |
| Archived R5.1 independent suite | `3239619:qa/phase_05c_r5_1_iqa` (26/26 SHA-256 verified) |

## 1. Pins and CI

- `git log 69b4506..a417d0c`: `9023a40` (reply handoff, recovery publication deadline), `82f5177`, `d054c28`, `6e2608d`, `3fd824e` (handoff contract), `d5393db`, `a417d0c` (CI only).
- Hosted [47657538542](https://github.com/2013tib-droid/Xauusd/actions/runs/47657538542): `head_sha=a417d0c…`, job `handoff` success, **8 passed**. That job covers only the contract cases. The collector regression was run here locally: `tests/realtime/test_phase_05c_*.py` + handoff gives **184 passed, 5 skipped** at `a417d0c`, after building the dashboard assets the API tests need. Without the build, 4 tests fail with a missing `dist/` directory. That is environmental.
- **Standalone versus end-to-end.** `xauusd/realtime/market_data/v2_handoff.py` is a pure validator. No collector module (`tick_capture`, `sdk_worker`, `tick_journal`) produces `MinuteEvidence`. `append_collector_minute` (realtime `adapters_v2.py`) is reached only from tests. The integrated pin `98950e3` contains **only** `v2_handoff.py` from `market_data`, and none of the 05C collector. So no end-to-end collector→writer integration exists in any audited pin (DQA-C-01, INFO, already declared as "native bridge OPEN").

## 2. R51 residuals

The archived R5.1 IQA suite encodes the three R51 findings as *characterization* tests, which pass while the defect reproduces.

| Pin | Result | Failing nodes |
|---|---|---|
| `69b4506` (R5.1, prior IQA) | 69 passed (recorded at `7428e84`) | — |
| `6e2608d` | 3 failed, 66 passed | the three R51 characterizations |
| `a417d0c` | 3 failed, 67 passed | the three R51 characterizations |

The failure reasons were checked, so these are not environment errors:
- `test_ack_write_lock_contention_leaves_timely_batch_quarantined`: no raw `OperationalError` now. `CaptureAckFailed("CAPTURE_ACK_FAILED")` is raised from the lock error.
- `test_ack_lock_contention_escapes_collector_without_fault`: the collector logs `collector_stopped reason=CAPTURE_ACK_FAILED` and stops (returns False). While the competing lock persists, the FAULT cannot be written and is logged as `publication_fault_not_recorded`. The batch stays quarantined.
- `test_pre_r51_replay_exports_quarantined_journal`: the R5 tree's replay now aborts with `TypeError: unexpected keyword argument 'publication_unconfirmed'`. The quarantine marker is written atomically with the staged payload into `settings`.

Targeted mutants on `a417d0c` (private copies):

| Mutant | Implementer `test_phase_05c_r5_1_publication.py` | Archived R5.1 IQA |
|---|---|---|
| C1 recovery publication without capture deadline (R51-IQA-03) | **KILLED** | 2 characterizations fail |
| C2 ack failure left unclassified (R51-IQA-01) | **KILLED** | 69 passed: the R51-01 characterization reproduces again |
| C3 legacy-replay marker not staged (R51-IQA-02) | **KILLED** | 2 characterizations fail |

| Finding | Status | Residual |
|---|---|---|
| R51-IQA-01 ack failure unclassified (LOW) | **CLOSED** | INFO: under persistent lock contention the cause is only logged, not durable. The batch remains quarantined and fail-closed. |
| R51-IQA-02 legacy export of quarantined journal (LOW) | **CLOSED** for journals staged or reopened by remediated code | INFO: (a) the refusal is an incidental `TypeError`, not an explicit message; (b) a quarantine created by pre-fix R5.1 code and never reopened by remediated code can still be exported by an R5 client, so deployment control remains |
| R51-IQA-03 recovery commits lack publication deadline (INFO) | **CLOSED** | Failure-only RECOVERY rows (no pages) are still committed without a deadline. That is acceptable because they publish nothing. |

## 3. Collector → v2 handoff contract (synthetic, standalone)

Independent probes (`scripts/coordinated_delta_iqa/collector/test_dqa_handoff_contract.py`): **20 passed** on `a417d0c` and on `98950e3`.

| Property | Result |
|---|---|
| Monotonic timestamps | Duplicate or decreasing event times are rejected |
| Completeness heartbeat | One accepted minute advances the watermark by exactly one minute. Through the writer, one HEARTBEAT is committed after the buffered quotes (implementer test re-run). |
| Missing events / minutes | Count mismatch, skipped minute, sequence gap within or across minutes, and events outside the minute are all rejected |
| Duplicate events | Duplicate sequence rejected. Replay of an accepted minute rejected. |
| Recovery timeout | `recovery_elapsed_ns` = 149,999,999 accepted. 150,000,000, negative or non-int give `RECOVERY_SESSION_LOST`. |
| Acknowledgement failure | `acknowledged` must be exactly `True` (a truthy `1` is refused) |
| Publication fencing | In the writer, a fault commits a FAULT event, invalidates the served entry and withholds the reference (implementer test re-run, `test_collector_fault_stops_actual_writer_projection`) |
| Replay refusal | Any fault seals the generation, and every later call raises `SESSION_STOPPED`. A stale generation is refused. |
| Empty minute | **Not representable.** `expected_count` must be ≥1, so a quiet minute stops the session (DQA-C-02, INFO, a design input for the native bridge). |

The 150 ms recovery deadline (`RECOVERY_TIMEOUT = 0.15` in `sdk_worker`, and `< 150_000_000` in the contract) and the single-timeout `RECOVERY_SESSION_LOST` stop are unchanged.

## 4. DC-IQA-01 controlled same-host comparison

The protocol (`scripts/coordinated_delta_iqa/collector/PROTOCOL.md`) was written and hashed before the first trial (`evidence/dc_protocol_predeclared.sha256`). Arms: **B** = `69b4506`, **C** = `a417d0c`. The workload is the same in both arms: 130 ms SDK recovery read, 30 ms per RECOVERY commit, 400-interval backlog, 25 s session, real spawned supervised worker and a 150 ms deadline. Both arms use the same host, venv and temp filesystem. Trials are paired, with the order randomized (seed 20261206) inside each pair. Condition **L** ran concurrently with the independent mutation harness (2 jobs). Condition **I** ran after the harness finished. No trial was excluded or re-run.

Results (`evidence/dc/summary.json`; per-trial records in `evidence/dc/{L,I}/`; every miss line in `evidence/dc/deadline_misses.txt`):

| Condition / arm | Trials | Failed sessions | Recovery calls | Deadline misses | p50 ms | p99 ms | max ms (successful) | Worst margin to 150 ms |
|---|---|---|---|---|---|---|---|---|
| L, B `69b4506` | 20 | 1 | 1,875 | 1 (162.2 ms) | 130.90 | 134.60 | 139.68 | 10.32 |
| L, C `a417d0c` | 20 | **2** | 1,883 | **2** (150.1, 173.0 ms) | 130.48 | 135.13 | 141.53 | 8.47 |
| I, B `69b4506` | 20 | 0 | 1,957 | 0 | 131.01 | 132.36 | 146.85 | 3.15 |
| I, C `a417d0c` | 20 | 0 | 1,957 | 0 | 130.83 | 132.27 | 135.91 | 14.09 |

- Every miss stopped the session with `collector_stopped reason=RECOVERY_SESSION_LOST`. That is the intended fail-closed behavior, and no published entry resulted.
- Under load, the C miss at 150.1 ms had `worker_started_ns` ≈ 51 ms. The worker was dispatched late, so the time was spent in scheduling, not inside the SDK read. The other two misses (B 162 ms, C 173 ms) also come from a delayed or slow worker under contention.
- The L-condition difference (1 vs 2 misses in about 1,880 calls each) is not significant: two-sided Fisher exact p = 1.0. Pooled under load, 3/3,758 calls missed (0.08%). The prior archived observation was 3/7,642 (0.04%).
- The successful-call tail is close in both arms. The idle worst margin of 3.15 ms (arm B) shows how little headroom a 130 ms read leaves under a 150 ms deadline, even on an idle host.

### Disposition

Under the predeclared rule this is **NO CONCLUSIVE DIFFERENCE**. Under load, C has more misses and a higher p99. Idle, misses are equal (0) and C's p99 is lower. Neither direction holds in both conditions.

- The remediation does **not** demonstrably improve recovery availability on this host. It also does not demonstrably regress it.
- On this synthetic workload, about 7.5% of loaded sessions end by the fail-closed stop (3/40 per arm pooled), against 0/40 idle. Each stop is safe, but it is an availability loss, which is exactly the residual DC-IQA-01 describes.
- **DC-IQA-01 remains OPEN.** Closing it requires recovery-latency evidence (p50/p99/max, misses per session) from the target Windows/MT5 host under an authorized session. Linux synthetic timing cannot stand in for it.
- The 150 ms deadline and the single-timeout stop were not changed, and no relaxation is recommended. If target-host evidence shows the same tail, the remedy belongs in recovery design: smaller recovery reads, or resumable recovery after a clean stop. It does not belong in widening the deadline.

## 5. Verdicts (Track D)

- **Collector safety: PASS WITH LIMITATIONS.** The R51 fixes are verified. Fail-closed publication, quarantine and the stop are preserved, and the 150 ms deadline is unchanged. Limitations: logged-only fault under persistent lock contention, legacy-only quarantines and Linux only.
- **Collector availability: OPEN (DC-IQA-01).** See §4. No target-host evidence exists.
- **Native Windows/MT5 readiness: NOT CLAIMED / NO-GO.**
