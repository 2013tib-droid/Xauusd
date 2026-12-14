# Phase 05C-R5.1 remediation report

R5-QA-01 (MEDIUM) is remediated in the Linux synthetic scope and submitted for focused independent closure review. The branch starts at R5 `4bd69794a792ead5ed370f341908aa7bd6c6b0c4`. The original report, gate JSON, probes and all 22 manifest entries come from independent QA commit `8dcc632f193e0a1860423925f39240d58f3c0e3f` and are preserved byte-for-byte under `qa/phase_05c_r5/`.

Both original characterizations reproduced on R5. The second batch advanced the cursor from 1800000064000 to 1800000065000 and advanced the seal from 1800000000000 to 1800000060000. On R5.1 the collector stops, the cursor stays at 1800000064000, the seal stays at 1800000000000, and the separate fault is `CAPTURE_STALE`.

## Transaction deadline contract

The supervisor passes the absolute monotonic deadline and its clock to each operational foreground batch. Equality expires the batch. Startup grace and the gap after the previous accepted publication use the existing supervisor limits. The clock used for attestation and UTC availability still serves those purposes independently. The journal checks before requesting BEGIN IMMEDIATE, after acquiring the write lock, and after staging the input, derived state and pending marker. It keeps checkpoint validation, writer epoch fencing, attestation and the existing storage admission.

| Case | Durable state | Diagnostic and execution eligibility |
| --- | --- | --- |
| A. Deadline expires before transaction entry or while acquiring the write lock | The prior cursor, seal, candles and batch inputs remain. If acquired, the empty write transaction rolls back. | The expired batch contributes no data. The collector stops and attempts a separate `CAPTURE_STALE` fault. |
| B. Deadline expires during staging | SQLite rolls back the entire batch, including any ticks, coverage, quality, corrections, candles and cursor changes. | The expired batch contributes no data. The collector stops and attempts a separate `CAPTURE_STALE` fault. |
| C. The payload COMMIT returns at or after the deadline | SQLite may have durably advanced the physical cursor and seal. The same commit atomically persists the pending marker. | Diagnostic views yield no rows for the journal, replay refuses that snapshot, and later input writes except faults are fenced. The collector stops and attempts a separate `CAPTURE_COMMIT_OVERRUN` fault. |

The acknowledgement deletes the pending marker in a second SQLite transaction only after observing that the payload COMMIT returned before the deadline. A reader that starts between these transactions sees the marker and receives no diagnostic rows. A crash before acknowledgement leaves the journal ineligible across restarts. An acknowledgement that runs late triggers `CAPTURE_ACK_OVERRUN` and fail-stop, while the already-confirmed timely payload can become diagnostic data. A raw SQLite table read may observe unconfirmed storage and is outside the publication contract. No automatic clearance path is included.

A separate fault depends on a usable write lock, valid ownership, the existing clock trust check and storage admission. The pending marker enforces the case C contract even if no fault can be written. Replay of eligible snapshots rebuilds inputs and state without using the original monotonic clock. The standalone batch store remains outside the dashboard's market-data projection and executable reference paths. Its diagnostic views retain the existing zero qualification and execution flags.

Python cannot guarantee a physical real-time commit cutoff across process suspension, scheduler delays or blocked filesystem operations. The guard makes eligibility depend on observing a timely payload COMMIT. A late physical COMMIT can still leave durable forensic rows, including an advanced physical cursor and seal. The simulated SQLite COMMIT trace probe exercises this contract without measuring or emulating physical fsync behavior.

The candidate retains the single-worker bounded fail-stop design. It requests no merge, live provider validation, trading action or pilot authorization.
