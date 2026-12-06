# XAUUSD collector timing and R5.1 remediation

## References

- Dashboard/collector baseline `codex/xauusd-dashboard-integration-qa` at `69b45062ebb8b615b46f200c28a078e71b4e503c`.
- Independent timing evidence at `7428e8467bc20074aa76d17fb9c7afaa684e6bdf` and original R5.1 audit at `3239619552f46b4cafcc2a5932fd6403c01cf011`.
- Characterization commit `9023a40e7ade3d7e21275eb884609c2fd724f1b2`. Final branch `codex/xauusd-final-collector` at `6e2608d3606c370e38e149f414faf08a1bebf0f1`. Final follow-ups harden reopen of legacy quarantines, preserve the test's existing queue interface and improve deterministic checks. The fresh-journal timed hot path is unchanged between these SHAs.

## Engineering changes

The supervisor reuses one I/O thread per spawned SDK generation. Each bounded request and its reply still use private completion state. This removes thread creation and per-call join from the recovery deadline path. The supervisor measures the unchanged 150 ms absolute deadline using integer monotonic nanoseconds and rejects late or stale replies. Worker timestamps remain diagnostics. A genuinely missed recovery deadline terminates the worker and capture session, records SDK_TIMEOUT recovery evidence with no pages and attempts the RECOVERY_SESSION_LOST fault under the existing clock and storage guards.

The deterministic regression drives the operational path with an injected timeout, checks both fault reasons, asserts no recovery pages or cursor/seal advance from the failed read, and replays the resulting journal. Existing real spawned worker probes test delayed delivery after timely worker completion, worker kill, shutdown, and stale replies. The empirical trial independently keeps the 130 ms synthetic SDK delay, 30 ms injected commit latency, 400 seeded one-second backlog intervals and up to 25 seconds per session. Each miss is recorded once. There is no retry of failed trials.

## R5.1 residual findings

| Finding | Baseline reproduction | Acceptance evidence and residuals |
|---|---|---|
| R51-IQA-01 | Real SQLite write contention in the acknowledgment window escaped as an unclassified OperationalError. | The acknowledgment error now produces CAPTURE_ACK_FAILED. A real competing connection that releases before safe stop allows a durable FAULT while retaining the marker and replay refusal. With a persistent lock, safe stop logs the failed FAULT attempt and the journal stays quarantined. There is no in-place marker clearance. |
| R51-IQA-02 | The exact pre-R5.1 source at 4bd69794a792ead5ed370f341908aa7bd6c6b0c4 exported a quarantined source. | The same archived reader now refuses a newly quarantined source and creates no replay output. The legacy refusal setting and marker commit together and clear together on a successful acknowledgment. Existing R5.1 quarantines acquire the refusal setting on reopen by the new writer. An old reader on an untouched old copy, and direct reads of raw tables, remain outside the application guarantee. |
| R51-IQA-03 | The monitored source passed no deadline to successful recovery publication. | Operational recovery forwards the absolute capture watchdog deadline. Deterministic injection before COMMIT verifies rollback, unchanged state and replayability. Injection during COMMIT verifies unchanged cursor/seal, diagnostics concealed and replay refused. A SQLite COMMIT already in flight may finish after the physical deadline. The persisted marker blocks eligibility when confirmation misses the deadline. |

The three original characterization checks passed on the baseline. The unchanged archived suite on the first remediation candidate had 66 passes and exactly three failed characterization assertions reflecting the changed acknowledgment and legacy export behavior. The three corresponding acceptance probes passed, including executing the archived R5 reader. All 26 archived checksums passed. Mutations removing the legacy refusal setting and removing the collector's recovery deadline propagation were caught by the new tests. Independent QA closure remains pending.

## Linux synthetic timing

The archived four-vCPU result was 3 failed sessions in 80 trials, with 3 misses in 7,642 logged recovery calls. Two misses had worker serialization before deadline. The archived maximum successful latency was 145.68 ms. The worst missed-call observation was 185.45 ms.

The predeclared Cloud campaign used 80 trials over one mutation-harness run, 15 idle trials, 12 each with 2 and 4 CPU loops, 12 with 4 nice-19 loops, 8 with 8 loops, and 20 mixed CPU/SQLite/Node trials. Host details were Linux x86-64, Python 3.12.14, CPU affinity 0–2 and cgroup quota equivalent to **2 CPUs**. Additional engineering verification overlapped the earlier loaded conditions. The mixed workload included a local ASGI test that could stall under the restricted network namespace. The final driver uses the deterministic SQL transaction workload directly to keep both loops active. The campaign is comparable in shape and configured deadlines. The different host quota, competing work and early session stops prevent a like-for-like claim of improved availability. Counts represent logged recovery replies and deadline misses. Latencies use nearest-rank percentiles over successful replies. Timely serialization is a synthetic diagnostic and does not authorize reply acceptance.

| Condition | Trials | Stops | Recovery calls | Misses | Timely serialization | p50 ms | p95 ms | p99 ms | Max success ms | Max miss ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| mutation | 1 | 1 | 87 | 1 | 0 | 130.531 | 137.983 | 142.470 | 142.470 | 169.062 |
| busy2 | 12 | 12 | 81 | 12 | 1 | 131.089 | 139.598 | 146.708 | 146.708 | 173.561 |
| busy4 | 12 | 12 | 49 | 12 | 2 | 133.772 | 140.072 | 145.299 | 145.299 | 175.769 |
| busy4nice19 | 12 | 12 | 37 | 12 | 3 | 131.239 | 148.415 | 148.883 | 148.883 | 171.070 |
| busy8 | 8 | 8 | 20 | 8 | 2 | 134.116 | 142.997 | 142.997 | 142.997 | 174.406 |
| mixed2 | 20 | 13 | 865 | 13 | 3 | 130.565 | 136.212 | 143.818 | 149.854 | 171.927 |
| idle | 15 | 0 | 1467 | 0 | 0 | 130.600 | 132.867 | 138.058 | 142.827 | - |
| Total | 80 | 58 | 2606 | 58 | 11 | 130.598 | 135.156 | 141.292 | 149.854 | 175.769 |

The complete per-trial results include each exit code, call count and latency summary. All 15 idle trials completed within the deadline. Eleven of the 58 total misses had worker serialization before the deadline. The other misses lacked evidence of timely serialization. Each of the 58 misses stopped its session, which reduced the call count relative to independent QA.

[All 80 trials](xauusd_final_remediation/collector_trials.txt)

## Same-host spot comparison

After the campaign, one baseline and one exact final-SHA trial ran idle and with two ordinary CPU loops on the same Cloud machine. Both baseline trials and the final two-loop trial passed. The exact final idle spot trial stopped when the worker had yet to finish by the deadline. The supervisor observed that miss at 176.627 ms. These four samples were recorded separately from the 80-trial campaign and do not estimate an availability rate.

[All four spot trials](xauusd_final_remediation/collector_paired_trials.txt)


## Final candidate verification

Hosted run [47642727213](https://github.com/2013tib-droid/Xauusd/actions/runs/47642727213) tested final SHA `6e2608d3606c370e38e149f414faf08a1bebf0f1`. It passed 895 Python tests with 5 inherited skips and 0 xfails, 13 frontend unit tests, Python/JavaScript parity, fixture regeneration, dataset guard, R5 archived hash verification, and all four Chromium flows. Earlier hosted runs 47642161174 and 47642448899 caught two fixture issues. Run 47642520994 still caught the stale-reply queue interface issue, which the final SHA fixes while preserving the original regression assertion.

Target Windows/MT5 latency, Windows Job Object cleanup, broker behavior, real tick density and storage margins remain unverified. Linux descendant containment and the previously documented clock trust envelope remain separate limitations. The fail-closed stop policy is retained. DC-IQA-01 availability remains open pending controlled independent timing evidence.

[Independent timing evidence](https://github.com/2013tib-droid/Xauusd/tree/7428e8467bc20074aa76d17fb9c7afaa684e6bdf/reports/xauusd_integration_iqa/evidence/sdk_timeout) · [Original R5.1 QA](https://github.com/2013tib-droid/Xauusd/blob/3239619552f46b4cafcc2a5932fd6403c01cf011/reports/PHASE_05C_R5_1_INDEPENDENT_QA.md)
