# Phase 05C-R3 final operational reliability delta independent QA

**Overall engineering verdict: FAIL. Independent approval withheld.**

> **Ringkasan (ID).** R3 memperbaiki dua dari tiga blocker R2 secara terverifikasi: latch jam kini persisten dan atomik, dan fault jam global tidak lagi memakan jatah retry per interval. Kebijakan empat slot terbukti mampu melayani beban default di SQLite (3,00 attempt per interval, 0 first-retry terlambat). Namun kolektor produksi menerbitkan deadline sisa-anggaran yang lebih pendek dari latensi baca. Pada baca recovery 120–140 ms (masih di bawah deadline 150 ms) dan commit SQLite 20–50 ms, kolektor menghentikan dirinya sendiri dalam ±19,5 detik (IQA-R3-01). Budget restart (4) juga tidak pernah pulih selama proses berjalan (IQA-R3-02). Gate kapasitas recovery gagal, sehingga verdict keseluruhan FAIL. Tidak ada data yang dipalsukan; semua kegagalan bersifat fail-closed. Pilot diagnostik belum siap dipersiapkan sampai IQA-R3-01 diperbaiki dan diuji ulang secara independen.

| Item | Value |
| --- | --- |
| Repository | `2013tib-droid/Xauusd`, GitHub ID 1321796175 |
| Candidate | `0bcc8e0b2422cce642563644fcc24df8ac2c3e3c` on `codex/phase-05c-r3-operational-reliability` |
| Lineage | `0bcc8e0` → `cbe5f70` → `08032f4` (R2 IQA) → `657f78d` (failed R2), single parents, no merges |
| Changed scope | 16 files, +1,298 / −29 against `08032f4`, all inside the R3 allowlist |
| QA branch | `claude/phase-05c-r3-independent-qa-i5w6t5`, based on the candidate. The harness assigned it in place of the requested `claude/phase-05c-r3-independent-qa`. |
| Hosted CI | run [47127018522](https://github.com/2013tib-droid/Xauusd/actions/runs/47127018522), push, success, head SHA = candidate |
| Hosted JUnit | artifact 15734087667, ZIP SHA-256 `cee9a414…1494` = GitHub digest; 809 tests, 0 failures/errors/skips |
| Local suite | 809/809 at candidate (pinned Python 3.12 environment). 49 independent delta cases: 45 pass, 4 strict xfail. |

## Finding resolution

| Finding | Resolution | Independent result |
| --- | --- | --- |
| IQA-R2-01 | VERIFIED RESOLVED | The unchanged assertion fails at R2 and passes at R3. The latch survives reconnect, in-process and supervised restart, worker replacement and reconnect storms. Stale, replayed and mismatched attestations are refused. Limitations are IQA-R3-03, IQA-R3-04 and IQA-R3-08. |
| IQA-R2-02 | PARTIALLY RESOLVED | Overdue first retries fall from 231 to 0 and admission is bounded. The four-slot schedule delivers 3.00 attempts per arrival on SQLite. The collector that implements it terminates under in-deadline latency (IQA-R3-01) and its restart budget never replenishes (IQA-R3-02). |
| IQA-R2-03 | VERIFIED RESOLVED | Clock faults suspend recovery globally and book no attempt, including when combined with a worker timeout. A failing oldest interval exhausts after three attempts while later work proceeds. |
| IQA-R2-L01 | RESOLVED IN LINUX SYNTHETIC SCOPE | The deadline is external to the blocked call. Kill escalation, stale-token rejection, frame limits and parent-death cleanup were demonstrated, including for a GIL-holding C call. Windows is not verified. |

## Provenance and protected scope

`git rev-parse origin/codex/phase-05c-r3-operational-reliability` equals the candidate. Its first parent `cbe5f70` has the sole parent `08032f4`, whose sole parent is `657f78d`. `git diff 08032f4 0bcc8e0` contains exactly the 16 allowlisted paths. Three are implementation files under `xauusd/realtime/market_data/`: `sdk_worker.py` is new, and `tick_capture.py` and `tick_journal.py` are modified. Engine, strategy, historical data, execution journal, dashboard and web code are untouched. The four R2 IQA reports and the R2 delta assertions are byte-identical. The R3 freeze guard passes at the candidate, and the R2, R and base guards pass at their pinned SHAs. The dataset commit guard passes.

The hosted run's job 144326108878 records success for checkout, both baseline steps, pinned installs, the Python suite, parity, browser flows and artifact upload. The JUnit's classnames account for 742 original regressions (728 plus 14 R tick capture), 25 original IQA, 19 R2 remediation, 15 R2 delta and 8 R3 cases. The JUnit itself carries no SHA. Its binding to the candidate rests on the artifact name, the workflow run's `head_sha` and the matching digest.

## Persistent clock trust and UTC attestation

The R2 defect reproduces at `657f78d`. The cursor moves from T+5 s to T+35 s and accepted time from T+7 s to T+3,608 s after a rejected skew. At R3 the fault and the `UNTRUSTED` row commit in one transaction. Killing the process inside that transaction, before or after the latch write, leaves neither. While latched, the journal refuses `BATCH`, `RECOVERY` and `NATIVE` inputs, so neither the cursor, accepted time, candles nor coverage can advance. `next_recovery` returns nothing, and the collector neither reads nor reconnects. A one-hour forward step, a 500 ms backward step between samples of one poll and a step landing between the read and the publication sample all latch with state unchanged. So do a step during a six-attempt reconnect storm and a step together with a worker timeout. After a valid attestation, a repeated fault latches again.

Attestation compares the operator reference, projected by elapsed monotonic time from `main()`, with the first post-connect wall sample, using a 2 s tolerance. It also requires the reference to be at or after the journal's accepted time. A wrong clock with a true reference stays latched. Replaying an old reference fails, as does any reference behind accepted time. References without an offset or with a non-UTC offset are refused. The evidence is committed as `CLOCK_ATTESTED` and reconstructed by replay. A stable incorrect clock does not become trusted automatically.

The trust source is an operator-supplied string. The process cannot tell an independent reference from the host clock, and a script that copies the host clock one hour fast restores trust (IQA-R3-03). The Windows guide does not say which source, command or launcher produces `$independentUtcSample`. Interpreter start-up before `monotonic_ns()` is unaccounted inside the 2 s tolerance; importing the collector alone took about 0.66 s on warm Linux. Manual entry is not feasible. Attestation is operationally feasible on Windows MT5 only with a qualified launcher that samples a named SNTP source and records its offset and round-trip time. No live time source was qualified here.

Detection covers steps that drive the wall clock below the previous sample, or that differ from monotonic progress by more than 2 s in one sample window (IQA-R3-04). A 500 ms backward step during the one-second poll sleep is accepted, and availability is then stamped 500 ms early, which contradicts the clock model's general statement. Ten 1.5 s forward steps on consecutive polls are each accepted and accumulate to 15 s. The model correctly states that continuous drift is not validated between attestations. Attestation is enforced only on the supervised adapter path (IQA-R3-08). The CLI always uses that path.

Verdicts: persistent clock trust PASS WITH LIMITATIONS; UTC attestation integrity PASS WITH LIMITATIONS.

## Recovery capacity, fairness and boundedness

The original ten-minute workload runs unchanged at the candidate and passes. The reported comparison is reproduced (R2: 291 never tried, 231 overdue; R3 one-slot fixture: 0 overdue), as are 180 active, 0 deferred and 420 exhausted for the four-slot policy at 600 polls. Measured over polls 601–1,200 of the actual SQLite journal, the four-slot policy performs 3.00 attempts and 1.00 exhaustion per arriving interval. Active stays at 180. One interval arrives per poll and the policy has four slots, so service has a 4:3 margin over demand. The figure of three attempts per second holds only at a one-second poll cadence. Achieved cadence is the sleep plus scan, recovery and commit time, so both arrival and service fall per wall second at the same ratio.

Fairness holds as designed. Slot 0 serves the oldest due first attempt. A handled interval is not chosen again in the same poll. Clock faults book nothing. An interval that always fails is exhausted after exactly three attempts while more than 300 later intervals receive first attempts. Deferred work is promoted strictly oldest first, and a 200-plus-200 burst drains. `PENDING` never exceeds the cap and equals it whenever `DEFERRED` is non-empty. This held under bursts, mixed failures, restart during backoff and worker replacement with every third read timing out. Exhaustion leaves rows `EXHAUSTED`/`UNVERIFIED` in the coalesced view. Recovered ticks are marked `RECOVERED` and `LATE_TICK` and seal nothing. Shutdown during a recovery read books `SDK_STOPPING` against the interval (IQA-R3-05).

The defect is in how the collector spends the per-poll budget (IQA-R3-01). Each slot's deadline is `min(remaining, 0.15)`, and a slot is issued whenever `remaining > 0`. When the slots before it used most of the 0.6 s budget, the last slot gets a deadline shorter than a normal read. The read times out, `SDK_TIMEOUT` kills the worker and counts as a transport failure, and `RESTART_LIMIT = 4` is never replenished (IQA-R3-02). With a real spawned worker and the real `collect`, 130 ms reads and 30 ms commits exhausted the collector in 19.5 s. So did 120 ms / 50 ms and 140 ms / 20 ms. The exhaustion condition is about 4·L_read + 3·L_commit > 0.6 s, or any read of 150 ms or more. The R3 qualification measured journal operations without terminal latency and modelled service abstractly, so it could not observe this. The outcome fails closed but stops capture. The policy's capacity claim therefore holds only on hardware whose recovery-read and commit latencies have been qualified below that line. Even then, any four slow reads over the collector's lifetime end it. Recovery capacity: **FAIL**. Fairness: PASS WITH LIMITATIONS. Active queue boundedness: PASS. Deferred state integrity: PASS.

## Workload model and storage

The 30-day simulation is a pure scheduler model with no SDK or SQLite calls. It uses one leaf per poll, abstract slot service, `unit = 4` time scaling and coalesced deferred ranges. Its accounting identities hold. For the normal case, 2,592,000 arrivals minus 2,591,820 exhausted leaves 180 pending, and 7,775,640 attempts equals 3 × 2,591,820 plus the in-flight attempts. For overload, 10,368,000 − 863,330 − 1,024 = 9,503,646 deferred. The simulated 180 active and 0 deferred match the measured SQLite steady state. The 1,024 cap and the deferred count are projections. The SQLite journal stores one row per deferred interval, where the model keeps coalesced ranges. At about 100 bytes per row, 9.5 million deferred rows would need roughly 1 GB of scheduling state. That size was not measured.

Measured with the bounded probe (1,800 polls, production policy):

- Empty replies grow the journal by 1,101 bytes per poll, which projects to 2.85 GB in 30 days and agrees with the reported 2.87 GB.
- At 4 synthetic ticks per second, growth is 13,808 bytes per poll, a 35.8 GB projection. Input payloads make up 64% of it, because every scan repeats the 15 s overlap and every interval is re-read three times.
- WAL stayed near 4.2 MB under autocheckpoint.
- With one million deferred rows, restart opens in about 1 ms. Selection takes 15 µs at the median, recovery 0.4 ms and exhaustion with promotion 0.4 ms.
- `recovery_metrics` and the coalesced view are full scans (0.42 s and 2.06 s at one million rows) and are used only by operators.
- `SQLITE_FULL` and lock timeouts propagate out of `collect`. The journal they leave passes `integrity_check`, has contiguous input IDs and replays. The collector does not check free disk space.

Classification: **B** for a time-bounded diagnostic pilot, with a dedicated volume, stated duration, free-space stop threshold and monitoring. **C** for production, which needs retention or compaction of redundant overlap payloads without deleting unresolved evidence (IQA-R3-07). Storage and resource safety: PASS WITH LIMITATIONS.

## SDK worker containment

The R2 blocked call reproduces at `657f78d`: the adapter remains inside the SDK past its 10 s budget. At R3 the parent enforces deadlines with a monotonic clock and a reader thread, independent of the child. A Python `Event().wait()` and a C `sleep(60)` holding the child's GIL both time out and are terminated within the bounded escalation. Several hostile transports produce `SDK_INTERRUPTED_IPC` and a clean replacement: a partial frame followed by death, a frame header above 8 MiB, and non-pickle bytes. An earlier token produces `SDK_STALE_REPLY`. An oversized but valid result returns `SDK_REPLY_LIMIT` without killing the worker. A child that dies at start-up fails within the deadline. A stop during a GIL-holding call returns `SDK_STOPPING` within 3 s. After the supervisor is SIGKILLed, `PR_SET_PDEATHSIG` removes the blocked child. Fresh pipes per generation and token checks keep late replies from being applied. The parent alone opens the journal and commits each page after validating receipt times and the checkpoint. Worker replacement while recovery is active books the timeout against the interval and preserves every bound.

Two reply shapes are mishandled (IQA-R3-06). A correctly tokened two-tuple raises `ValueError`, which the collector misreads as a clock fault and answers with a latch. An unknown status is returned as success. The restart budget is per invocation (IQA-R3-02). On Windows the Job Object is attached after start. Any process the worker spawns, possibly an MT5 terminal launched by `initialize()`, would be killed at each replacement (IQA-R3-10). None of this was exercised on Windows. SDK worker containment: PASS WITH LIMITATIONS (Linux synthetic).

## Durability, replay and isolation

Process death inside the latch transaction, disk-full and lock contention all leave the journal consistent. Power loss was not tested. Every R2 replay-publication and same-millisecond ambiguity assertion passes unchanged. R3 replay reconstructs `clock_trust` and `coverage_intervals` identically, including deferred and exhausted states. The worker's protocol has no order or trade operation, the account guard requires `tradeapi_disabled`, and the inherited cross-schema isolation tests pass. Transactional durability: PASS WITH LIMITATIONS. Replay publication integrity: PASS WITH LIMITATIONS (Linux filesystem). Execution isolation: PASS.

## Final verdicts

| # | Gate | Verdict |
| --- | --- | --- |
| 1 | Persistent clock trust | PASS WITH LIMITATIONS |
| 2 | UTC attestation integrity | PASS WITH LIMITATIONS |
| 3 | Recovery capacity | **FAIL** (IQA-R3-01, IQA-R3-02) |
| 4 | Recovery fairness | PASS WITH LIMITATIONS |
| 5 | Active queue boundedness | PASS |
| 6 | Deferred state integrity | PASS |
| 7 | Storage and resource safety | PASS WITH LIMITATIONS (B pilot / C production) |
| 8 | SDK worker containment | PASS WITH LIMITATIONS (Linux synthetic) |
| 9 | Transactional durability | PASS WITH LIMITATIONS |
| 10 | Replay publication integrity | PASS WITH LIMITATIONS |
| 11 | Execution isolation | PASS |
| 12 | Native Windows readiness | NOT VERIFIED |
| 13 | Diagnostic pilot suitability | NOT READY |
| 14 | Actual tick completeness | NOT VERIFIED |
| 15 | Provider qualification | NOT VERIFIED |

**A. Engineering approval of R3: FAIL, withheld.** The failing gate has a narrow cause, and every safety gate that protects data integrity passes. The defect is still material: under plausible latencies the newly introduced recovery and restart policy stops the collector. The minimum remediation is to skip a slot whose residual budget is below the per-read deadline, to keep budget truncation from being fatal, and to bound restarts over a window instead of a lifetime. Qualification must include commit latency. A targeted independent re-test of IQA-R3-01 and IQA-R3-02, using the strict xfails in this suite, would be sufficient for those findings.

**B. Readiness to prepare a separately authorized diagnostic-only pilot: NOT READY.** See [pilot readiness](PHASE_05C_R3_IQA_PILOT_READINESS.md).

Historical validation, Owner UAT, profitability, live connectivity, provider qualification and production readiness remain unverified. No pilot, broker session, infrastructure or trading was started. This audit stops at the independent approval boundary.

[Delta tests](PHASE_05C_R3_IQA_DELTA_TEST_REPORT.md) · [Gate matrix](PHASE_05C_R3_IQA_GATE_MATRIX.json) · [Findings](PHASE_05C_R3_IQA_FINDINGS.json) · [Pilot readiness](PHASE_05C_R3_IQA_PILOT_READINESS.md)
