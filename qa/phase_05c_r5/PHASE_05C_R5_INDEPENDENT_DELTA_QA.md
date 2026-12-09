# Phase 05C-R5 independent delta QA

**Engineering sign-off is withheld.** R5 contains the R4 shared-worker cooldown failure, but a pause after the final watchdog check can still allow an expired foreground window to publish and advance the durable seal. H1 is partially closed. H2, H3, M1 and M2 are closed in the reviewed Linux synthetic scope. Diagnostic pilot readiness remains **NO-GO**.

| Reviewed item | Pin |
| --- | --- |
| Repository | `2013tib-droid/Xauusd` |
| Candidate | `4bd69794a792ead5ed370f341908aa7bd6c6b0c4` |
| Candidate branch | `codex/phase-05c-r5-capture-isolation` |
| Pinned R4 parent | `1e0516822102aa7d7aa4e8b513e2d4110bfe97be` |
| Hosted CI | [Run 47250575670](https://github.com/2013tib-droid/Xauusd/actions/runs/47250575670), successful regression job `144764953302` |
| Hosted artifact | [Artifact 15802531426](https://github.com/2013tib-droid/Xauusd/actions/runs/47250575670/artifacts/15802531426) |
| Artifact SHA-256 | `b9d394bb921dbe095ea94817bad8f2251f1fd03460361e4543ce2bcd97794f14` |

## Verdicts

| Area | Verdict | Basis |
| --- | --- | --- |
| Engineering integrity | Sign-off withheld | Expiration can precede transaction entry and still advance the seal. |
| Synthetic operational qualification | Partial | Measured recovery and fault containment qualify within the tested envelope, subject to the publication deadline gap. |
| Native Windows qualification | Not verified | Local execution used Linux and Python 3.12.14. |
| Actual MT5 and provider qualification | Not verified | All local SDK and external-reference inputs were synthetic. |
| Diagnostic pilot readiness | NO-GO | Engineering and target-host gates are outstanding. |

## G01 · Evidence integrity — PASS

GitHub's comparison and local Git agree on the direct parent, branch head and all 14 paths. The delta consists of one workflow, six reports, two scripts, one test file and four collector modules. The complete path list is in `evidence/changed-files.txt`. The downloaded ZIP independently matches the provider digest and embedded SHA. All three JUnit hashes match the embedded checksum list. Parsing individual cases confirms 882 passes and five R3 historical skips in R5, five passing original R3 characterizations, and five intended R4 failures with the expected test identities and failure signatures. Local collection on both pins independently confirms 873 retained identities and 14 additions, all in the new test module.

The pinned R3 characterizations used the original independent source bytes extracted from `99f2b6b86503b030a245a0f89fafa3db34a33ce2` and ran against `0bcc8e0b2422cce642563644fcc24df8ac2c3e3c`. The R4 freeze checker independently confirms that the inherited test function bodies were preserved despite import and marker changes. The five R4 comparisons are candidate-authored regression reconstructions and were rerun on pinned R4. I reran the 91-second scenario using the unchanged R4 measurement harness and the R5 wrapper that supplies the documented 60-second recovery block, 1 Hz cadence and 91-second limit. The harness is present in the pinned history. The separate original independent R4 assertion source was not located and its byte identity is unverified. The new tests in this QA branch use independently written assertions and identify their borrowed fixture helpers.

## G02 · H1 bounded fail-stop — PARTIALLY CLOSED

| Local 91-second comparison | Elapsed | Foreground commits | Maximum inter-commit gap | SDK timeouts | Worker replacements |
| --- | ---: | ---: | ---: | ---: | ---: |
| R4 | 91.005 s | 5 | 54.852 s | 5 | 4 |
| R5 | 0.687 s | 1 | Undefined with one commit | 1 | 0 |

Both journals replayed. R5 booked the failed recovery, logged `RECOVERY_SESSION_LOST`, and left the shared session before backoff or cooldown could interrupt another foreground request. The collector was stopped for the remaining 90.31 seconds of the observation window. This duration is downtime, while the inter-commit gap requires two commits. A 750 ms foreground deadline rejected both a blocked SDK and an otherwise successful late response. Neither advanced the cursor or seal. Delaying completed replies at delivery also timed out safely. An actual competing SQLite write lock produced `SQLITE_BUSY` in about 101 ms without a payload commit. The internal collector propagates that exception, and its CLI entry point reports failure.

At 1 Hz, the watchdog admitted the second batch when the inter-commit interval remained just under 2 seconds and rejected it when the last pre-publication sample crossed 2 seconds. The deadline gap below was demonstrated with real SQLite and injected time advances. The injection models the point at which a process pause or storage wait can matter. Physical system suspend and a device-level fsync stall were not performed.

### New finding R5-QA-01 · MEDIUM · Publication can begin after the capture watchdog expires

In `tick_capture.py`, the watchdog is checked before `journal.ingest`, and checked again after SQLite returns from the committed write. `TickJournal.append` checks checkpoint, trust and writer epoch inside the transaction. It receives no capture deadline. The independent test `test_publication_after_watchdog_expires[before_transaction]` pauses execution by an injected 1.2 seconds after the watchdog admits the second BATCH and before the BATCH transaction begins. That call starts 2.2 seconds after the preceding commit. The cursor advances from `1800000063000` at seed to `1800000065000`, and the late second batch advances the seal from `1800000000000` to `1800000060000`. Only after that write is visible does the collector append `CAPTURE_COMMIT_OVERRUN` and stop. Replay retains the late commit and seal. The companion test reproduces the same result during the SQLite insert transaction.

The pre-transaction case is distinct from the documented limitation that an already-started SQLite commit can overrun its deadline. No transaction was in flight at expiry in that case. Data remain diagnostic and replayable, and execution isolation held. MEDIUM reflects persistent diagnostic publication beyond the stated cutoff, with a bounded impact and no demonstrated order or signal path. An eligibility check within the transaction and before SQLite's final commit would address the demonstrated pause windows. An in-flight commit or fsync requires a separate contract for when a downstream reader may treat data as published.

## G03 · H2 recovery capacity — CLOSED

The 0.25-second configuration was rejected before connecting or waiting. Under 130 ms simulated recovery plus 350 ms simulated commit at 1 Hz, R5 stopped at the default 1,024 active / 128 deferred after 1,032 waits. Oldest pending was 1,153 seconds and 66 first retries were overdue by the harness's more-than-one-second bound. R4 ran through 5,000 waits under the comparable workload and ended with 3,071 deferred and 3,010 overdue first retries.

Independent threshold probes exercised cursor lag at 301 seconds, oldest pending beyond 1,800 seconds, overdue eligible retry at 1,200 seconds, and pre-connect journal budget rejection with the 128 MiB reserve. The age and overdue probes seed specific SQLite scheduler rows in disposable journals to isolate each threshold. Cursor lag warns at 10 seconds and stops at 300 seconds, independently of the watchdog. The reserve is an admission check and does not impose an OS disk quota.

The nominal 1,200-poll simulation used one persistent arrival per poll, 130 ms SDK delay and 30 ms commit delay with real SQLite. Between polls 600 and 1,200 the counts at zero, one and two attempts stayed at 60, 60 and 61. Exhausted intervals increased from 538 to 1,138. That is three sustained attempts per arriving interval in the model. Four slots at 195 ms reserve consume 780 ms of the 800 ms cycle budget. The local real-time 130 ms concurrent burst yielded 3.79 outcomes/s, about 0.79/s above nominal demand. The seeded burst supports positive headroom. The steady simulation provides evidence about queue balance under its fixed assumptions. Actual continuous capacity, WAL growth and quote density remain host and provider questions.

## G04 · H3 durable attestation — CLOSED

The same two-handle R4 comparison reproduces the bypass and rejects it on R5 after policy activation. SQLite `BEGIN IMMEDIATE` serializes policy reads, checkpoint checks, nonce consumption, epoch transfer and input/derived writes. The current handle gets its epoch only after the attestation transaction commits. Older handles cannot reclaim ownership by re-reading the checkpoint. In the independently written cross-version probe, a pinned R4 Python process kept its live connection open during an R5 policy migration and failed on its next append because its connection lacked `r5_writer_protocol`. The cursor and seal stayed unchanged.

On same-version handoff, an R5 handle on a separate thread attested and published, and the first handle was rejected even with a freshly read checkpoint. The candidate regression independently rerun here also covers serialization against a writer transaction, failed handoff rollback, fresh restart, challenge replay rejection and separate staging replay. These checks model cooperating journal clients with normal SQLite permissions. The protocol function is a compatibility fence, and raw database administration is outside the journal ownership contract.

## G05 · M1 latency — CLOSED

The independent timing check sums dispatch, SDK execution, serialization, IPC/decode and supervisor scheduling to total elapsed nanoseconds. An injected delivery hold verified that the worker finished before the 150 ms recovery deadline while the supervisor timed out. The late result was discarded. The local unforced nominal run also recorded a deadline event with the worker finished at 130.54 ms, serialized at 130.60 ms and the supervisor observing expiry at 169.19 ms. A timeout event establishes the stages reached by the child and the supervisor elapsed time. It does not isolate the unobserved transport and scheduling portions of a miss.

| Local workload | Recovery outcomes/s | Successful recovery p99 end-to-end | Timeout / restart | Result |
| --- | ---: | ---: | ---: | --- |
| 130 ms SDK, idle | 3.73 | 135.57 ms | 1 / 0 | Safe stop at 7.78 s |
| 130 ms SDK, concurrent load | 3.79 | 133.15 ms | 0 / 0 | Completed 20-second measurement |
| 140 ms SDK, concurrent load | 3.84 | 148.95 ms | 0 / 0 | Completed 20-second stress measurement |

Each workload added 30 ms per recovery commit. Concurrent load used a separate SQLite database and a CPU loop, so it represented competing resource use. Same-journal lock contention was tested separately. The 140 ms stress run left roughly 1 ms below the 150 ms recovery deadline at observed p99. These short runs and intermittent safe stops limit availability claims and do not create a new release finding.

## G06 · M2 payload classification — CLOSED

Spawned SDK probes supplied future receipts, a backward receipt on the second contiguous page and a malformed boolean retrieval duration. Each produced `SDK_INVALID_PAYLOAD`, durably recorded incomplete coverage, preserved the cursor and seal, and left supervisor clock trust `TRUSTED`. The candidate regression additionally covers a child reporting a clock anomaly on its own. A separate test invalidated the supervisor wall source after a valid worker reply. The resulting `CLOCK_INVALID_WALL` latched `UNTRUSTED` durably without a batch commit, and the journal replayed.

## G07 · Safety regression — PASS

All 82 affected-path tests passed, along with 19 independent QA cases, 14 candidate delta cases and 13 dashboard unit tests. The affected-path tests exercise incomplete and exhausted coverage, atomicity and replay, and the diagnostic and execution API boundaries. Attaching a diagnostic journal preserves execution candle and signal responses. Exposed diagnostic payloads identify themselves as unqualified and execution-disallowed. The collector's SDK dispatch is limited to connect, reads, native bar reconciliation and close. No order operation or executable reference path was identified through the affected interfaces. Local R5 and R4 freeze checks, dataset guards, and the hosted protected-baseline workflow step passed.

## Qualification after engineering sign-off

Minimum remaining target-host work is to prove native Windows worker cleanup and deadline behavior with a dedicated synthetic worker, then verify a dedicated demo terminal's account binding, symbol identity and external Python trading block under separate authorization. Qualify the independent UTC reference and clock step/restart behavior. Measure provider receipts, coverage and reconnect behavior at representative tick density. Repeat watchdog, read-to-commit latencies at 1 Hz, storage/WAL and reserve behavior, abrupt termination, journal ownership handoff and replay on the intended Windows volume. Classify any remaining safe stops as availability limits and record a defensible operating envelope before seeking separate pilot owner authorization.

The QA used disposable synthetic journals and workers. No candidate branch update, merge, real account connection, order submission or pilot authorization was performed.
