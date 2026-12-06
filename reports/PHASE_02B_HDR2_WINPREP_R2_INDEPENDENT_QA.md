# Phase 02B HDR2 WINPREP R2 — independent targeted delta audit

> **Superseded in part.** The continuation audit in [`PHASE_02B_HDR2_WINPREP_R2_INDEPENDENT_QA_FINAL.md`](PHASE_02B_HDR2_WINPREP_R2_INDEPENDENT_QA_FINAL.md) reproduced the evidence below and is the final record for the verdict, findings and authorization. It adds NEW-08 (MEDIUM), confirms NEW-07 under emulation, and withdraws the "equivalent" disposition of M12 in sections 7.2 and 7.3.

## 1. Executive verdict

| Item | Result |
|---|---|
| Overall independent QA verdict | **PASS WITH LIMITATIONS** |
| Primary gate NEW-01 / IQA-04 | **FIXED** in MT5 and JForex. Reproduced on R1, fail-closed on R2, with zero mocked history requests after every integrity failure |
| NEW-02 / NEW-03 / NEW-04 / NEW-05 | MITIGATED WITH LIMITATIONS / MITIGATED WITH LIMITATIONS / FIXED (documentation) / FIXED |
| Six findings closed in R1 | Still closed (IQA-01, IQA-02, IQA-03, IQA-05, IQA-06, IQA-07) |
| New findings from this audit | NEW-06 LOW (pre-existing on R1, reproduced), NEW-07 LOW (static analysis, **NOT VERIFIED** on Windows). Neither causes loss of committed evidence or a request outside the approved plan. Neither blocks this verdict |
| Operational authorization | **None granted.** Bounded Pilot stays **NO-GO** |

The retained commitment closes the silent-evidence-loss class that IQA-04 covers. The audit tested deletion of the final committed window, of several or all trailing windows, and of every receipt in a completed one-chunk Pilot. It also tested deletion of the whole export folder, loss or rollback of the commitment store alone, stale artifacts against a current store, rewritten receipts with recomputed checksums, substituted and swapped chain heads, and lost evidence while an interrupted publication was pending. Resume, inventory, launcher recovery and replay refused every case in both providers. No mocked provider request was issued, and every surviving byte was left unchanged. The commitment cannot be re-created from artifacts: the MT5 ledger is never opened in create mode outside a clean initialization. The JForex store is required whenever `request.txt` exists, and a fresh run refuses a store that holds records. Legitimate interrupted publication recovers at every durable boundary. That covers 121 MT5 boundaries, including each SQLite commit before and after, and 22 JForex publication cut points, including two recovery-only publications.

The verdict is PASS WITH LIMITATIONS, not PASS, for three reasons. The integrity guarantee is SHA-256 comparison against a second, same-principal store on the same volume. It is not cryptographic authenticity. A coordinated rewrite or rollback of both stores is undetectable by design. The audit reproduced this as a documented observation. Separately, two LOW gaps remain outside the agreed fixes (section 8). Crash durability under power loss on NTFS, the vendor JAR in local runs, and the owner desktop remain unverified.

This verdict is engineering-only. It authorizes nothing. See section 12.

## 2. Exact verified references

| Reference | Value | Verification |
|---|---|---|
| R2 candidate | `65ab0920492d1e26d9021d6920da52a74124e404` | Fetched by SHA. Parent chain `65ab092 → ca782c6 → cbf4efe → 7ec01c1`. Working tree clean at checkout (`git status` empty). |
| R2 branch tip | `c40def5641232d76e7f2e801ee3d755977f92bf1` on `codex/phase-02b-hdr2-r1-winprep-r2` | Direct descendant of the candidate, reports only (3 files: remediation, QA handoff, runbook version line). It was **not** substituted for the candidate. Its two report edits were read as the developer's claims. |
| R1 implementation baseline | `7ec01c10eb0942fb15b32d4912367aefd66f3ee8` | `git merge-base --is-ancestor` true. Equals `codex/phase-02b-hdr2-r1-winprep-r1`. |
| Previous independent QA | `93d3c7ae56feb10cc61c013bfb568a3549fb2530` | Equals `claude/phase-02b-hdr2-winprep-r1-iqa`. **Not** in candidate ancestry, as documented. Its five files under `scripts/winprep_r1_iqa/` were imported by path (section 5.3). |
| Approved engine | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b` | `xauusd/` (excluding `data_pipeline`) and `web/` identical to the candidate. |
| Hosted CI | Run `47528159500`, *Phase 02B HDR2 Windows preparation*, push, attempt 1 | Run `head_sha` and the `head_sha` of all four jobs equal the candidate. All succeeded: `regression` 145699218651, `jforex-compile` 145699218423, `Windows launcher 5.1` 145699218684, `Windows launcher 7` 145699218642. |
| Changed-file scope R1→R2 | 26 files: 14 modified, 12 added | Under `.github/workflows/`, `reports/` and `scripts/` only. No engine, web, tests, configs, data, requirements, 05B/05C or archived evidence path (section 10). |

QA branch: **`claude/phase-02b-hdr2-winprep-r2-iqa`**, created directly from the candidate. It adds only this report and `scripts/winprep_r2_iqa/`. The session's pre-assigned branch `claude/phase-02b-hdr2-winprep-r2-iqa-ih1jor` already existed on the remote at an unrelated `main` commit. Using it would have required a merge or a force-push, so it was left untouched.

## 3. NEW-01 through NEW-05 closure matrix

| ID | R1 sev. | Status | Independent basis | Residual |
|---|---|---|---|---|
| **NEW-01** Silent tail truncation | MEDIUM | **FIXED** | **Reproduced on R1:** the corrected Python characterizations accept tail deletion in MT5 and JForex (`DID NOT RAISE`). The original R1 JForex test failed for an unrelated reason: the Full fixture without `window=None` raises before truncation. This confirms the developer's fixture correction. R1 Java C3 accepted the truncated folder and re-requested the hour (1 call, status OK). The R1 MT5 `acquire` re-requested a fully deleted acquisition. **R2:** every scenario in section 6 is refused by resume, inventory, launcher recovery and replay with zero requests and no byte changes. Mutants P01–P03, P06–P09, P11, P13–P17, JR2–JR4, JR6 and JR7 are killed individually. P04, P05, P10, P12, JR1 and JR5 survive alone, and their paired or fail-closed redundancy is shown (section 7). | The guarantee rests on the retained store surviving. Loss of both stores is out of model. |
| **NEW-02** Receipt rewriting | LOW | **MITIGATED WITH LIMITATIONS** | Artifact-only rewriting is refused in both providers: the original NEW-02 reproduction, receipt plus snapshot plus anchor rewritten with recomputed SHA-256, and receipt plus seal plus CSV rewritten consistently. So is retained-store-only rewriting: substituted head, swapped records, a deleted generation with consistently recomputed heads, and an edited retained receipt. The retained store binds the absolute destination and plan, or the exact request bytes. | (1) SHA-256 comparison is ordinary integrity, not authenticity: whoever can write both stores can recompute everything. (2) Coordinated rollback of both stores was **observed** to be accepted and to re-request the rolled-back hour (section 6.2). This is the documented limitation. (3) **NEW-06:** an artifact-only `.pending` can append a forged attempt to a FINAL MT5 window. |
| **NEW-03** Archive redirection | LOW | **MITIGATED WITH LIMITATIONS** | **R1 O8:** staging moved through the symlink (`moved through link=true`). **R2 O8:** `false`, with 0 calls and staging preserved. `ArchivePathProbe` locally: occupied archive path, symlinked ancestor, symlinked archive and `../` traversal are all refused before side effects, with staging bytes and the outside directory unchanged. **Hosted Windows (5.1 and 7):** a native `mklink /J` junction is refused, and the outside directory stays empty with staging intact. JR8 (R1 move restored) survives alone because R2 also refuses a non-plain `interrupted/` before capture. JR8 plus removal of that check is killed by O8 and ArchivePathProbe. JR9 is pre-empted by the approval root binding. | Windows has no `SecureDirectoryStream`. A privileged concurrent swap between validation and move is out of model, as documented. **NEW-07:** the MT5 Python archive path checks `is_symlink()` only. Junctions are not covered (**NOT VERIFIED** on Windows). |
| **NEW-04** Windows runbook | LOW | **FIXED** (documentation) | The runbook now covers: a standard-user session; `Get-ExecutionPolicy -List`; precedence of `MachinePolicy`/`UserPolicy` with a stop if Group Policy blocks; `-Scope Process RemoteSigned` only when both GP scopes are `Undefined`; and a stop if a signed script is required. ACL acceptance: `whoami` principal with Modify or Full Control; stop on Everyone, Authenticated Users or broad groups, junction, symlink, sync or network paths. Clock acceptance: approved source, leap indicator 0, stratum 1–15, recent sync, at most ±1 s offset via `stripchart`, and stops for each failure. `py.exe` resolution and an absolute-path fallback, a Python 3.12 x64 assertion, a clean detached SHA pin, per-step `$LASTEXITCODE` checks, and exact `PREPARATION_OK` fields. | Hosted runners execute as administrator with a permissive policy and synthetic paths, so they **do not** exercise Restricted policy, GP, standard-user ACLs or `w32tm`. These remain **owner desktop, NOT VERIFIED**. Minor: retention of a SQLite `-journal` sidecar after a crash is not mentioned (section 8). |
| **NEW-05** Legacy acquisition | LOW | **FIXED** | `probe_mt5_history.py` keeps no history code. Direct execution exits 2 with "disabled" for three argument sets, including the Pilot token and an old date. A trap `MetaTrader5` module on `PYTHONPATH` was never imported. Import bypass `probe(...)` raises before touching the SDK object. The Java `JForexHistoryProbe` prints `AUTHORIZATION_REQUIRED` and stops. Direct invocation with blank and older dates gave **0** mocked requests on R2 versus **9** on R1. XM discovery-only stays available: `xm()` without `-Symbol` issues only the `preflight` worker action and returns `SELECT_EXPLICIT_SYMBOL`, exit 2. The authorized exporters keep the IQA-01 gates (mutants M01–M05, J1, J2 killed). | None in scope. |

## 4. Final IQA-04 closure assessment

**IQA-04: FIXED.** R1 left complete-tail deletion and artifact-only rewriting open. Both are now refused in MT5 and JForex across resume, inventory, launcher recovery and replay, before any mocked history request. The earlier-snapshot protections from R1 still hold: the R1 independent cases for missing, modified, substituted, reordered and swapped snapshots, middle-receipt and anchor tampering, orphan raw files, duplicate keys and forged history-rewriting pendings all pass on R2. The remaining exposures are outside the IQA-04 definition of silent loss of committed evidence:

- Coordinated rewrite or rollback of both trusted stores. This is documented and accepted.
- NEW-06: an appended forged attempt. No committed attempt is lost, and the forgery remains recorded in the retained chain.

## 5. Baseline-versus-candidate evidence

### 5.1 Reproduction matrix

| Probe | R1 `7ec01c1` | R2 `65ab092` |
|---|---|---|
| R1 independent suite with QA sources (`93d3c7a`) | 79 passed, 4 strict xfail | 83 passed: 79 plus the 4 former xfails as ordinary tests |
| 4 former xfails with `--runxfail` (original sources) | 4 failed. NEW-01 MT5, NEW-02 and NEW-05 fail with `DID NOT RAISE`. NEW-01 JForex fails at the Full fixture (`Full uses the fixed January 2020…`) before truncation | — |
| NEW-01 JForex inventory with corrected fixture (`window=None`, reserve mocked) | `DID NOT RAISE`: tail truncation accepted | Refused |
| R1 Java independent probe (stub API) | O8 `moved through link=true`. C3 restart `calls=1 status=OK` | O8 `false`, refused. C3 `calls=0 status=RECEIPT_MISMATCH` (expectations met) |
| `LegacyDesktopRefusal 0` (Java legacy, Pilot token, blank and older date) | `AssertionError … mocked request count: 9` | `mocked requests=0` |
| This audit's Python suite (`test_independent_r2.py`, 26 cases, `--runxfail`) | 23 failed, 3 passed (control, orphan anchor, discovery). Behavioural failures: tail, one-chunk, stale-artifact and rewritten-receipt cases accepted (`DID NOT RAISE`); a deleted acquisition re-requested from the provider; the legacy CLI still parses arguments instead of refusing; legacy `probe()` reaches the old stage gate instead of a retirement refusal; and NEW-06. The rest fail on the absent R2 ledger API | 25 passed, 1 strict xfail (NEW-06) |
| NEW-06 forged pending on a FINAL window | Window re-requested: **pre-existing** | Window re-requested: **unchanged**, LOW |

### 5.2 Environment and vendor JAR

Linux, Python 3.12.3 in a fresh virtual environment with `requirements-data.txt` pinned, OpenJDK 21.0.13 (`--release 11`; legacy probe `--release 8`), Node 22.23.5. Only synthetic fixtures and mocked providers were used.

**The vendor JAR was not available locally.** `www.dukascopy.com` was refused by this environment's egress proxy (HTTP 403 at CONNECT). Every local Java result above was obtained against the **generated interface stub** from `run_java_probes.sh`. It covers only the API signatures the exporter uses and establishes unit behaviour, not vendor compatibility. Real-JAR evidence is hosted only. Job 145699218423 logs `jforex-api.jar: OK` for SHA-256 `bad5923e…6ac2` and runs these against it: the Java 8 target compile, the developer probes, the R1 independent probe (`INDEPENDENT-JF: all expectations met`), `LegacyDesktopRefusal`, `ArchivePathProbe` and the 14-cut developer sweep. Both Windows jobs verify the same hash before the junction probe. **This audit's new Java probe (`IndependentR2Probe`) has run only against the stub.**

### 5.3 Independent tests were not weakened

`git diff 93d3c7a 65ab092 -- scripts/winprep_r1_iqa/`:

- `mutation_python.py`, `mutation_java.py` and `run_java_probes.sh` are byte-identical.
- `test_independent_r1.py` still has 39 test functions (83 cases). The changes are:
  - the four `xfail` markers were removed;
  - the session fixture is written as exact UTF-8 bytes, a Windows CRLF fix;
  - `desktop_export` and `seal_hour` now also emit R2 commitment records through `scripts/windows/jforex_fixture.py`;
  - the JForex NEW-01 case gained the documented Full fixture correction and a positive control before truncation.
- `IndependentDesktopProbe.java` went from 31 to 36 `expect`/`check` calls. O8 and C3 became assertions, the C3 control capture is now asserted, and a publication-cut mode was added. Nothing was removed or relaxed.

The fixture helper is developer-written and mirrors the Java record format. It is not the only evidence: section 6.2 runs the Python inventory against folders written by the **real Java exporter** and gets the same accept and refuse outcomes.

Developer edits to their own tests: `test_p8_validator_tamper` now expects `commitment` instead of `count or extent`, because the retained check now fires first. The same tamper is still refused, but the validator's later count/extent branch (`validate_broker_history.py:179`) is no longer exercised by any test. This is a coverage observation, not a weakening of protection. `DesktopProbe` deletes the `.committed` record to model a cut before commitment, which is consistent with R2 semantics.

## 6. Independent adversarial results

New sources (QA branch): `scripts/winprep_r2_iqa/test_independent_r2.py` (26 cases), `IndependentR2Probe.java`, `run_r2_probes.py` (driver, instrumentation and Python cross-check) and `mutation_r2.py`.

### 6.1 MT5 and launcher (Python, `test_independent_r2.py`: 25 passed, 1 strict xfail)

Every refusal case asserts four things:

- `verify_chain`, `inventory`, `mt5_sources` (replay) and `acquire(resume=True)` each raise `ValueError`.
- The mocked provider is never called (`refuse_provider` fails the test).
- Every artifact byte is unchanged across the refusal.
- Every retained ledger row (`operation`, `history`, `pending`) is unchanged across the refusal.

| Case | Result |
|---|---|
| Control: completed five-window capture | Accepted by all surfaces |
| Final 1, 2, 4 and all 5 committed windows deleted after completion (receipt, anchor, snapshots) | Refused |
| One-chunk Pilot: all receipts and snapshots deleted | Refused |
| Whole acquisition folder deleted, ledger retained; fresh and resume start | Refused ("retained committed … evidence"). Ledger unchanged, no `plan.json` written |
| Ledger deleted | Refused on all surfaces. **Not re-created** |
| Ledger plus `plan.json` and `initialization.json` deleted | Refused, ledger not re-created |
| Stale ledger carrying an old pending intent, copied over a completed run | Refused |
| Stale artifact tree restored over a current ledger | Refused |
| Snapshot bytes, file name, receipt digests and anchor rewritten with recomputed SHA-256 | Refused |
| Retained head substituted / retained tail removed with heads recomputed / retained receipt edited with heads recomputed | Refused |
| Ledger copied beside a moved folder; artifact `plan.json` widened | Refused (`scope`) |
| Ledger path replaced by a symlink | Refused |
| Orphan `.chain` anchor without a receipt | Refused (added because R1 mutant M14 survived; section 7) |
| Local `.pending` rewritten after its intent was registered (cut between intent and receipt publication) | Refused, ledger and artifacts unchanged, receipt not published |
| Launcher `-Resume` after the JForex export was deleted but its retained store kept | Refused ("Retained desktop commitment has no matching export"), store unchanged, export not recreated |
| **Crash sweep:** interruption at each of **121** durable events of a two-minute capture: `os.replace`, `os.link`, `os.fsync`, `Path.unlink`, and each SQLite commit before and after | **121/121** legitimate resumes completed with no raw byte lost, then passed inventory and `verify_chain`. In **94** cuts where a window was already committed, the first committed snapshot was then deleted. **94/94** resumes refused with zero requests and unchanged artifacts and ledger |
| NEW-05: legacy CLI with a `MetaTrader5` import trap; import bypass; discovery-only | As in section 3 |
| NEW-06 (strict xfail) and its impact bound | Section 8 |

### 6.2 JForex (real Java exporter, mocked history, stub API, Python cross-check)

`run_r2_probes.py` compiles the unmodified exporter with `IndependentR2Probe`. In total, **128/128 cases, 193/193 checks and 150/150 Python inventory checks** passed: 75 folders, each in normal review and launcher-recovery mode. Every refusal also checks that all files in the export folder and the retained store are byte-identical before and after.

| Phase | Scenario | Java restart | Python inventory (normal / recovery) |
|---|---|---|---|
| Tamper and resume | Control (3 committed hours) | Accepted, next request is hour 4 only | ACCEPT / ACCEPT |
| | Final hour, two final hours, or all hours deleted (receipt, seal, CSV) | Refused, 0 calls | REFUSE / REFUSE |
| | Completed Pilot: all receipts deleted; export folder deleted; store deleted; `scope` deleted; store and `request.txt` deleted | Refused, 0 calls. Store **not** re-initialized; no `request.txt` recreated | REFUSE / REFUSE where a folder exists |
| | Final `.committed` deleted (exact `.prepared` retained) | Commit completed from the retained intent with **no reacquisition**: next request is hour 4, committed bytes unchanged | REFUSE / ACCEPT (legitimate interrupted commit) |
| | Final `.committed` and `.prepared`; final `.prepared` only; middle records | Refused, 0 calls | REFUSE / REFUSE |
| | Stale store over current artifacts; stale artifacts over current store | Refused, 0 calls | REFUSE / REFUSE |
| | Receipt, seal and CSV rewritten with recomputed size and SHA-256 | Refused, 0 calls | REFUSE / REFUSE |
| | Substituted head; swapped committed records; planted unknown record | Refused, 0 calls | REFUSE / REFUSE |
| | Foreign file in the store; record outside the request window; `request.txt` edited (approval digest) with the store intact | Refused, 0 calls | REFUSE / REFUSE |
| | **Coordinated rollback of both export folder and store** | **OBSERVED:** accepted, hour 3 re-requested (1 call) | ACCEPT / ACCEPT (by design) |
| Publication cuts | 22 cut points on an instrumented scratch copy: before and after `scope`, `session`, `request`, `IN_PROGRESS` receipt, `prepared`, `seal`, CSV move, final `receipt` and `committed`; plus `reseal` and `recommit` reached only inside recovery after a first cut | 58 cut firings confirmed. Every legitimate recovery accepted with one request: the cut hour when no intent was retained, otherwise the **next** hour. Previously committed bytes unchanged; restart idempotent | Recovered folders ACCEPT / ACCEPT |
| | After each multi-hour cut: first committed CSV deleted; last committed hour deleted; or the cut hour's own staged or committed payload deleted once its intent was retained | Refused, 0 calls, every surviving byte unchanged | REFUSE / REFUSE |

The cut instrumentation is independent of the developer's `java_faults.py`. Its anchors are wrapped in a block, it covers four extra boundaries (`inprogress`, CSV move, `reseal`, `recommit`), and it cuts at the third hour so that earlier committed evidence exists. The developer's own 14-cut sweep was also reproduced: 28/28 recovery and idempotency checks passed.

### 6.3 Commitment independence assessment

Both stores are **siblings** of the export folder: `<folder>.mt5-commitment.sqlite` and `<folder>.jforex-commitment/`. They sit on the same volume, under the same principal and ACL, and are written by the same process. They are independent of deleting, restoring, copying or rewriting the export folder alone (section 6). They are **not** independent of a principal who writes the shared parent, or of a backup and restore of the parent as a unit. The scope binds the absolute destination path, so a review copy elsewhere is refused unless its store is moved with it and the path is identical. This fails closed. The audit found no path that re-creates or shortens a commitment from artifacts. The single reconstruction, a JForex `.committed` record rebuilt after a cut, uses the retained `.prepared` intent and refuses if that intent is missing or differs.

## 7. Individual and combined mutation results

### 7.1 Developer claims reproduced

`mutation_python.py` (unchanged runner) on a disposable R2 worktree gave baseline `dev survived`, `mine survived` and these results:

- **19/21 killed** by the combined suites.
- M02, M07, M09, M10, M20 and M21 survive the developer suites only. M06 and M08 survive the independent suite only.
- **M12** (local earlier-gap check) and **M14** (local chain-anchor set and value check) **survive both**.

`mutation_java.py` (unchanged) gave **7/7 killed** by the developer probes. J4, J5, J6 and J7 now survive the R1 independent probe alone. For J5, the retained commitment now independently refuses the C2 gap.

**Paired removal reproduced exactly as the handoff specifies.** M12 plus removal of `verify_retained(root, plan)` in `verify_chain` fails `test_middle_receipt_removed_is_refused_everywhere`. M14 plus the same removal fails `test_chain_anchor_removed_or_extra_receipt_is_refused`. Removing `verify_retained` alone passes both, because the local checks catch them.

### 7.2 Are M12 and M14 behaviourally redundant?

This was tested beyond the named tests, not accepted on description.

- **M12: redundant within the single-store model.** Windows are captured and committed in plan order, and an abort stops later windows. The committed set is therefore always a prefix. Any local gap followed by a present receipt is also a mismatch between the committed and present sets, refused by `verify_retained`. The same comparison runs in recovery mode. A gap the ledger cannot see would need both stores rewritten.
- **M14: not strictly equivalent.** With M14 applied, an **orphan `.chain` file for a window with no receipt and no commitment is accepted.** The retained check iterates receipts, not anchors. Missing or wrong anchors of committed windows are still refused. An orphan anchor carries no evidence, is overwritten atomically if that window is captured later, and is ignored by inventory. So this is a strictness regression, not evidence loss. It is redundant **for the IQA-04 evidence-integrity threat model**. Because no suite detected it, the audit added `test_orphan_chain_anchor_without_receipt_is_refused`, which kills M14 on its own.

### 7.3 R2 targeted and combined mutants (`mutation_r2.py`)

Baseline: all five suites pass unmutated. Python suites `dev` (developer suites plus `winprep_r2/test_r2.py`), `iqa1` and `iqa2` (this audit). Java suites `dev-jf` (developer and R1 probes, ArchivePathProbe, developer cut sweep) and `iqa2-jf` (`run_r2_probes.py`, Java plus Python cross-check). KILLED = at least one failure.

Two passes were run. The second pass ran after this audit added four cases that target survivors of the first: orphan anchor, rewritten pending, launcher store without export, and foreign, out-of-range and request-edit store cases. The table shows the final result of each mutant. "—" means the suite was not applicable.

| Mutant | Protection removed | dev | iqa1 | iqa2 | dev-jf | iqa2-jf | Disposition |
|---|---|---|---|---|---|---|---|
| M12 | Local earlier-gap check | survived | survived | survived | — | — | **Equivalent** (7.2) |
| M14 | Local anchor set and value check | survived | survived | **KILLED** | — | — | Killed by the orphan-anchor case added here |
| M12+R | M12 and `verify_retained` call in `verify_chain` | KILLED | KILLED | KILLED | — | — | Paired removal detected |
| M14+R | M14 and `verify_retained` call | KILLED | KILLED | KILLED | — | — | Paired removal detected |
| M12+S | M12 and retained committed/present set comparison | KILLED | KILLED | KILLED | — | — | Paired removal detected |
| M14+A | M14 and retained anchor comparison | survived | KILLED | KILLED | — | — | Paired removal detected |
| P01 | `verify_chain` → `verify_retained` | KILLED | KILLED | KILLED | — | — | |
| P02 | Committed vs present receipt set | KILLED | KILLED | KILLED | — | — | |
| P03 | Ledger generation and head chain | survived | survived | **KILLED** | — | — | Only this audit's suite covers MT5 heads |
| P04 | Receipt equals latest committed generation | survived | survived | survived | — | — | Redundant (2-of-3, below) |
| P05 | Local anchor equals retained digest | survived | survived | survived | — | — | Redundant (2-of-3, below) |
| P04+P05 | Both retained comparisons | KILLED | KILLED | KILLED | — | — | Paired removal detected |
| P04+M14 | Retained receipt and local anchor check | KILLED | survived | KILLED | — | — | Paired removal detected |
| P06 | Initialization refuses a ledger with history | survived | survived | **KILLED** | — | — | |
| P07 | Ledger scope (absolute root, plan) | survived | survived | **KILLED** | — | — | |
| P08 | Ledger opened create-on-missing | KILLED | survived | KILLED | — | — | |
| P09 | Recovery validates committed evidence first | KILLED | survived | KILLED | — | — | |
| P10 | `commit_attempt` intent-conflict check | survived | survived | survived | — | — | Redundant: recovery first requires the local pending to match the registered digest, and refuses more than one pending |
| P10+I | P10 and retained intent digest comparison | survived | survived | **KILLED** | — | — | Paired removal detected (rewritten-pending case) |
| P11 | JForex inventory committed record equality | — | — | — | survived | **KILLED** | |
| P12 | JForex inventory "committed artifacts present" | — | — | — | survived | survived | Fail-closed via the next byte comparison (`FileNotFoundError`). Refusal still precedes any use, only less specific |
| P13 | JForex inventory scope binding | — | — | — | survived | **KILLED** | Request-edit case |
| P14 | JForex inventory unexpected retained records | — | — | — | survived | **KILLED** | Foreign and out-of-range store cases |
| P15 | JForex inventory seal needs retained intent | — | — | — | survived | **KILLED** | |
| P16 | Launcher: store without export | survived | survived | **KILLED** | survived | survived | Launcher case |
| P17 | Replay routes committed JForex exports to inventory | KILLED | survived | survived | survived | survived | |
| JR1 | Java "committed hour has receipt, seal, CSV" | — | — | — | survived | survived | Fail-closed via the following checksum of the missing file (`LOCAL_IO_FAILURE`, 0 calls; reproduced) |
| JR2 | Java unexpected retained records | — | — | — | survived | **KILLED** | |
| JR3 | Java seal needs retained intent | — | — | — | survived | **KILLED** | |
| JR4 | Java store required when `request.txt` exists | — | — | — | survived | **KILLED** | |
| JR5 | Java "scope missing while request exists" | — | — | — | survived | survived | Redundant whenever any record exists: the store listing refuses. With no record, nothing remains to protect, and the rebuilt scope binds the same directory and request bytes |
| JR6 | Java fresh run with retained records | — | — | — | survived | **KILLED** | |
| JR7 | Java intent published before seal | — | — | — | KILLED | KILLED | |
| JR8 | Java archive via checked descriptor move (R1 move restored) | — | — | — | survived | survived | Redundant: R2 also refuses a non-plain `interrupted/` before any capture |
| JR8+O | JR8 and that up-front check | — | — | — | **KILLED** | survived | Paired removal detected (O8, ArchivePathProbe) |
| JR9 | Java selected root must equal real path | — | — | — | survived | survived | Redundant: approval `root=` binding refuses an aliased root |
| JR9+A | JR9 and approval bound to the unresolved root | — | — | — | survived | survived | Still refused by the request's `approval_sha256` binding. Residual effect would be aliasing inside the real root, not redirection |

**2-of-3 redundancy (P04, P05, M14).** The local check requires anchor = digest(receipt). The retained checks require digest(receipt) = retained, and anchor = retained. Any two imply the third. Each removal alone is therefore behaviour-preserving for evidence integrity, apart from the orphan anchor case under M14, and each pair is detected.

**Totals.** R1 Python mutants: 19/21 killed by the developer and R1 suites; **20/21** with this audit's suite. M12 is equivalent. R1 Java mutants: 7/7. R2 targeted mutants (excluding pairs): 26 total (P01–P17, JR1–JR9). 18 are killed individually by at least one suite. The other 8 (P04, P05, P10, P12, JR1, JR5, JR8, JR9) are shown to be redundant, either by a killed pair or by a reproduced fail-closed path. No surviving mutant opens a path to evidence loss or reacquisition in the tested threat model. Java mutants ran against the stub API only.

## 8. New material findings and residual gaps

| ID | Severity | Location | Description and reproduction |
|---|---|---|---|
| NEW-06 | **LOW** (pre-existing on R1) | `scripts/mt5_history_export.py:607` (`recover_attempts`), `:569-576` (`commit_attempt` with no retained intent) | **An artifact-only forged `.pending` can reopen a FINAL MT5 window.** Recovery accepts a local `.pending` that extends the committed receipt's attempts by one. With no retained intent registered, `commit_attempt` registers and commits it as a new generation. A pending that extends a FINAL (`OBSERVED`/`CALENDAR_CLOSED`) receipt cannot occur legitimately, because `capture_chunk` is never called for FINAL windows. Reproduction: complete an `OBSERVED` window backed by coverage evidence, then write a `.pending` with status `TIMEOUT` and one appended attempt. Resume commits it and issues **2** mocked requests for the completed window (`test_forged_pending_cannot_reopen_a_final_committed_window`, strict xfail). **Bound** (`test_new06_impact_bound…`): every committed attempt survives; the forged generation stays in the retained chain; the window can return to `OBSERVED` only by matching the plan's independent row count and SHA-256; requests stay within the approved plan and approval. Not a loss of committed evidence and not out-of-scope acquisition. **Remedy:** refuse in recovery any pending for a window whose latest committed receipt is FINAL. |
| NEW-07 | **LOW, NOT VERIFIED** (static) | `scripts/mt5_history_export.py:542` (`archive_partial`), `:778-782` (`raw` and `checkpoints` check) | **MT5 Python archive paths do not detect Windows junctions.** They refuse `is_symlink()` only. On Windows, CPython reports a directory junction as not a symlink: `os.lstat` sets `S_IFLNK` only for `IO_REPARSE_TAG_SYMLINK`, which is why 3.12 added `is_junction()`. So a junction planted at `raw/interrupted` would let `os.replace` move uncommitted staging bytes out of the private folder with **no refusal**. A junction at `raw` would redirect all snapshot writes. Inventory's `resolve()` checks would refuse afterwards, but the move happens first. This is the MT5 analogue of the R1 Java O8 defect, which R2 fixed only for Java. It needs write access inside the private operation folder, the same precondition as O8. A Linux bind mount is not equivalent, because rename fails there with EXDEV. No Windows host was available. **Remedy:** refuse `is_junction()` or `resolve() != path` before archival and directory use, and add the MT5 path to the hosted junction probe. |

Other observations, none of them defects:

- By code inspection, a refused JForex run on a deleted export folder still creates an empty folder and `.capture.lock` before `bindPlan` refuses: `onStart` creates the directory first. No evidence is involved, and the probe confirmed that no `request.txt` is recreated.
- The MT5 ledger uses SQLite's default rollback journal. After a crash, a hot `<folder>.mt5-commitment.sqlite-journal` must be retained with the database. The runbook's custody paragraph names only the database file.
- Several new protections were caught only by this audit's suites (P03, P06, P07, P11, P13, P14, P16, JR2–JR4, JR6). The developer's R2 tests are thinner than the remediation report implies. The new suites in `scripts/winprep_r2_iqa/` should be kept in CI.
- Artifact-presence checks P12 and JR1 fail closed through a generic I/O error rather than their specific message.

## 9. Confirmation of the six previously closed findings

| ID | Status on R2 | Evidence |
|---|---|---|
| IQA-01 Unauthorized acquisition | **FIXED** (still) | R1 matrices pass: 15 stage/approval combinations, 7 CLI argument sets, 12 worker mutations, launcher matrix. M01–M05 and J1, J2 killed. Legacy entry points now retired (NEW-05). |
| IQA-02 JForex settings tampering | **FIXED** (still) | Provenance, approval-reuse, resume-change and destination-substitution cases pass. M06–M09 and J1, J7 killed. The scope record now also binds exact request bytes and the canonical destination. |
| IQA-03 Orphan overwrite | **FIXED** (still) | Java O1–O7 met. M10 and J3, J4, J6 killed. Unknown retained records are now also refused (JR2). |
| IQA-05 Interrupted first run | **FIXED** (still) | R1 28-cut sweep passes. The R2 121-event sweep includes SQLite commits. M16–M18 killed. Power loss remains **NOT VERIFIED**. |
| IQA-06 Duplicate evidence IDs | **FIXED** (still) | Duplicate-key, traversal, symlink and case-fold cases pass. M19–M21 killed. |
| IQA-07 Ambiguous Windows instructions | **FIXED** (still) | SHA pin, per-step exit checks and stage tables retained. NEW-04 additions above. |

## 10. Regression, hosted CI and protected-boundary results

| Check | Result |
|---|---|
| `pytest tests scripts` (candidate only) | **410 passed** locally: 161 `tests/` + 249 `scripts/`, of which 83 are imported R1 independent cases and 13 developer R2 cases. Hosted regression job: 410 passed. |
| Four former strict xfails | Pass as ordinary tests: `test_new01_tail_truncation_is_detected`, `test_new01_jforex_tail_truncation_is_detected`, `test_new02_coordinated_rewrite_is_detected`, `test_new05_legacy_probe_limited_to_winprep_pilot_dates`. |
| With this audit's suite | 435 passed and 1 strict xfail (NEW-06). |
| `bash scripts/test_phase_02b_sq.sh` | PASS: pip check; dataset guard; 161 `tests/`; parity; fixture totals 9/420/487/30000; byte-identical golden fixture regeneration; Pages build; data-pipeline 12, 6 and 14. |
| `node web/tests/parity.mjs` | 9 cases, 420 trades, 30,000 bars match. 48 manual execution, 14 invalid config, 2 annualization and 4 precision-boundary cases pass. |
| Engine baseline | `git diff --quiet 355673b9 65ab092 -- xauusd ':(exclude)xauusd/data_pipeline' web`: empty. |
| Protected paths | `git diff --quiet 7ec01c1 65ab092 -- xauusd web tests configs data requirements.txt requirements-data.txt '**/*05[bBcC]*' 'reports/phase_*/**'`: empty. `git diff --check`: clean. |
| Archived evidence | `reports/phase_02b_{alt2q,ev_r2,hdr,hdr2}/SHA256SUMS` OK in place. `reports/phase_02b_hdr2_r1/SHA256SUMS` OK in the `726a239` tree. |
| Dataset and credential guards | `check_dataset_commit.py` exit 0. The R1→R2 patch has no binary, CSV, JAR, ZIP, SQLite or executable. A credential-pattern scan of added lines found only test variable names (`token`). The hosted credential guard passed. |
| Read-only broker API | `-k read_only_broker_calls` passed. MT5 exporter SDK calls are limited to `initialize`, `terminal_info`, `account_info`, `symbol_info(_tick)`, `symbols_get`, `version`, `last_error`, `copy_rates_range`, `copy_ticks_range` and `shutdown`. No `getEngine`, `submitOrder`, `IEngine` or `IClient` in the JForex sources. |
| Hosted CI `47528159500` | Exact candidate `head_sha`. `regression`: 161, 12, 6, 14 and 410 passed; protected-path and credential guard passed. `jforex-compile`: vendor hash OK, developer and R1 independent probes, legacy refusal, archive probe and 14 cuts passed. Windows Server 2025 (`windows-2025-vs2026`, 20261129.326.1), **Windows PowerShell 5.1.26100.33822** and **PowerShell 7.6.10**: 77 Python cases, native junction refusal with staging preserved, 8 launcher refusals (exit 2), and the silent positive JForex preflight and Pilot preparation, which throws on any deviation. |

## 11. Crash-recovery assessment and residual limitations

**Crash recovery: no ordinary crash-recovery defect found.**

- **MT5:** every one of 121 process-level cut points resumes deterministically without losing raw bytes. Intent, artifact publication and the final ledger commit are ordered so that a resume completes only the single registered intent, after re-verifying committed evidence. A stale local pending identical to the committed receipt is cleared. A missing registered pending is refused.
- **JForex:** all 22 cut points, including cuts inside recovery, recover idempotently. Once the exact final receipt is retained as `.prepared`, the hour is completed from verified staging rather than re-requested.
- **Both:** combining any cut with loss of committed evidence, or of the intended payload, is refused with zero requests.

Residual limitations (accurately bounded, none conceals a single-store loss):

1. **Coordinated rewrite or rollback of both stores** is undetectable, and was observed. Authenticity or full-rollback resistance would need independently controlled, monotonic external custody. That is not promised, and not required here.
2. **Integrity, not authenticity.** SHA-256 compares against a same-principal store. Approvals are fixed strings that show intent, not identity.
3. **Power loss and NTFS ordering: NOT VERIFIED.** All fault injection was in-process. `syncDirectory`/`sync_directory` are no-ops on Windows. SQLite `synchronous=EXTRA` relies on the volume honouring flushes.
4. **Windows path races.** There is no `SecureDirectoryStream`, so check-then-move is non-atomic against a concurrent privileged writer. NEW-07 is open for MT5 junctions.
5. **Vendor JAR not used locally.** Real-JAR behaviour comes from hosted jobs only. This audit's own Java probe was stub-only.
6. **Hosted Windows ≠ owner desktop.** Runners are administrator sessions on Windows Server with a permissive execution policy, a synthetic executable and no broker. Execution policy and GP, standard-user ACLs, `w32tm`, JForex sandbox root equality, Full-access-disabled behaviour, Ctrl+C timing and low disk are **NOT VERIFIED**.
7. **Pre-R2 artifacts** have no commitment and are not adopted. They require separate archived-tool review, as documented.
8. NEW-06 and NEW-07 (LOW), section 8.

## 12. Owner desktop readiness and final authorization matrix

**Owner desktop readiness:** the candidate is engineering-ready for the owner's **local preflight and connectivity-only checks** on `65ab0920492d1e26d9021d6920da52a74124e404`. These are the runbook's execution-policy, ACL, time, Python and preflight steps, XM discovery without `-Symbol` or `-Run`, and JForex UI checks without starting a strategy. Preconditions:

- Pin the implementation SHA. The QA commit is not on the runbook's single-branch clone.
- Treat every refusal as a stop and preserve both the export folder and its sibling store, plus any `-journal` file.
- Keep separately versioned custody of the commitment stores.

**It is not ready for any historical stage.** Fixing NEW-06 and NEW-07 before the Pilot is recommended. If they are not fixed, the owner should explicitly accept them in writing. The Pilot additionally needs a successful owner-desktop JForex positive path: root equality and approval-file access with Full access disabled.

| Gate | Status |
|---|---|
| Engineering remediation | **PASS WITH LIMITATIONS**: NEW-01 and IQA-04 fixed; NEW-02, NEW-03 mitigated with limitations; NEW-04, NEW-05 fixed; NEW-06, NEW-07 LOW open |
| Independent QA | **PASS WITH LIMITATIONS** |
| Hosted Windows verification | **PASS (hosted scope only)**: run 47528159500, PowerShell 5.1.26100.33822 and 7.6.10, refusal paths, native junction, synthetic positive preparation |
| Owner desktop integration | **NOT VERIFIED** |
| Broker connectivity (XM, Dukascopy) | **NOT VERIFIED** |
| Historical UTC | **NOT VERIFIED** |
| Real historical coverage | **NOT VERIFIED** |
| Bounded historical Pilot | **NO-GO / NOT AUTHORIZED** |
| Full acquisition | **NOT AUTHORIZED** |
| Provider qualification | **NOT QUALIFIED** |
| Phase 04 | **NOT AUTHORIZED** |

Remaining gates, in order:

1. Optionally remediate NEW-06 and NEW-07, with a delta re-audit.
2. Owner desktop preflight and connectivity on the pinned SHA.
3. Separate written owner authorization for one bounded Pilot per provider.
4. Independent review of the Pilot evidence, including UTC mapping and coverage.
5. Separate Full authorization.
6. Provider qualification.
7. A Phase 04 decision.

No broker, demo or live session was opened. No real historical data was requested, no credential was used, no trade was placed, and no approval was issued. The implementation was not modified, nothing was merged into `main`, and no provider was qualified.

## 13. Reproduction

~~~bash
cand=65ab0920492d1e26d9021d6920da52a74124e404; r1=7ec01c10eb0942fb15b32d4912367aefd66f3ee8
git switch --detach "$cand"; git status --porcelain             # clean
git checkout claude/phase-02b-hdr2-winprep-r2-iqa -- scripts/winprep_r2_iqa
python -m pytest -q tests scripts                               # 435 passed, 1 xfailed
python -m pytest -q --runxfail scripts/winprep_r2_iqa -k forged # NEW-06 reproduces
python -m scripts.winprep_r2_iqa.run_r2_probes "$JAR_OR_STUB" . # IQA-R2 … all expectations met
scratch=$(mktemp -d); git worktree add --detach "$scratch/r1" "$r1"
git archive 93d3c7a scripts/winprep_r1_iqa | tar -x -C "$scratch/r1"
cp -r scripts/winprep_r2_iqa "$scratch/r1/scripts/"
(cd "$scratch/r1" && python -m pytest -q --runxfail scripts/winprep_r2_iqa)        # 23 failed on R1
(cd "$scratch/r1" && bash scripts/winprep_r1_iqa/run_java_probes.sh "$PWD")        # O8 moved, C3 calls=1
git worktree add --detach "$scratch/mut" "$cand"; cp -r scripts/winprep_r2_iqa "$scratch/mut/scripts/"
python scripts/winprep_r1_iqa/mutation_python.py "$scratch/mut" "$(command -v python)"
python scripts/winprep_r1_iqa/mutation_java.py "$JAR_OR_STUB" "$scratch" "$PWD"
python "$scratch/mut/scripts/winprep_r2_iqa/mutation_r2.py" "$scratch/mut" "$(command -v python)" "$JAR_OR_STUB"
~~~

`$JAR_OR_STUB` is the official JForex API 2.13.99 JAR (SHA-256 `bad5923e…6ac2`). Where it is unreachable, use the stub classes generated by `run_java_probes.sh`, and record that the result is stub-only.
