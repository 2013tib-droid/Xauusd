# Q6 independent review of Windows native 05C remediation

**Verdict: FAIL.** PR #55 improves Windows file flushing, replacement, and the realtime test harness. A Linux directory flush failure can still return an error after replacing an existing completed journal, contrary to the preservation requirement in the [QA handoff §12](XAUUSD_WINDOWS_NATIVE_05C_REMEDIATION.md#12-handoff-qa-independen). Owner laptop verification remains open.

## Scope and provenance

| Role | Exact SHA |
|---|---|
| PR #55 comparison base in hosted run | `5b27e83ec5d3d499c6bead91e20adf358d6ff882` |
| Reviewed PR #55 head and detached Linux test checkout | `e161f5184a9a6811866be35d9c0a8c939a5ee739` |
| Hosted PR test merge | `c5d9baa1b2eefec7991eca976d4a1a34d0ceba8c` |
| Actual PR #55 merge into main | `b6fdd5c8997200d4dfbeca1d374601d89f2f78f2` |
| Latest main at preflight | `a5a0c91f80eac362cc51965d0712c4d27c323177` |
| Delivery base, Q9 PR #64 head | `20ff1db12721d0c3a7b17087395ed4e7d5ea2d33` |

The PR #55 author's Claude session was `session_016CYgmzRoiaqZAeZvYT9LTw`. Codex performed this independent review and authored the synthetic acceptance probes. It did not author PR #55. This is independent session and evidence review. The host commit and the actual merge differ. Git shows no delta between the PR head and actual merge in W-NAT implementation, realtime tests, dependencies, owner script, or workflow. Later main changes affect adjacent journal code. Local probes were run on the exact PR head and the delivery base. Only generated fixtures and temporary files were used.

## Findings

### Q6-F1 · MEDIUM · Directory I/O failure returns an error after replacing completed output

At PR #55 head, `tick_journal.py:919–921` flushes staged content, publishes it, then flushes the POSIX parent directory. The strict acceptance test injects `EIO` only at the last step. The old completed SQLite output is replaced, the caller receives `OSError`, and the path contains an integrity-valid new journal marked `(2, 2)` instead of the previous `(1, 1)`. Staging is cleaned. The gap is preservation and certainty of the commit outcome, with no observed partial SQLite output. The ordering predates PR #55. Windows keeps the documented directory flush no-op, so hosted Windows green provides no coverage for this POSIX failure mode.

### Q6-I1 · INFO · Hosted guard coverage has a narrower scope than owner verification

The handoff probe substitutes a different destination in the gap between closing SQLite and acquiring the Windows guard. The held-descriptor check refuses replacement, preserves both files, and cleans staging. Linux exercises the Windows control flow with a real file descriptor and a substituted handle acquisition. Hosted PR #55 logs independently show its original native rename, open reader, and direct identity checks passing. The guard shares delete access and the rename still takes a path. Evidence covers the tested SQLite-reader contract and the pre-handle swap. Other namespace changes after verification and while the handle is held remain unverified. Keep the single-writer runbook and require the owner retest on Windows 11 NTFS.

## Assessment and test results

- **W-NAT-01:** `fsync_file` uses `O_RDWR` (with `O_BINARY` where available), neither create nor truncate, and closes the descriptor in `finally`. The replay caller creates its own writable staging file. A staged file flush error propagates, leaves the prior completed output byte-identical, and removes staging. Windows directory metadata durability remains a documented limit.
- **W-NAT-02:** New output uses a no-clobber hard link. The staged SQLite file is validated and checkpointed before publication. POSIX uses the SQLite exclusive guard and `os.replace`. Windows uses the held identity, size, mtime and sidecar checks plus `FileRenameInfoEx` with POSIX semantics. An active reader retains its complete snapshot on POSIX. Windows refuses replacement with the reader open and succeeds after it closes in hosted CI. Ordinary pre-publication faults preserve the output. Q6-F1 fails the full preservation requirement.
- **W-NAT-03/04:** Windows message pipes replace POSIX stream writes in the harness. The short/truncated and actual oversize messages exercise IPC refusal, stale tokens exercise correlation, and `PyDLL("kernel32").Sleep` preserves a GIL-holding timeout stimulus. Forced parent death checks kernel reaping through Job Objects on Windows and PDEATHSIG on Linux. These are behavioral equivalents for the asserted outcomes. The Windows short message exercises malformed/truncated payload behavior rather than byte-stream partial delivery.
- **W-NAT-05/09/10:** The pinned `httpx` dependency is present and exact-head hosted logs show clean `pip check` plus collection and test completion. The lower-bound test uses `perf_counter` with the existing threshold and a real SQLite lock. The Windows suite duration supports the documented slowness of synchronous SQLite workloads. This does not establish collector deadline behavior on the owner laptop. Production timing qualification remains with DC-IQA-01.
- **Independent Linux:** Python 3.12.14, pinned data and realtime requirements, clean `pip check`. At the exact PR head, ran the Q6 probes plus `test_phase_05c_windows_native.py`, `test_phase_05c_r2_delta_iqa.py`, `test_phase_05c_r3_iqa_delta.py`, `test_phase_05c_r4_hardening.py`, and `test_phase_05c_r5_1_publication.py`. The first 104 cases yielded **97 passed, 5 skipped, 2 xfailed**. The sandbox stalled at Starlette TestClient startup. An isolated run of that case and the remaining writer-fencing case outside the sandbox gave **2 passed**. Combined coverage **99 passed, 5 skipped, 2 xfailed** across 106 cases. The three QA probes also ran on the delivery base, **2 passed, 1 strict xfailed**. Running the directory-fault case on the PR head with `--runxfail` produced **1 failed** with `CompletedOutputChanged`.
- **Hosted Windows, exact PR head in test merge:** Windows Server 2025, Python 3.12.10 x64. `05c` **300 passed, 5 skipped, 2 xfailed**. `lain` **336 passed**. PowerShell 5.1 owner-command smoke **300 passed, 5 skipped, 2 xfailed**. The final run logs identify the merge SHA and show passing native rename, open reader, hostile IPC, parent-death, timing and rolling-worker-budget cases. [Run 48382996974](https://github.com/2013tib-droid/Xauusd/actions/runs/48382996974)
- **Hosted Linux:** `05c` **300 passed, 5 skipped, 2 xfailed** at the same test merge. On the actual merge, `Situs & Uji` succeeded. [PR matrix](https://github.com/2013tib-droid/Xauusd/actions/runs/48382996974) · [Merge CI](https://github.com/2013tib-droid/Xauusd/actions/runs/48438202661)
- **Owner laptop:** The existing 9 December run at `0c36cda` (owner-reported **244 passed, 33 failed, 6 errors**) remains the recorded native evidence. No post-remediation owner run was available. W-NAT-08 remains open even though the rolling-budget test passed on the hosted job.

## Documentation checks

`git diff --check`, HTML tag balance, `web/build.sh`, tracked dataset and credential checks, JS parity (9 cases, 420 trades), JS no-lookahead (4308 checks), and synthetic parity fixture freshness passed.

## Required next actions

1. Claude should remediate Q6-F1 separately and add a regression covering the post-publication directory flush fault, preserving the previous complete output for a failed replacement. Keep the strict QA test until fixed and re-reviewed. Confirm the Windows path/handle behavior under the documented filesystem and single-writer rules.
2. The owner must run the pinned full synthetic procedure in [§10](XAUUSD_WINDOWS_NATIVE_05C_REMEDIATION.md#10-satu-perintah-uji-ulang-native-owner) on the laptop, return the full checksummed evidence folder, and provide the original W-NAT-08 traceback or JUnit if available. L8 and the clock correction remain open. W-NAT-06/07 remain subject to the existing owner freeze decision.
3. Keep DC-IQA-01, Phase 04 and diagnostic historical backtesting blocked behind their existing prerequisites. Native Windows stays **NOT VERIFIED**, realtime pilot **NO-GO**, historical data **NOT QUALIFIED**, and profitability **UNKNOWN**.
