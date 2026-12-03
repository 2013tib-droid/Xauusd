# Phase 05C-R3 diagnostic pilot readiness

**Readiness to prepare a separately authorized, time-bounded, diagnostic-only live market-data pilot: NOT READY.**

This is separate from engineering approval, which is withheld ([IQA report](PHASE_05C_R3_IQA_REPORT.md)). It is also separate from production readiness, which was not assessed. Nothing here authorizes a pilot. No pilot was started, no infrastructure was provisioned and no trading was enabled.

> **Ringkasan (ID).** Pilot hanya untuk observasi data pasar: akun demo, tanpa sinyal yang bisa dieksekusi, tanpa order, tanpa modal sungguhan. Sebelum persiapan boleh dimulai, IQA-R3-01 harus diperbaiki dan diuji ulang secara independen. Setelah itu seluruh prasyarat wajib di bawah harus dipenuhi dan dibuktikan di Windows yang sebenarnya.

## Blocking engineering item

| ID | Why it blocks | Exit criterion |
| --- | --- | --- |
| IQA-R3-01 | Within the qualified per-read deadline, normal SDK and commit latency make the collector exhaust its restarts and stop in about 20 s. A pilot under those conditions would measure the collector's own failure rather than the market data. | Remediated. `test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts` passes without the xfail. Independent delta re-test passes. |

IQA-R3-02 is strongly recommended before the pilot. Otherwise the pilot duration must be planned around a collector that stops after its fourth transport failure. Each such stop requires a fresh attestation and restart.

## Mandatory prerequisites

1. **Native Windows smoke tests**, run on the actual pilot host and recorded as evidence:
   - Spawned worker start-up and connect under the 10 s deadline.
   - Job Object attachment. Kill-on-close removes the worker after a hard kill of the parent, verified in Task Manager or with `Get-Process`.
   - Timeout, terminate and replacement against a deliberately blocked synthetic SDK.
   - Shutdown with Ctrl+C and SIGTERM equivalents.
   - The effect of worker replacement on the MT5 terminal process.
   - Measured p50, p99 and maximum for recovery-read latency and journal commit latency. They must satisfy 4·p99(read) + 3·p99(commit) < 0.6 s with margin, or the remediated policy must make this irrelevant.
2. **MT5 connectivity smoke test, read-only.**
   - Use a dedicated MT5 installation that is not the operator's manual-trading terminal.
   - "Algo Trading" and Python trading must be disabled, so `tradeapi_disabled` is true. The collector refuses otherwise.
   - Confirm `MT5_ACCOUNT_MODE_MISMATCH` against a real account.
3. **Demo account only.** Launch with `--environment 'DEMO LIVE'` only. The CLI also accepts `LIVE`, which binds a real account, and that is excluded from the pilot by procedure. Record login and server.
4. **Read-only integration.**
   - The collector and its journal stay outside Git and outside every execution, dashboard and strategy path. The existing cross-schema rejection tests already cover this.
   - Use no `--reconcile-bid` unless its native-bar reads have also passed the Windows smoke test.
5. **Independent UTC attestation.**
   - A written, tested launcher samples a named independent SNTP source, for example `w32tm /stripchart /computer:<server> /samples:3 /dataonly` or an equivalent SNTP client. It records server, offset and round-trip time in `--clock-evidence`.
   - It passes `--trusted-utc` with an explicit `Z` and starts the collector within a measured margin of the 2 s tolerance, Python start-up included.
   - The host clock itself is never used as the reference.
   - Re-attest at each start and at least daily.
6. **Clock offset monitoring.** An external check of host offset against the independent source runs at least every 5 minutes. Sub-2 s steps and cumulative drift are not detected in-process (IQA-R3-04).
7. **Storage and resource monitoring.**
   - Use a dedicated volume or quota.
   - Budget at least 15 KB per poll-second for a 4 tick/s regime, about 1.3 GB per 24 h of one-second polls, plus WAL and replay copies. Re-measure on the host.
   - Monitor free space, journal and WAL size, process RSS and handle count, and worker restart count from the logs.
   - Monitor `clock_trust`, `coverage_intervals` status counts and the last `inputs` timestamp with a read-only SQL monitor, preferably against a backup. Avoid frequent full-scan aggregates on the live file (IQA-R3-09).
8. **Explicit duration and stop conditions.** Set a fixed maximum duration in calendar days, not open-ended. Stop the pilot immediately, and do not auto-restart, when any of these occurs:
   - Any `CLOCK_*` fault or `clock_trust = UNTRUSTED`.
   - External offset above 1 s.
   - `SDK_RESTART_EXHAUSTED` or a non-zero collector exit.
   - Free space below the agreed threshold, at least 20% of the volume or 10 GB, whichever is larger.
   - `SQLITE_FULL`, a lock timeout or an integrity-check failure.
   - Any sign of order capability, account mode change, `MT5_ACCOUNT_CHANGED` or `MT5_PYTHON_TRADING_ENABLED`.
   - No new input for more than 5 minutes during market hours.
   - Deferred recovery intervals present for more than 1 hour.
9. **No executable signals.** Pilot data feeds no strategy, signal, briefing or dashboard decision path. Every interval stays `UNVERIFIED`, and recovered observations stay diagnostic.
10. **No order placement and no real capital.** The pilot must not change the manual-trading workflow or account in any way. TRADING_PLAN §8 validation still runs in its own order: backtest, then demo, then live at 0.25%, then full risk. A market-data pilot advances none of those stages.

## What the pilot can and cannot establish

It can measure terminal latency, worker stability, attestation practicality, storage growth and observed coverage behaviour on the target host. It cannot establish actual tick completeness, provider qualification, strategy validity or profitability. Those stay unverified whatever the pilot outcome.

## Production improvements (not pilot blockers)

- An in-process second time source.
- Journal-level attestation enforcement (IQA-R3-08).
- Uniform reply validation (IQA-R3-06).
- Booking no attempt on shutdown (IQA-R3-05).
- Compaction of redundant overlap payloads and retention policy (IQA-R3-07).
- Surfaced degraded-mode status and exit-on-latch (IQA-R3-09).
- Power-loss durability.
- Windows replace semantics for replay publication.
