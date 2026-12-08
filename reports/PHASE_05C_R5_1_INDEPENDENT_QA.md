# Phase 05C-R5.1 independent quality audit

> **Archive copy on `main`.** This report describes candidate `5acf8ec6f47be7bd2522b0229818bbb1b7194871` (branch `codex/phase-05c-r5-1-atomic-publication`), which is **not merged into `main`**. The Phase 05C-R5.1 collector code, the audit tests and the evidence are not part of `main`. They stay pinned on branch `claude/phase-05c-r5-1-iqa-it81f4` at audit commit `3239619552f46b4cafcc2a5932fd6403c01cf011`, folder `qa/phase_05c_r5_1_iqa/`. Merging this report is not authorization for a pilot and does not merge the candidate.

**R5-QA-01 is closed in the Linux synthetic scope, and engineering integrity is PASS WITH LIMITATIONS.** Pilot readiness is **BLOCKED**, not authorized. None of the native Windows, MT5 terminal, broker or target-host gates has been exercised. Passing synthetic tests on Linux cannot stand in for them. This audit found two new LOW findings and one INFO item. All three fail closed or affect diagnostic data only.

| Verdict | Result |
| --- | --- |
| 1. Engineering integrity | **PASS WITH LIMITATIONS** |
| 2. Native Windows readiness | **NOT VERIFIED** |
| 3. MT5 integration readiness | **NOT VERIFIED** |
| 4. Owner bounded live pilot readiness | **BLOCKED** |
| 5. Production readiness | **FAIL** |
| 6. Actionable signal readiness | **FAIL** |

## 1. Pinned references

| Item | Full SHA | How verified |
| --- | --- | --- |
| R5.1 candidate (`codex/phase-05c-r5-1-atomic-publication`) | `5acf8ec6f47be7bd2522b0229818bbb1b7194871` | Branch head from the GitHub API equals the local `git rev-parse`. Working tree pinned with `git checkout -B` at this SHA before testing. |
| R5 (`codex/phase-05c-r5-capture-isolation`) | `4bd69794a792ead5ed370f341908aa7bd6c6b0c4` | Direct parent. GitHub compare reports `ahead`, ahead_by 1, behind_by 0, 33 files. |
| R4 (`codex/phase-05c-r4-operational-hardening`) | `1e0516822102aa7d7aa4e8b513e2d4110bfe97be` | Ancestor of R5 (`merge-base --is-ancestor`). |
| R5 independent delta QA | `8dcc632f193e0a1860423925f39240d58f3c0e3f` | Not an ancestor. `qa/phase_05c_r5/` in the candidate is byte-identical to it. All 24 `SHA256SUMS` entries verify. The remediation report says 22, a cosmetic mismatch. |
| Hosted CI | Run `47256098926`, job `144783635124`, push, attempt 1, success | `head_sha` equals the candidate. The artifact `15804591352` ZIP was downloaded. Its SHA-256 `eb4658cf…f045` equals the provider digest. The embedded head equals the candidate, and all 12 JUnit hashes verify. |

The candidate is not in `main`. The implementation delta is limited to `tick_capture.py` and `tick_journal.py`.

### Subsequent branches, reported separately

* **`claude/compassionate-hypatia-n4uu6z` @ `9027966d1f76070ec6ca71cabb87a272f97dc624`**: the only branch descending from the candidate. It holds another audit, "Phase 05C-R5.1 independent closure QA", and contains no remediation code. Its verdicts are R5-QA-01 CLOSED, engineering PASS WITH LIMITATIONS, a new LOW finding R5.1-CQA-01 for pre-R5.1 clients, and pilot NO-GO. This audit did not substitute that branch, reuse its tests or rely on its conclusions. R5.1-CQA-01 is independently reconfirmed on the replay path in R51-IQA-02.
* No later remediation candidate (R5.2 or R6) exists on the remote.

## 2. Evidence classes

| Class | Meaning in this report |
| --- | --- |
| **SYN-LINUX** | Executed here: Linux 6.18, 4 vCPU, Python 3.12.3, SQLite 3.45.1, real SQLite files, real spawned processes, injected time |
| **HOSTED** | GitHub Actions Ubuntu artifact, downloaded and re-verified |
| **CODE** | Code review only, not executed |
| **NOT VERIFIED** | Requires Windows, an MT5 terminal, a broker account or the target host. None was available or authorized. |

No broker connection, MT5 terminal, Windows host or external UTC request was used. All results below are SYN-LINUX unless another class is stated.

## 3. Test results

| Run | Result |
| --- | --- |
| Full regression on the candidate, Python 3.12.3 | **895 collected, 890 passed, 5 skipped, 0 failed** in 481 s. The skips are the five R3 historical characterizations, each run separately against the pinned R3. This matches the reported 890. The first local run showed 4 failures because `web/quantlab/dist` had not been built. They passed after `npm run build`, as CI does. |
| Hosted regression JUnit | 895 / 0 failed / 5 skipped. The 895 hosted and local test identities are identical. |
| R5.1 publication tests (`test_phase_05c_r5_1_publication.py`) | R5.1: 8/8. On an R5 tree: 6 fail and 2 pass, matching the claim. |
| Unchanged R5 independent probes (`qa/phase_05c_r5/test_independent.py`) | R5: 19/19, so the defect reproduces. R5.1: 17 passed, and exactly the two `test_publication_after_watchdog_expires` variants fail at the cursor/seal assertion. This requires `IQA_R4_CHECKOUT`; without it a third case errors with `KeyError`. |
| **This audit's suite** (`qa/phase_05c_r5_1_iqa/`) | **69 passed**. Stable over 5 repeats and one run under 4-way CPU saturation. |
| Mutation check of the R5.1 guard | **12/12 mutants killed** (9 journal, 3 collector), 0 survivors. Mutants that were not caught at first led to two added probes, for marker atomicity and the steady state. |
| JS parity / dashboard unit | `parity.mjs` green, 9 cases. Dashboard 13/13. |
| R4/R5 freeze scripts | Not applicable at the candidate head. They report R5.1 additions as protected-path changes by design. CI runs them inside their own pinned trees. Not counted as evidence. |

## 4. Audit of the mandatory scope

| # | Area | Method | Result | Class |
| --- | --- | --- | --- | --- |
| 1 | **R5-QA-01 closure**: commit after watchdog expiry | Unchanged R5 probes on R5 and R5.1. The IQA boundary matrix applies deadline − 1 ns, equal and + 1 ns at each of the four journal check points. The same expiries are driven through the operational collector after its own watchdog admitted the batch. | **CLOSED.** Equality expires. In every uncommitted expiry, all nine tables, including the marker table, are identical before and after, and no further check point runs. The collector stops with `CAPTURE_STALE` and books the window. | SYN-LINUX |
| 2 | Atomic publication and durable cursor consistency | A trace callback reads from a second connection at the first SQL statement after the payload COMMIT. A long-running reader snapshot is held across a late commit. | The cursor moved and the marker is already present, with 0 view rows. The pre-commit snapshot stays stable, and views read empty after refresh. | SYN-LINUX |
| 3 | Expiry before entry, at lock, during staging, before commit | Matrix at check points 0, 1 and 2 | All roll back atomically. `in_transaction` is false afterwards. | SYN-LINUX |
| 4 | COMMIT overrun markers and recovery | Check point 3 at the deadline and + 1 ns. Reopened twice. Restarted collector. | All four views are empty, including rows that were previously eligible. Replay is refused and no output file is created. BATCH, RECONNECT and CLOCK_ATTESTED are refused, and only FAULT is admitted. A restarted collector raises `IntegrityError` and cannot move the cursor or seal. **R51-IQA-01:** an acknowledgement failure is unclassified. | SYN-LINUX |
| 5 | Capture isolation and watchdog enforcement | 12-poll steady state, a late acknowledgement, and the static scan | No false stops. `CAPTURE_ACK_OVERRUN` stops the collector while the timely payload stays eligible, as the contract documents. | SYN-LINUX |
| 6 | Recovery throughput, backlog, fairness | 1,800-poll run through the four-slot policy, plus the inherited regression | 0 faults and deferred = 0. Overdue warnings peaked at 10 s and returned to 5 s. Not re-measured under overload; the R5 delta QA evidence was relied on. **R51-IQA-03:** recovery commits have no deadline. | SYN-LINUX / CODE |
| 7 | Native Windows worker lifecycle and Job Object | Code review | The Job Object (`KILL_ON_JOB_CLOSE`) is assigned after `process.start()`. If `close()` raises "failed to terminate", `close_job` is skipped. A terminal launched by the worker is killed on every replacement (IQA-R3-10). | **NOT VERIFIED** |
| 8 | Blocked SDK calls, replacement, descendants, shutdown | Real spawned workers | A blocked call ends in `SDK_TIMEOUT` and the child is reaped within 1.5 s. Four distinct generations lead to `SDK_RESTART_EXHAUSTED`, and the next spawn is allowed after the 60 s window rolls over. A stop during a blocked call returns `SDK_STOPPING` and books no failure. SIGKILL of the supervisor takes the worker down through PDEATHSIG and the parent-watch thread. **On Linux, grandchildren survive the kill.** Descendant cleanup therefore rests entirely on the unverified Windows Job Object. | SYN-LINUX |
| 9 | UTC drift, clock steps, attestation | Probes on `ReadClock` and `UTCObservation` | Forward steps over 2 s and lags over 250 ms are rejected, and any regression is rejected. Cumulative drift trips at 2 s against the anchor, even when each step is 100 ms. The attestation window is ±(750 ms + RTT/2), with RTT ≤ 500 ms and age ≤ 15 s. The single provider is `www.google.com` HTTP `Date`, attested once per journal start. | SYN-LINUX; provider NOT VERIFIED |
| 10 | SQLite durability, WAL recovery, abrupt restart, replay | SIGKILL with the lock held, after staging, and before the acknowledgement. Replay equivalence over 3 batches. | `integrity_check` is ok in all three cases. The first two leave every table unchanged, and a retry then publishes and replays identically. A kill before the acknowledgement leaves the journal quarantined. The replay's `state`, `ticks`, `candles`, `quality` and `corrections` equal the source. A physical fsync stall and power loss were not exercised. | SYN-LINUX |
| 11 | Storage growth and bounded retention | `measure_storage.py`, 1,800 polls | 13,895 B per poll at 4 synthetic ticks/s, about 1.1 GiB/day. Inputs account for 78% of bytes and ticks for about 8%. There is **no retention or rotation**. Growth is bounded only by the admission fail-stop, `STORAGE_JOURNAL_BUDGET`, which stops before connect. | SYN-LINUX |
| 12 | MT5 account identity and read-only | Code review + static probes + binding reopen | The guard requires `tradeapi_disabled is True`, `ACCOUNT_TRADE_MODE_DEMO`, and a constant login and server checked before and after every read. The journal binding (environment, login, server, instrument) refuses a change on reopen. The `collect()` pilot entry and CLI accept only `DEMO LIVE`. | CODE + SYN-LINUX; terminal NOT VERIFIED |
| 13 | Isolation from signal generation and execution | AST scan, imports, worker whitelist | No order, position or deal API anywhere in `market_data/` or `mt5.py`. The worker operations are exactly connect, pages, native and close. No module outside `market_data/` imports the tick journal or tick capture. The views expose `qualified = 0` and `execution_allowed = 0`. | SYN-LINUX |
| 14 | Subsequent H1–H3 closure | Original probes and regression | See §6. | SYN-LINUX + HOSTED |

## 5. Finding register

| ID | Severity | Status | Title |
| --- | --- | --- | --- |
| R51-IQA-01 | LOW | OPEN | An acknowledgement failure after a timely payload COMMIT is unclassified and leaves an unexplained permanent quarantine. |
| R51-IQA-02 | LOW | OPEN | Pre-R5.1 code can export a quarantined R5.1 journal. This independently confirms R5.1-CQA-01. |
| R51-IQA-03 | INFO | OPEN | Recovery commits are not bound to the publication deadline. |

No HIGH or MEDIUM finding was raised.

### R51-IQA-01 · LOW · An acknowledgement failure is unclassified

**Evidence.** `TickJournal.append` commits the payload together with the marker. It then deletes the marker in a second transaction, which needs the write lock again under the 0.1 s operational busy timeout. In `test_ack_write_lock_contention_leaves_timely_batch_quarantined`, a second connection runs `BEGIN IMMEDIATE` exactly between the two transactions. `ingest` then raises `sqlite3.OperationalError: database is locked`, not `CaptureDeadlineExpired`. The cursor has advanced, the marker persists and all views are empty. Replay is refused, and **no FAULT is written**. At collector level, `test_ack_lock_contention_escapes_collector_without_fault` shows the exception leaving `_collect` uncaught. The CLI would log "Batch collector stopped" and return 1. A reopened journal stays quarantined, and there is no clearance procedure.

**Reproduce.** `pytest qa/phase_05c_r5_1_iqa -k "ack_lock_contention or ack_write_lock"`

**Impact.** The failure is closed: nothing ineligible is published. The batch met its deadline and should have become eligible, but it is lost to diagnostics. The journal can no longer be used for capture, and nothing durable records why. A second writer needs an operator error such as a duplicate collector launch, because the writer epoch fences only cooperating clients. A related pre-existing R5 behaviour: `SQLITE_BUSY` on `BEGIN` before expiry also escapes without a FAULT.

**Recommended remediation.** Treat any exception from the acknowledgement transaction as a distinct `CAPTURE_ACK_FAILED` stop and attempt a FAULT. Enforce a single writer at the OS level with an exclusive lock file next to the journal. Write an owner-authorized runbook that rebuilds a new journal from eligible inputs, and never clear the marker in place.

### R51-IQA-02 · LOW · Pre-R5.1 clients bypass the quarantine

**Evidence.** `test_pre_r51_replay_exports_quarantined_journal` builds an R5 tree with `git archive 4bd6979`. Run against a journal holding a pending marker, R5's `replay_ticks` exports it with the late cursor and seal. The quarantine lives in R5.1 code and SQL views. Older code has no marker check, and raw tables are readable.

**Recommended remediation.** Use deployment control: keep one pinned checkout on the pilot host and remove older ones. Add an `application_id` or schema gate that every future reader checks. Record the control in the pilot runbook. Independently of this audit, the other QA branch reports the same issue for R5 writers; that path was not re-tested here.

### R51-IQA-03 · INFO · Recovery commits have no publication deadline (code review)

`journal.recover(...)` is called without `deadline_ns`. A RECOVERY does not move the cursor or seal. It can, however, write corrections and quality rows for sealed candles after the foreground watchdog deadline, if its commit stalls, and those rows remain eligible. The next cycle then stops with `CAPTURE_STALE`. The impact is limited to diagnostic data. **Recommendation:** extend the marker contract to recovery commits, or document that the watchdog does not cover them.

## 6. Previous finding closure matrix

| Finding | Severity | Before this audit | Now | Basis |
| --- | --- | --- | --- | --- |
| R5-QA-01: publication after watchdog expiry | MEDIUM | OPEN | **CLOSED** (SYN-LINUX) | §4 rows 1–4. The unchanged probes invert exactly as expected. Mutation: 12/12 killed. |
| H1 (R4 delta): bounded fail-stop | HIGH | PARTIALLY CLOSED | **CLOSED** (SYN-LINUX) | The remaining gap was R5-QA-01. Worker probes are bounded within 1.5 s. |
| H2 (R4 delta): recovery capacity | HIGH | CLOSED | CLOSED, preserved | Regression is green. Steady backlog is stable. Overload was not re-measured. |
| H3 (R4 delta): durable attestation and writer fencing | HIGH | CLOSED | CLOSED, preserved | The original cross-version R4-handle probe passes on R5.1 with a pinned R4 tree. Ownership probes pass. |
| M1 (R4 delta): latency segmentation | MEDIUM | CLOSED | CLOSED, preserved | Regression only. Not re-measured. |
| M2 (R4 delta): payload classification | MEDIUM | CLOSED | CLOSED, preserved | The original spawned probes pass. |
| IQA-R3-03: UTC attestation independence | MEDIUM | Remediated in R4 | PASS WITH LIMITATIONS | The bounds hold synthetically. The provider has not been qualified on the target host. |
| IQA-R3-04: sub-tolerance clock steps | MEDIUM | Remediated in R4 | PASS WITH LIMITATIONS | The anchor limits cumulative drift to 2 s. The envelope is asymmetric: +2 s and −250 ms. |
| IQA-R3-07: storage growth | MEDIUM | Contained in R4 | CONTAINED, unchanged | 13,895 B per poll, close to R3's 13,808. No retention. |
| IQA-R3-10: Windows containment side effects | INFO | NOT VERIFIED | NOT VERIFIED | Unchanged code path. Linux cannot exercise it. |
| R5.1-CQA-01 (other QA branch) | LOW | OPEN | OPEN | The replay path is reconfirmed as R51-IQA-02. |

## 7. Verdict basis

1. **Engineering integrity: PASS WITH LIMITATIONS.** The deadline and publication contract holds at every check point, at the nanosecond boundary, under reader concurrency, SIGKILL and restart. Mutation testing shows that the probes detect the removal of each safeguard. The limitations: R51-IQA-01 and R51-IQA-02 are open but fail closed or depend on deployment; no physical fsync stall or system suspend was performed; and Python cannot enforce a real-time cutoff on COMMIT. The candidate documents that last point, and the marker makes eligibility depend on observing the commit in time.
2. **Native Windows readiness: NOT VERIFIED.** There is no Windows host. The Job Object, the TerminateProcess path, kill-on-close of MT5 terminals, spawn start-up time, the QPC/W32Time clock and NTFS fsync behaviour were all unexercised.
3. **MT5 integration readiness: NOT VERIFIED.** There was no terminal or demo account. The account guard, symbol identity, tick density and receipt behaviour have only been read in code or synthesized.
4. **Owner bounded live pilot readiness: BLOCKED.** The prerequisites in §8 are unmet. Synthetic tests passing is not grounds for authorization.
5. **Production readiness: FAIL.** The design is an explicitly bounded, single-writer, fail-stop diagnostic collector. It has no retention, no automatic recovery from a quarantine, and capacity has only been modelled.
6. **Actionable signal readiness: FAIL, by design.** The data are flagged `qualified = 0` and `execution_allowed = 0`. There is no path from tick capture to signals or execution. Any trading use would follow `docs/TRADING_PLAN.md` §8 separately: backtest, then demo, then live at 0.25%, then full risk.

## 8. Pilot prerequisites

These must be met, with evidence, before an owner considers a bounded, read-only pilot:

1. **Windows target host:** run a dedicated synthetic worker through blocked-call timeout, TerminateProcess, Job Object kill-on-close of descendants, supervisor crash, and the `close()` "failed to terminate" path. Record timings.
2. **MT5 demo terminal:** run under separate owner authorization. Confirm `tradeapi_disabled = True` and Algo Trading off, a demo `trade_mode`, a stable login and server, and symbol identity. Observe whether a worker replacement kills or relaunches the terminal.
3. **UTC:** qualify the HTTPS Date reference on the host (TLS roots, proxy, round trip). Measure W32Time slew against the asymmetric +2 s/−250 ms envelope over a session. Record how many safe stops it causes.
4. **Storage:** measure bytes per poll at real XAUUSD tick density, and size `--journal-budget-mib` and `--min-free-mib` for the pilot length with margin. Confirm the stop on the intended NTFS volume.
5. **Durability:** run an abrupt-kill and restart drill and a replay on the target volume. Include an acknowledgement-window kill, and document the resulting quarantine handling.
6. **Deployment control** (R51-IQA-02): one pinned checkout on the host, an OS-level single-writer lock or procedure (R51-IQA-01), and no older tooling on the pilot journal.
7. **Runbook:** a quarantine response, the meaning of each stop reason, the maximum pilot duration, and the abort criteria.
8. **Owner sign-off** of the above as a separate, explicit authorization step.

## 9. Unresolved risks

* Physical COMMIT or fsync latency, and system suspend, can make an otherwise good batch ineligible. This is safe but reduces availability, and it has not been measured on the target host.
* Restart exhaustion and clock or storage safe stops make the pilot's uptime unknown. The operating envelope has not been characterized on Windows.
* Descendant processes are contained only by the Windows Job Object, which is unverified. On Linux they leak, as demonstrated.
* Clock trust rests on one HTTP `Date` provider sampled once per start, with ±0.75–1.0 s uncertainty and up to 2 s of accepted drift afterwards. That is adequate for M15 diagnostics and must not be represented as tick-precise time.
* Raw table reads bypass the publication contract, as the candidate documents. Only the four views and replay are covered.

## 10. Restrictions observed

There was no trading, order placement, broker or terminal connection, historical data acquisition, strategy work, production code change or merge. The audit branch adds only `reports/PHASE_05C_R5_1_INDEPENDENT_QA.md` and `qa/phase_05c_r5_1_iqa/`. The mutation harness changes only disposable `git archive` copies outside the repository. Fail-closed safeguards were not weakened.

Reproduction, tests and evidence live at audit commit `3239619552f46b4cafcc2a5932fd6403c01cf011` (branch `claude/phase-05c-r5-1-iqa-it81f4`): `qa/phase_05c_r5_1_iqa/REPRODUCE.md`, `qa/phase_05c_r5_1_iqa/evidence/` and `qa/phase_05c_r5_1_iqa/SHA256SUMS`. The machine-readable register is copied to `main` as `reports/PHASE_05C_R5_1_IQA_FINDINGS.json`.
