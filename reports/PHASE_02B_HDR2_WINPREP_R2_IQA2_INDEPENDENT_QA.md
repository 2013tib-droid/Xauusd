# Phase 02B-HDR2-WINPREP-R2: Independent Delta QA (second pass)

| Item | Value |
|---|---|
| Candidate branch | `codex/phase-02b-hdr2-r1-winprep-r2` |
| **Candidate SHA (audited, exact)** | `65ab0920492d1e26d9021d6920da52a74124e404` |
| Newer branch tip, not audited | `c40def5` (parent `65ab092`, reports only: R2 REMEDIATION, QA_HANDOFF, OWNER_RUNBOOK) |
| R1 baseline | `7ec01c10eb0942fb15b32d4912367aefd66f3ee8` |
| Previous IQA | R1 IQA `93d3c7a` (FAIL); first-pass R2 IQA `8ca4245` (PASS WITH LIMITATIONS) |
| Hosted candidate CI | run `47528159500`, 4 jobs, all `success`, all `head_sha = 65ab092` |
| Hosted QA CI (this pass) | run `47598429811` on QA commit `8386a47`, 3 jobs, all `success` |
| QA branch | `claude/phase-02b-hdr2-winprep-r2-iqa` |
| Method | Synthetic fixtures, mocked MT5 runner, reflection-proxy JForex context. No broker, account, credential, network acquisition or real market data. |

## 1. Verdict

**Engineering: PASS WITH LIMITATIONS.** R2 closes every R1 finding that was in its scope: IQA-04 and NEW-01 through NEW-05. No HIGH or MEDIUM finding is open. Four LOW findings stay open:

* **NEW-06**: forged pending recovery. It is pre-existing and has broader impact than the first pass recorded.
* **NEW-07**: MT5 archive junction. This pass **confirms it on hosted Windows**; it was NOT VERIFIED before.
* **IQA2-01**: the redundancy claim for M12 is wrong. That check is the sole defense in one scenario.
* **IQA2-02**: the runbook custody text omits the SQLite journal sidecar.

None of them causes silent loss of committed evidence or unauthorized reacquisition of committed data. None bypasses an acquisition gate.

* **Windows readiness:** hosted PASS WITH LIMITATIONS. NEW-07 is open on the MT5 path only; the Java path refuses junctions.
* **Owner integration, bounded pilot, provider qualification, Phase 04:** not verified or not authorized. See section 9.

This pass differs from the first R2 pass (`8ca4245`) on three points:

1. **M12 is not redundant (IQA2-01).** The first pass and the developer handoff called M12 "equivalent/redundant". It is not: removing it lets a forged, never-requested window into the committed chain (section 5.2).
2. **NEW-07 is confirmed.** The first pass rated it NOT VERIFIED. A native `mklink /J` junction on Windows Server 2025 moves MT5 staging bytes outside the private tree.
3. **NEW-06 is broader.** Besides reopening a FINAL window, a forged pending for a non-adjacent window is written into the retained ledger before the gap refusal. That operation then stays blocked on every later resume (fail closed, denial of progress).

## 2. Finding closure matrix

| Finding | Sev | Verdict | Evidence (this pass) | Residual |
|---|---|---|---|---|
| IQA-01 Unauthorized acquisition | HIGH | **FIXED** | No regression. The imported R1 IQA suite passes on R2 within the 410. Legacy entry points are retired (NEW-05). Mutants M01–M05: 4 killed by dev, M02 killed by independent only. | Approval strings show intent, not identity (owner-attested). |
| IQA-02 JForex settings tampering | HIGH | **FIXED** | No regression. R1 IQA suite and Java probes (`05a`) pass. M06–M09 each killed by at least one suite. | Desktop `getFilesDir()` agreement is NOT VERIFIED on the owner desktop. |
| IQA-03 Orphan overwrite | HIGH | **FIXED** | No regression. Unknown or foreign retained records are refused (`test_store_damage_is_refused[foreign-record]`). I-extra and J-extra are killed only by this pass's `jf` suite. | — |
| IQA-04 Missing earlier snapshot | HIGH | **FIXED** (was PARTIAL) | Tail deletion is now refused in both providers (NEW-01 closed). Middle, earlier, reordered, swapped, truncated and forged evidence are refused on every surface: `verify_chain`, inventory, replay and resume. Each refusal makes 0 provider calls and changes no byte. | M12, M14 and P-receipt survive the developer suites (section 5). |
| IQA-05 Interrupted first run | MEDIUM | **FIXED** | A sweep over 153 in-process cut points, now including SQLite before/after-commit boundaries, recovers COMPLETE with no byte loss. 126/126 cut-plus-damage cases are refused (section 4.4). JForex boundary rewind recovers all 6 states. | Power loss and NTFS ordering are NOT VERIFIED (section 8). |
| IQA-06 Duplicate evidence IDs | MEDIUM | **FIXED** | No regression. M19–M21 killed by the independent suite. | Windows ADS and reserved names are NOT VERIFIED (unchanged). |
| IQA-07 Ambiguous Windows instructions | MEDIUM | **FIXED** | No regression. | Owner execution is NOT VERIFIED. |
| **NEW-01** Tail truncation | MEDIUM | **FIXED** | MT5: removing the last 1, 2 or 4 windows, or part of a tail, is refused everywhere with 0 calls (R1: `DID NOT RAISE`). JForex: removing the final 1, 2 or 3 hours, or a single artifact, is refused with `calls=0` (R1: 1 to 744 calls). Pilot and Full-month fixtures both checked. | Coordinated rollback of **both** stores is out of model (observed, 2.1). |
| **NEW-02** Receipt rewrite | LOW | **FIXED** (in model) | The original reproduction is refused: drop an earlier attempt, then recompute the anchor. Also refused: artifact-only forgery with all digests recomputed (MT5 and JForex), fabricated data, a widened plan, and store-only rewrites with recomputed heads (drop-last, drop-latest-of-window, swap, edit). A substituted head and a moved copy (scope) are refused. | Write access to both stores defeats SHA-256 integrity. That is the documented trust boundary, not a defect. Removing a superseded generation from the store alone is invisible but loses nothing (2.1). |
| **NEW-03** Java archive redirection | LOW | **FIXED** | R1: O8 `moved=true`. R2: O8 `moved=false`, `calls=0` (`05a/05b`). A symlinked archive, store or root, an occupied archive and traversal are refused with staging preserved. A hosted Windows junction is refused (candidate CI). J-archive-all is killed by `jf`. | Windows has no `SecureDirectoryStream`, so a privileged concurrent swap is out of model. The MT5 counterpart is NEW-07. |
| **NEW-04** Runbook gaps | LOW | **FIXED** (documentation) | Execution policy, ACL and time expectations, and the `py` prerequisite are present in the runbook at `65ab092`. | Owner execution is NOT VERIFIED. IQA2-02 adds a custody gap. |
| **NEW-05** Legacy probes | LOW | **FIXED** | `probe_mt5_history.py`: the CLI and a direct import of `probe()` never import `MetaTrader5` (import trap). `JForexHistoryProbe`: 4 dates (empty, 2020-03-09, 2021-11-08, 2026-11-30) give `calls=0` (R1: `calls=1` per date). | — |
| **NEW-06** Forged pending recovery | LOW | **OPEN** (pre-existing; impact broadened) | (a) A FINAL OBSERVED window is reopened, re-requested **2×**, and a forged TIMEOUT generation is committed. It returns to COMPLETE because the plan's coverage evidence still matches. No byte is lost (strict xfail kept). (b) **New variant:** a forged pending for a never-attempted later window is **committed to the ledger** before the "earlier checkpoint" refusal. Every later resume then refuses (0 calls, ledger unchanged), so the operation is blocked permanently. Both reproduce on R1. | Needs write access to the private `checkpoints/` folder. |
| **NEW-07** MT5 archive junction | LOW | **OPEN — CONFIRMED** (was NOT VERIFIED) | Hosted Windows Server 2025, Python 3.12.10, PowerShell 5.1 and 7 jobs. `raw/interrupted` was a `mklink /J` junction: `is_symlink=False`, `islink=False`, `is_junction=True`. `archive_partial` **did not refuse**. Staging moved outside the private tree (`escaped=true`). A junctioned `raw/` is also not refused by the MT5 directory check. A true symlink control is refused. | Needs local write access to create the junction. The bytes are uncommitted staging; no committed evidence is moved. |
| **IQA2-01** M12 redundancy claim wrong | LOW | **OPEN** (documentation and test gap) | M12 survives the dev, R1-IQA and handoff-named suites but is **killed** by this pass. With the gap raise removed, a forged unregistered pending for window 4 is accepted into the chain: `verify_chain` accepts, and resume proceeds with `CAPTURE_FAILED` and 2 provider calls each time (`10_m12_consequence.txt`). | Add a developer test that pins this layer. |
| **IQA2-02** Ledger custody omits journal | LOW | **OPEN** (documentation) | The ledger uses the default rollback journal with `synchronous=EXTRA`. A cut inside a SQLite commit leaves `<ledger>-journal` (seen in the sweep as a ledger that cannot be read read-only). The runbook says to keep `<folder>.mt5-commitment.sqlite` but does not mention the `-journal` sidecar. Copying the ledger without a hot journal can capture a torn database. | Documentation only. The writer recovers in place. |
| INFO-1 | — | Note | In the candidate CI "Windows launcher 5.1" job, pytest and the junction check ran under `pwsh` 7. Only the smoke step ran under 5.1. This pass's QA workflow ran its steps under both `powershell` (5.1.26100) and `pwsh` (7.6.10). | — |
| INFO-2 | — | Note | At `65ab092`, `PHASE_02B_HDR2_WINPREP_R2_REMEDIATION.md` is a 9-line stub. The full text exists only on `c40def5`, which was read for information only and not audited as the candidate. | — |
| INFO-3 | — | Note | If both the artifact tree and its store are deleted, the XM launcher's operation event log is not used as a third witness. Out of model, consistent with 2.1. | — |

### 2.1 Out-of-model observations, reproduced not failed

* Coordinated rollback of artifacts **and** store to a consistent earlier state cannot be told apart from that state. MT5 re-requests windows 3 and 4 (4 calls). JForex re-requests the rolled-back hour.
* A store-only removal of a **superseded** (non-latest) MT5 generation, with every head recomputed, is invisible to every reader. Nothing is lost: each receipt carries its full attempt history.

## 3. Ancestry, scope and baselines

1. `65ab092 → ca782c6 → cbf4efe → 7ec01c1 (R1)`. `726a239` is an ancestor. The R1 IQA commit `93d3c7a` is not in candidate ancestry; R1 is its ancestor.
2. R1→R2 diff: 26 files, under `.github/workflows`, `reports` and `scripts` only. `git diff --check` is clean. The engine and `web/` match `355673b` byte for byte. Protected paths are unchanged and the working tree is clean (`01_ancestry_scope.txt`).
3. Archive and dataset guards pass for alt2q, ev_r2, hdr and hdr2, plus hdr2_r1 in the `726a239` tree. There are no binaries. The SQ script passes: 161 tests, parity 9 cases/420 trades/30000 bars, golden byte-identical, Pages build, 12/6/14 (`02`, `08`).
4. The imported `scripts/winprep_r1_iqa` differs from `93d3c7a` in `IndependentDesktopProbe.java` (+37 lines) and `test_independent_r1.py` (16 lines). For that reason this pass does not rely on that suite alone.

### 3.2 Reproduce on R1, verify on R2

| Suite | R1 `7ec01c1` | R2 `65ab092` |
|---|---|---|
| Candidate regression `pytest tests scripts` | — | **410 passed** |
| R1 IQA suite (`93d3c7a` sources) | 79 passed, 4 xfailed; `--runxfail`: 4 failed (`04a/04b`) | The imported, modified copy passes within the 410. The 4 xfail scenarios (NEW-01 ×2, NEW-02, NEW-05) are re-tested independently by this pass and pass. |
| This pass, MT5 + JForex (stub API), final test set | **73 failed**, 30 passed, 1 xfailed (`06d`) | **103 passed**, 1 strict xfail (NEW-06) |
| This pass, MT5 + JForex (official JAR, hosted) | — | 99 passed, 1 xfailed (`8386a47`) |
| First-pass R2 IQA suite | — | 25 passed, 1 xfailed |
| Java probes (stub) | O8 `moved=true`; C3 `calls=1` | O8 `moved=false`; C3 `calls=0` RECEIPT_MISMATCH |

Some R1 failures are structural: R1 has no ledger, so ledger-specific tests cannot run there. The behavioural reproductions on R1 are listed in `06c`, recorded against the earlier test set, which gave 69 failed and 29 passed:

* MT5 tail deletion: `DID NOT RAISE`.
* JForex Pilot tail deletion: `calls=1`.
* JForex Full-month tail: 742, 743 or 744 calls.
* Deleted export: 744 calls.
* Consistent forgery: 741 calls.
* Legacy Java probe: one or more calls per date.
* A pending with missing evidence changed bytes.

The final counts at the QA head are in section 6.

## 4. Adversarial evidence (independent tests)

All tests live in `scripts/winprep_r2_iqa2/`. They do not import developer test helpers. The MT5 helper `assert_refused` checks four surfaces: `verify_chain`, inventory, replay through `mt5_sources`, and resume with a recording provider. It requires **zero provider calls, an unchanged tree (bytes) and unchanged ledger rows**.

### 4.1 MT5 receipt/commitment reconciliation
* **Missing:** tail of 1, 2 or 4 windows; partial tail (receipt, anchor or snapshots only); middle window; ledger deleted.
* **Corrupted or truncated:** snapshot truncated, zeroed, appended or bit-flipped; receipt truncated, emptied or non-JSON; ledger zeroed, truncated or garbage; ledger replaced by a symlink or a directory.
* **Reordered:** receipts and anchors swapped between windows; snapshot bytes swapped.
* **Forged:**
  * artifact-only receipt rewrite with recomputed digests;
  * fabricated data with consistent digests;
  * widened plan;
  * store-only rewrites with recomputed heads (4 variants);
  * substituted head;
  * scope copied to another destination.
* **Rollback:** ledger rolled back to an earlier generation; artifacts rolled back under the current ledger.
* **Never recreate:** a missing or damaged ledger is never recreated (`mode=rw`). Mutant P-create shows this matters.
* **No silent reacquisition:** an export folder deleted while the ledger is retained is refused with 0 calls. A pre-R2 folder without a ledger is not adopted.

### 4.2 Pending recovery and publication boundaries
* A forged pending that rewrites committed history is refused, as is one with a foreign plan digest.
* A registered intent whose pending was deleted is refused.
* **Pending present while committed evidence is missing:** registered and unregistered intent, crossed with loss of a whole window or of the snapshot only. All 4 cases are refused with no completion, no ledger change and 0 calls. The snapshot-only variants are the only independent tests that kill P-recovery.
* **Pending rewritten after its intent was registered:** refused, by `verify_retained`. P-intent alone survives because of that layer; the paired mutant P-intent+V is in section 5.
* NEW-06 (a) and (b): section 2.

### 4.3 JForex reconciliation (real exporter, reflection-proxy context)
* **Control:** a completed Pilot is not requested again; resume requests only the next hour.
* **Missing or truncated:** tail of 1, 2 or 3 hours; one final artifact (`.receipt`, `.sealed`, `.csv`); CSV truncated or emptied; receipt or seal truncated.
* **Reordered** hours.
* **Consistent forgery:** tick line, count and last value all updated.
* **Store damage, 9 variants:** store deleted, scope deleted, final committed+prepared, head substituted, foreign record, and others.
* **Final `.committed` lost:** completes from the retained intent with no extra request.
* **Stale store or stale artifacts:** refused. Deleted export with the store retained: never reacquires.
* **Publication boundaries:** `inprogress`, `staging`, `prepared`, `sealed`, `moved` and `receipt` each recover without reacquiring the retained intent. The same boundaries combined with earlier-CSV or intended-payload loss are refused (8 cases).
* **Path safety:** symlinked `interrupted/`, store or root refused; occupied archive refused; traversal refused.

### 4.4 Interrupted publication sweep (MT5)
The sweep wraps `os.replace`, `os.link`, `os.fsync` and `Path.unlink`, plus a SQLite connection proxy around `commit`. It then cuts at **every** event of a full Pilot: 153 events in total (fsync 71, replace 28, sqlite before/after commit 17/17, unlink 16, link 4).

* **Every cut:** resume finishes COMPLETE. No raw byte sequence is lost, committed attempt histories survive as prefixes, inventory passes, and at most 2× windows are re-requested.
* **Every cut that already committed window 1, plus loss of window 1:** 126/126 refused with 0 calls and the ledger unchanged.
* **One cut leaves a hot `-journal`:** a read-only opener cannot read the ledger, but the writer recovers. This is the basis of IQA2-02.

The JForex boundary cases are listed in 4.3.

### 4.5 Retired legacy entry points
`probe_mt5_history.py` CLI and an import-level call to `probe()` never import `MetaTrader5`. `JForexHistoryProbe`, run through the real driver, makes 0 history calls for 4 date inputs. Neither entry point can bypass an acquisition gate.

### 4.6 Path containment and Windows junctions
On Linux, the Java checks refuse a symlinked archive, store and root, an occupied archive and traversal (4.3). NEW-07 is first simulated: with `is_symlink` patched to return False, as Windows reports for a junction, `archive_partial` moves the staging bytes. It is then **confirmed natively** in QA run `47598429811`:

```
interrupted_junction_archive_partial:
  predicates {Path.is_symlink: false, os.path.islink: false, Path.is_junction: true, resolve_differs: true}
  refused false, staging_still_in_place false, escaped true
  files_outside_private_tree ["20230313T1400Z_20230313T1415Z_m1.csv.part.<uuid>.incomplete"]
raw_directory_junction: acquire_directory_check_refuses false
symlink_control: refused true ("Linked interruption archive is unsupported")
platform Windows-2025Server-10.0.26100-SP0, Python 3.12.10; PowerShell 5.1.26100.33822 and 7.6.10 jobs
```

The candidate's own hosted junction check covers the **Java** exporter only, which is why it was green.

## 5. Mutation verification (summary; full table in `phase_02b_hdr2_winprep_r2_iqa2/MUTATION_VERIFICATION.md`)

### 5.1 The two surviving developer mutants
| Mutant | dev | R1 IQA | handoff-named | **this pass** | Conclusion |
|---|---|---|---|---|---|
| **M12** local earlier-gap raise | survived | survived | survived | **KILLED** (`test_new06_variant_forged_pending_for_unattempted_later_window`) | **Not redundant.** It is the sole defense against a forged out-of-order receipt (IQA2-01). |
| **M14** local anchor set/value check | survived | survived | survived | **KILLED** (`test_orphan_anchor_for_uncommitted_window_is_refused`) | Sole guard against an orphan anchor for an uncommitted window. This is strictness, not evidence loss: the retained check iterates receipts only. |

### 5.2 Removing both enforcement layers
| Pair | Result |
|---|---|
| M12 + verify_retained call (R) | KILLED by dev, R1 IQA and this pass |
| M14 + R | KILLED by dev, R1 IQA and this pass (`test_committed_tail_deletion_is_refused[1]`) |
| M12 + retained set comparison (S) | KILLED |
| M14 + retained anchor comparison (A) | KILLED by R1 IQA and this pass; the dev suite survives |

Removing both the local and the retained layer is detected by independent tests in every pairing. The redundancy claim is therefore correct for the **retained** layer: removing it alone (R) is killed by every suite. It is **wrong for M12**: removing the local gap check alone admits a forged window (`10_m12_consequence.txt`).

### 5.3 Other survivors
* **P-receipt** (the receipt must equal the latest committed generation) survives every suite. It is redundant with the marker/anchor value checks in `verify_retained`.
* **P-intent** (the commit-time intent conflict check) survives every suite. It is redundant with the recovery pending-digest check in `verify_retained`. The pair **P-intent+V** is killed by this pass only (`test_pending_rewritten_after_its_intent_was_registered_is_refused`).
* **P-recovery** is killed by the developer suite and by this pass's snapshot-only variants. The window-loss variants are caught earlier by `verify_retained`.
* **J-present** (Java: a committed hour must keep receipt, seal and CSV) survives: removing an artifact is still refused with 0 calls, through a later generic read failure. **J-precheck** (Java up-front plain `interrupted` check) survives because `SecureDirectoryStream` and `checkDirectory` still refuse on Linux. Removing every archive layer (**J-archive-all**) is killed.
* **A** (the retained anchor comparison alone) survives because the local M14 check covers it (2-of-3 redundancy).
* **S** survives this pass's MT5 suite. It fails closed through a generic error (`KeyError`) rather than an explicit refusal.

## 6. Test counts (final, at the QA head)

Raw output: `phase_02b_hdr2_winprep_r2_iqa2/evidence/11_final_counts.txt` (candidate worktree at `65ab092`, 0 tracked changes, QA tests overlaid as untracked files).

| Suite | Result |
|---|---|
| Candidate `pytest tests scripts` (developer, includes imported R1 IQA) | **410 passed** |
| SQ script (dev regression subset) | 161 passed + parity + golden + Pages |
| This pass `test_iqa2_mt5.py` (local, Linux) | **52 passed, 1 xfailed** (strict xfail = NEW-06) |
| This pass `test_iqa2_jforex.py` (local, QA interface stub) | **51 passed** |
| This pass total | **103 passed, 1 xfailed** |
| Sweep line | `{"events": 153, "recovered": 153, "refused_after_damage": 126, "damage_cases": 126, "ledger_unreadable_read_only": 1}` |
| First-pass R2 IQA suite | 25 passed, 1 xfailed |
| Hosted QA CI `47598429811` (official JAR, Linux) | 99 passed, 1 xfailed (QA head `8386a47`, before the 4 pending-recovery tests added in the report commit; that push re-runs the workflow) |
| Hosted QA CI, Windows 5.1 / 7 (MT5 suite) | 48 passed, 1 xfailed each |

## 7. Residual risks
1. **NEW-06:** an attacker or tool with write access to `checkpoints/` can append a forged attempt to a final window. That costs 2 extra provider requests per window. Alternatively it can block an operation permanently. Nothing is lost silently, and the forged generation is recorded in the ledger.
2. **NEW-07:** a junction created inside the private tree on Windows moves uncommitted staging outside the custody tree. A junctioned `raw/` sends all MT5 raw writes outside it.
3. **Trust boundary:** SHA-256 chains give integrity, not authenticity. Anyone who can rewrite both stores, or roll both back together, is undetected. That actor can cause re-requests but cannot erase evidence the owner holds in separate custody.
4. **Durability (section 8):** these are assumptions, not verified guarantees.
5. **Coverage limits:** the developer suites alone leave M12, M14, P-init, P-scope, P-heads, P-receipt, P-intent, I-journal, I-extra, J-store, J-extra and J-precheck uncovered. Only the independent suites kill most of them.

## 8. Rollback and NTFS durability

| Property | Status |
|---|---|
| In-process interruption at every filesystem and SQLite-commit event (MT5); every publication boundary (JForex) | **VERIFIED** (Linux, synthetic) |
| Ledger is never recreated or adopted when missing | **VERIFIED** (P-create killed) |
| Rollback of one store, either one, is refused | **VERIFIED** |
| Coordinated rollback of both stores | **NOT PROTECTED** (out of model, observed) |
| Directory entries durable after rename | **ASSUMED**: `sync_directory` and Java `syncDirectory` are no-ops on Windows |
| `os.replace` / `Files.move` atomic and durable on NTFS across power loss | **ASSUMED**: `MoveFileEx` without `WRITE_THROUGH`, metadata journaling only |
| SQLite `synchronous=EXTRA` survives power loss | **ASSUMED**: relies on `FlushFileBuffers` and an honest disk |
| Real Ctrl+C, process kill, power loss, antivirus/indexer locks on NTFS | **NOT VERIFIED** |

Fail-closed by design: any ordering anomaly that leaves the artifact and ledger states disagreeing is refused, not adopted (4.4). The cost is availability, not silent loss.

## 9. Separate verdicts

| Area | Verdict |
|---|---|
| **Engineering** | **PASS WITH LIMITATIONS.** No HIGH or MEDIUM open. NEW-06, NEW-07, IQA2-01 and IQA2-02 are open at LOW. |
| **Windows readiness** | **PASS WITH LIMITATIONS (hosted only).** PowerShell 5.1 and 7 run on Windows Server 2025. Java junctions are refused; MT5 junctions are **not** (NEW-07). |
| **Owner integration** | **NOT VERIFIED.** No owner desktop, MT5 terminal, JForex client, broker connectivity, historical UTC or real coverage was observed. Only local preflight, discovery and connectivity checks without history are appropriate. |
| **Bounded pilot** | **NO-GO / NOT AUTHORIZED** by this QA. |
| **Full historical acquisition** | **NOT AUTHORIZED.** |
| **Provider qualification** | **NOT QUALIFIED** (unchanged). |
| **Phase 04** | **NOT AUTHORIZED** (gate preserved). |

## 10. Recommendation (next action)

Issue a **targeted R3**, limited to three changes:

1. **NEW-06:** in `recover_attempts` / `commit_attempt`, refuse an **unregistered** pending unless it is the next legitimate state. That means the window must be the next unattempted window, or the last attempted window that is not FINAL. Never accept one for a FINAL window.
2. **NEW-07:** reject junctions and reparse points in `archive_partial` and in the MT5 directory checks, using `is_junction()` or `resolve() != absolute()`. Add the MT5 path to the hosted junction job.
3. **IQA2-01 / IQA2-02:** add developer tests that kill M12 and M14, and add the `-journal` sidecar to the runbook's custody text.

Then run a delta re-audit of R3 with this suite. Until then, the owner may run only local preflight, discovery and no-history connectivity checks. The alternative is written owner acceptance of NEW-06 and NEW-07 as LOW residuals. Even with that acceptance, the bounded pilot still needs its own explicit authorization, which this QA does not grant.

## 11. Environmental limits
* No owner desktop, MT5 terminal, JForex client, broker, account or historical data was used. No real acquisition was run.
* Locally, the vendor JAR download is blocked (proxy 403), so local Java runs use a QA-written interface stub. The official `JForex-API-2.13.99.jar` (SHA-256 `bad5923e…6ac2`) was used in hosted QA run `47598429811`.
* NTFS junctions were exercised only on GitHub-hosted Windows Server 2025, not on the owner's Windows edition.
* Interruption is in-process only (exceptions at wrapped calls). It is not power loss.

## 12. Artifacts
* `reports/phase_02b_hdr2_winprep_r2_iqa2/findings.json`: machine-readable findings.
* `reports/phase_02b_hdr2_winprep_r2_iqa2/MUTATION_VERIFICATION.md`: the full mutation table.
* `reports/phase_02b_hdr2_winprep_r2_iqa2/REPRODUCTION.md`: commands.
* `reports/phase_02b_hdr2_winprep_r2_iqa2/evidence/`: raw outputs, hosted CI logs and JSON, `SHA256SUMS`.
* `scripts/winprep_r2_iqa2/`: the independent tests, `IqaDriver.java`, `mutation_iqa2.py`, `junction_probe.py`, `m12_consequence.py` and `run_iqa2.sh`.
* `.github/workflows/qa-phase-02b-hdr2-winprep-r2-iqa2.yml`: the hosted QA workflow.
