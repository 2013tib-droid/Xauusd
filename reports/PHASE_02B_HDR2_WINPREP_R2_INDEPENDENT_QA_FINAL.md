# Phase 02B HDR2 WINPREP R2 — final independent QA report (continuation audit)

This report completes the interrupted independent audit of R2. It supersedes the verdict, findings and authorization sections of [`PHASE_02B_HDR2_WINPREP_R2_INDEPENDENT_QA.md`](PHASE_02B_HDR2_WINPREP_R2_INDEPENDENT_QA.md) (the "first-session report"). The first-session report stays the record of the evidence it describes, which this audit reproduced (section 2).

## 1. Executive verdict

| Item | Result |
|---|---|
| Candidate audited | **`65ab0920492d1e26d9021d6920da52a74124e404`**, the pin. The branch head `c40def5` (docs only) was **not** substituted |
| Overall independent QA verdict | **PASS WITH LIMITATIONS for the R2 remediation scope (NEW-01 to NEW-05). Not ready for any historical stage** |
| NEW-01 / IQA-04 | **FIXED**. Reproduced independently |
| NEW-02 / NEW-03 | **MITIGATED WITH LIMITATIONS**. For NEW-02 the limitation is wider than the first session recorded (NEW-08) |
| NEW-04 / NEW-05 | **FIXED** (documentation) / **FIXED** |
| New finding from this continuation | **NEW-08 MEDIUM** (implementation defect, pre-existing on R1): an artifact-only `.pending` for an MT5 window that has **no** committed receipt is committed during recovery without lineage or consistency checks. It can suppress provider requests with fabricated empty reads, or put fabricated rows into replay output. The retained ledger then vouches for the forgery |
| Earlier findings, re-assessed | NEW-06 LOW stands, as a special case of NEW-08; its proposed remedy alone does not close NEW-08. NEW-07 LOW: the code path is now **confirmed under emulated junction semantics**, still **NOT VERIFIED** on Windows |
| Surviving Python mutants | **M12: the first-session "equivalent" disposition is withdrawn.** M12 is killed by an out-of-order forged-pending probe. It is the only detector of a non-prefix committed set, though removing it adds no attacker capability beyond NEW-08. **M14: redundancy confirmed** for committed windows; orphan anchors only (killed by the first-session orphan-anchor case) |
| Operational authorization | **None.** Bounded Pilot **NO-GO**. NEW-08 must be remediated and delta re-audited before a Pilot authorization request (section 9) |

All results come from synthetic fixtures and mocked providers. Nothing in this report authorizes a live pilot, full historical acquisition, provider qualification or Phase 04.

## 2. Recovery and reproduction of the first-session evidence

The interrupted session persisted one commit, `8ca42459d38c7d29bcd7e72f9e40be434828d6de`, on `claude/phase-02b-hdr2-winprep-r2-iqa`. Its parent is exactly the candidate. It adds only the first-session report and `scripts/winprep_r2_iqa/{test_independent_r2.py, IndependentR2Probe.java, run_r2_probes.py, mutation_r2.py}`. No uncommitted work from that session was recoverable, and none was needed. Every claim below was re-run here on a clean detached checkout of the candidate, not copied:

| First-session claim | Reproduced here | Result |
|---|---|---|
| `pytest tests scripts` with the R2 QA suite: 435 passed, 1 xfailed | Yes | **435 passed, 1 xfailed** (Python 3.12.3, pinned `requirements-data.txt`) |
| NEW-06 reproduces with `--runxfail` | Yes | The FINAL window is re-requested (`provider.calls == ['2020-01-15T…']`) |
| `run_r2_probes.py`: 128 cases, 193 checks, 150 Python checks | Yes | **128 / 193 / 150, 0 failures** (stub API, see 2.1) |
| R1 Java independent probe on R2: O8 refused, C3 0 calls | Yes | `INDEPENDENT-JF: all expectations met`; O8 `moved through link=false`; C3 `calls=0 status=RECEIPT_MISMATCH` |
| `mutation_python.py`: 19/21 killed; M12 and M14 survive both suites | Yes | Identical per-mutant table |
| `mutation_r2.py` targeted and paired table | Yes | Identical per-mutant table (section 5.3) |
| R1 baseline: R2 QA suite 23 failed, 3 passed | Yes | **23 failed, 3 passed** on `7ec01c1` |
| `scripts/test_phase_02b_sq.sh`, `node web/tests/parity.mjs` | Yes | Exit 0; parity 9 cases, 420 trades, 30,000 bars |
| Protected paths, engine baseline, `git diff --check` | Yes | Unchanged vs `7ec01c1`; `xauusd`/`web` identical to `355673b9`; clean |
| Archived `SHA256SUMS` (alt2q, ev_r2, hdr, hdr2; hdr2_r1 in `726a239`) | Yes | All OK |
| Dataset guard, read-only broker call test | Yes | Exit 0; passed |
| Hosted CI run `47528159500` | Yes, via the GitHub API and the **job logs** | `head_sha` of the run and of all four jobs equals the candidate; all `success`. Logs show `jforex-api.jar: OK`, PowerShell `5.1.26100.33822` and `7.6.10`, 77 Python cases per Windows job, 8 launcher refusals with exit 2 per job, `Junction created …` followed by `Redirected archive … refused … PASS`, and `mocked requests=0` for the legacy strategy |

**Additional control (new).** In a disposable worktree, a semantically null edit was appended to each file the launcher fingerprints (`mt5_history_export.py`, `winprep.py`, `inventory.py`, `validate_broker_history.py`, `hdr2_evidence.py`). Every developer, R1 and R2 QA suite still passed: 232 passed, 5 xfailed. So no "KILLED" in either mutation table comes from the launcher's clean-checkout refusal. This audit did hit exactly that false kill once in its own launcher probes, and fixed the probe.

### 2.1 Evidence that could not be reproduced here

- **Vendor JAR.** `www.dukascopy.com` is refused by this environment's egress proxy (HTTP 403 at CONNECT), as in the first session. All local Java results, including `IndependentR2Probe` and the JR mutants, are **stub-API only**. Real-JAR evidence is the hosted `jforex-compile` job, whose log was read here.
- **Windows.** No Windows host was available. Hosted Windows evidence is taken from the job logs. Owner-desktop behaviour remains **NOT VERIFIED**.
- **Power loss.** Not reproducible in-process; remains **NOT VERIFIED**.

## 3. Outstanding adversarial probes (completed in this continuation)

New source: `scripts/winprep_r2_iqa/test_continuation_r2.py`, 18 cases: **14 passed, 4 strict xfail**. Each xfail is pinned to `raises=AssertionError` and fails on its intended assertion message with `--runxfail`. Full regression with this file: **449 passed, 5 xfailed**.

### 3.1 Forged pending recovery — NEW-08

`recover_attempts` constrains a local `.pending` against a committed receipt **only if a receipt already exists** (`if marker.exists(): … attempts[:-1] == old["attempts"]`). For a window with no receipt it checks only plan fingerprint, window bounds and file name. With no retained intent registered, `commit_attempt` then registers and commits it as a new generation. `verify_checkpoint` checks stability only for `OBSERVED`, not for `STABLE_COVERAGE_UNKNOWN`.

| Probe (artifact-only write; ledger untouched) | Result |
|---|---|
| **Control:** genuine crash between local `.pending` and intent registration on a window with no receipt | The genuine pending always has **one attempt, `history_sync=UNKNOWN`**, and no stability-derived status. Resume recovers it and `verify_chain` accepts. Passed |
| Forged pending with **two fabricated `SDK_NO_HISTORY` reads** for a never-requested window (strict xfail) | Committed. Resume issues **0 requests for that window** while every neighbour gets 2 (`MAX_EMPTY_READS` reached from fabricated history). The ledger retains the forged generation; `verify_chain` accepts |
| Impact bound for the empty variant | Outcome is never `COMPLETE`, `coverage_verified=false`, `statuses` counts the forged `SDK_NO_HISTORY`. In Pilot evidence it reads as a provider gap the provider was never asked about |
| Forged pending with **fabricated rows** claiming `STABLE_COVERAGE_UNKNOWN` / `VERIFIED_STABLE` / `EVIDENCE_MAPPED` for a never-requested window, followed by a resume that disconnects again (strict xfail) | Committed. `verify_chain` and inventory accept; `mt5_sources` (replay) **yields the fabricated snapshot**. One read cannot legitimately produce `VERIFIED_STABLE`, and the first read of a resume never confirms stability (`last_read = None`) |
| Impact bound for the fabrication variant | The chunk counts as `non_observed_chunks` and the aborted windows as `unattempted_chunks`. Both are in the validator's `serious` list, so `diagnostic_checks_ok=false` and output stays `DIAGNOSTIC_ONLY`. `OBSERVED` cannot be forged without the plan's independent coverage digest; `CALENDAR_CLOSED` cannot be forged without plan closure evidence |
| **Out-of-order** forged first-attempt pending for window 5 while windows 3–4 have no receipt | Committed during recovery, giving a **non-prefix committed set**. `verify_retained` alone **accepts** it; only the R1 local gap check refuses ("missing an earlier checkpoint"). The forgery stays retained and the operation is refused on every surface from then on (fail-closed, but permanently blocked) |
| Same three probes on R1 `7ec01c1` | Identical behaviour: **pre-existing**, not an R2 regression |
| JForex counterpart | Not affected. JForex registers `.prepared` in the retained store **before** publishing a seal (JR7), so artifact files for an hour without a store record are refused (first-session probes "final `.committed` and `.prepared` deleted" and "seal needs retained intent", reproduced here) |

**Classification: implementation defect, MEDIUM, pre-existing.** It is not a documented limitation. The remediation report (line 9) says recovery "can complete that exact intent only after checking the unaffected committed evidence". The unregistered-pending path accepts content that no legitimate crash can produce. The precondition, write access inside the private operation folder, is the same as for NEW-01 (MEDIUM), NEW-06 and NEW-07. MEDIUM rather than LOW because:

- R2 makes the retained ledger the integrity reference, and here the ledger attests fabricated provider responses.
- The empty variant falsifies exactly the coverage evidence the Pilot exists to produce.
- The fabrication variant puts fabricated rows into replay output.

It is not HIGH because it cannot produce `OBSERVED` or `COMPLETE` and is always visible as a serious diagnostic flag.

**Remedy (preferred):** make MT5 ledger-first like JForex. Register the intent digest in the ledger before writing the local `.pending`, and treat an unregistered `.pending` as illegitimate: archive it, never commit it.

**Remedy (minimum):** when no intent is registered, accept a pending only if one of these holds:

- (a) The window has no receipt, every earlier plan window has a committed receipt, and the pending has exactly one attempt with `history_sync=UNKNOWN` and a single-read status.
- (b) The pending extends a **non-FINAL** receipt by exactly one attempt. This also closes NEW-06.

In addition, apply the last-two-attempts stability check to `STABLE_COVERAGE_UNKNOWN`. Count `MAX_EMPTY_READS` only over reads the ledger registered.

### 3.2 Retained commitment reconciliation

| Probe | Result |
|---|---|
| One window's receipt and anchor rolled back to its **previous committed generation**, newer snapshot removed (consistent single-window restore from backup) | Refused by resume, inventory, replay and `verify_chain`; zero requests; artifacts and ledger unchanged |
| Ledger restored from an older backup: last 1 or last 3 generations removed **without** recomputing heads (the remaining chain is still valid) | Refused everywhere, unchanged |
| Ledger with a second `operation` scope row | Refused everywhere, unchanged |
| First-session reconciliation cases (stale ledger, stale artifacts, substituted or swapped heads, removed tail with recomputed heads, symlinked ledger, moved folder) | Reproduced (part of the 435-case run) |

No reconciliation defect was found. The single exception is the non-prefix state in 3.1, which arises from recovery and not from reconciliation.

### 3.3 Interruption archive redirection — NEW-07

| Probe | Result |
|---|---|
| Control: symlink at `raw/interrupted` with an uncommitted `.csv.part` | Refused ("Linked interruption archive"); staging intact; outside empty |
| **Emulated junction:** the same link with `Path.is_symlink()` returning `False` for it only. CPython on Windows reports junctions this way; resolution still follows the link, as on NTFS (strict xfail) | **Staging bytes moved outside the private folder** with no refusal |
| Impact under emulation | `verify_chain` and inventory then **accept**. The `interrupted/` directory is not part of the chain, so no later surface notices. Only uncommitted staging bytes leave; committed evidence is not affected |
| R1 `7ec01c1` | Identical: pre-existing |
| Hosted Windows junction probe (`ArchivePathProbe`) | Exercises the **Java** exporter only; the MT5 Python archive path has no hosted junction coverage |

**Classification: implementation defect, LOW, NOT VERIFIED on Windows.** The emulation confirms the code relies solely on `is_symlink()`. Whether a real junction behaves identically still needs a Windows run. **Remedy:** refuse `is_junction()` or `resolve() != absolute()` for `interrupted/`, `raw/` and `checkpoints/` before any move or write, and add the MT5 path to the hosted junction probe.

### 3.4 Launcher safety

| Probe | Result |
|---|---|
| MT5 launcher (`winprep.xm`, mocked worker): window folder deleted, sibling ledger retained, `-Resume` | Refused ("retained committed"); zero history requests |
| MT5 launcher: **one wildcard deletion** `trial-20200115*` removes the window folder **and** its same-prefix sibling `trial-20200115.mt5-commitment.sqlite`, then `-Resume` (strict xfail) | The window is **re-requested** (within the approved plan and approval), although the operation folder's own `*.result.json` records show the window finished |
| JForex launcher, same deletion (code inspection) | The approval file lives in `<run>-operation/`, so it survives. `jforex()` re-emits the settings and the desktop exporter starts a fresh export. The launcher itself issues no history request |
| PowerShell wrappers (static) | `$ErrorActionPreference='Stop'` for validation, `Continue` only around the native call with `$PSNativeCommandUseErrorActionPreference=$false`, and `exit $LASTEXITCODE` preserved. `Push-Location -LiteralPath`, arguments passed as an array (no `Invoke-Expression`), WindowsApps Python stub refused, `ValidateSet` on stage and source. Environment variables restored in `finally`. Hosted: 8 refusals with exit 2 on 5.1 and 7 |
| Launcher path handling | `child()` refuses names outside `[A-Za-z0-9][A-Za-z0-9_-]{0,79}`, reserved device names, and any `resolve() != path` at the window and lock level |

**Classification of the wildcard case: documented threat-model limitation** (loss of both stores), not an implementation defect. It is recorded because the sibling naming makes a single, ordinary operator action remove both stores. The launcher also holds an independent witness (operation event records) that it does not consult. **Hardening suggestion:** on `-Resume`, refuse a missing window whose operation events record a finish. Also keep the ledger outside the window's name prefix, or warn about it in the runbook custody paragraph.

### 3.5 Retired legacy entry points

| Probe | Result |
|---|---|
| AST sweep of `scripts/**/*.py` (excluding tests and QA) for `copy_rates_*`/`copy_ticks_*` | Only `scripts/mt5_history_export.py` |
| Sweep of `scripts/**/*.java` for `getHistory()` (excluding `Proxy`-based synthetic harnesses) | Only `scripts/JForexHistoryExport.java`. The legacy `JForexHistoryProbe` keeps only inert `@Configurable` fields, prints `AUTHORIZATION_REQUIRED` and stops |
| `probe_mt5_history.py` | No `MetaTrader5` import or `initialize`; `probe()` raises "disabled"; `main()` exits via `parser.error` |
| First-session NEW-05 cases (CLI argument sets, import trap, discovery-only) and hosted `mocked requests=0` | Reproduced |
| Name collision: `scripts/hdr2_r1_qa/JForexHistoryProbe.java` (developer synthetic harness) and the legacy `scripts/JForexHistoryProbe.java` | Compiled into separate class directories in CI; no cross-loading. Observation only |
| `docs/MT5_LOCAL_DATA_PROBE_RUNBOOK.md`, `docs/JFOREX_LOCAL_DATA_PROBE_RUNBOOK.md` (last changed in `dfa8bb9`, ALT phase) | **Still instruct running the retired entry points.** Following them yields the refusal, so this is fail-closed. INFO: add a retirement banner pointing to the owner runbook |

## 4. NEW-01 to NEW-05 closure (final)

| ID | Status | Basis |
|---|---|---|
| NEW-01 Silent tail truncation | **FIXED** | First-session matrices reproduced. New reconciliation cases (3.2) refused |
| NEW-02 Receipt rewriting | **MITIGATED WITH LIMITATIONS** | Rewriting of **committed** receipts is refused in both providers. Remaining: coordinated rewrite of both stores (documented), and **fabrication of uncommitted MT5 windows through recovery (NEW-08, defect)**, of which NEW-06 is a special case |
| NEW-03 Archive redirection | **MITIGATED WITH LIMITATIONS** | Java fixed (hosted native junction). MT5 Python path open (NEW-07) |
| NEW-04 Windows runbook | **FIXED** (documentation) | Unchanged from first session. Owner desktop policy, ACL and clock steps NOT VERIFIED |
| NEW-05 Legacy acquisition | **FIXED** | 3.5 |
| IQA-01, -02, -03, -05, -06, -07 | Still closed | Reproduced via the R1 independent suite (83 cases) and mutation tables |

## 5. Surviving Python mutants and the claimed redundant protection

The handoff claims that M12 (local earlier-gap check) and M14 (local chain-anchor check) survive because `verify_retained` protects the same property redundantly.

### 5.1 Paired removal (claim reproduced)

M12+R, M14+R (also removing the `verify_retained` call) and M12+S (also removing the retained committed/present set comparison) are killed by all three Python suites. M14+A (also removing the retained anchor comparison) is killed by iqa1 and iqa2. Removing `verify_retained` alone is caught by the local checks. **For deletion-based gaps and anchor tampering of committed windows, the redundancy claim holds.**

### 5.2 M12 — redundancy does not hold for recovery-created gaps

The first session called M12 "equivalent" on the argument that the committed set is always a plan-order prefix. **That argument is false under artifact-only recovery:** a forged first-attempt pending for a later window is committed by `commit_attempt` and creates a non-prefix committed set. `verify_retained` compares committed against present receipts, which agree, so it accepts. Only M12's local check refuses.

- With M12 applied, `test_out_of_order_forged_pending_is_refused_by_the_local_gap_check` **fails** (killed). Every other case in all suites still passes.
- Under M12 the gapped chain passes `verify_chain` and inventory. Resume continues, re-captures the gap windows and re-captures the forged window. The forgery remains as an extra retained generation.

**Disposition: not equivalent; non-redundant detector of non-prefix committed state.** Removing it does not add attacker capability beyond NEW-08, because an in-order forgery achieves the same effect with M12 present. If NEW-08 is fixed with a plan-order rule (3.1, remedy (a)), M12 becomes redundant. **Keep M12.**

### 5.3 M14 — redundancy confirmed

M14 survives the developer suites, the R1 suite and this continuation suite. It is killed only by the first-session `test_orphan_chain_anchor_without_receipt_is_refused`. For committed windows, any two of the checks anchor = digest(receipt), digest(receipt) = retained, anchor = retained imply the third (P04, P05, M14 each survive alone; every pair is killed). Under M14 the only accepted deviation is an orphan `.chain` for a window with no receipt and no commitment. That file carries no evidence, is ignored by inventory and is overwritten atomically on capture. **Disposition: redundant for evidence integrity; strictness regression only; now detected.**

### 5.4 Targeted mutation table (reproduced)

`mutation_r2.py` (unchanged runner, disposable worktree, stub API) reproduced the first-session table row for row. Each mutant below survives its single removal; every one of them either has a killed pair or reproduces a fail-closed path:

- P04, P05 and M14: 2-of-3 redundancy.
- P10: P10+I killed.
- P12 and JR1: fail-closed through a generic I/O error.
- JR5: redundant via the store listing.
- JR8: JR8+O killed.
- JR9: approval root binding.

M12 is re-dispositioned per 5.2. Java mutants are **stub-API only**.

## 6. Severity-ranked findings

| Rank | ID | Severity | Kind | Location | Summary | Status |
|---|---|---|---|---|---|---|
| 1 | **NEW-08** | **MEDIUM** | Implementation defect (pre-existing on R1) | `scripts/mt5_history_export.py:607-634` (`recover_attempts`), `:569-576` (`commit_attempt` without intent), `:638-660` (`verify_checkpoint`) | Artifact-only pending for a window without a receipt is committed unchecked: request suppression via fabricated empty reads; fabricated rows reach replay; out-of-order forgery leaves a non-prefix committed set and permanent refusal | **Open — blocks Pilot readiness** |
| 2 | NEW-06 | LOW | Implementation defect (pre-existing) | `scripts/mt5_history_export.py:623-626` | Forged pending appended to a FINAL window reopens it. Special case of NEW-08 | Open; fix together with NEW-08 |
| 3 | NEW-07 | LOW | Implementation defect, **NOT VERIFIED** on Windows (confirmed under emulation) | `scripts/mt5_history_export.py:542-551` (`archive_partial`), `:778-782` | MT5 archive checks `is_symlink()` only; a junction moves uncommitted staging bytes out of the private folder and later surfaces do not notice | Open |
| — | LIM-1 | — | Documented limitation | Retained stores | Coordinated rewrite or rollback of both stores is undetectable (observed for JForex); integrity, not authenticity | Accepted by design |
| — | LIM-2 | — | Documented limitation (new observation) | Store naming and launcher | One wildcard deletion removes a window and its same-prefix sibling store; launcher `-Resume` re-requests within the approved plan despite its own finish records | Hardening suggested (3.4) |
| — | LIM-3 | — | Documented limitation | Windows paths | No `SecureDirectoryStream`; check-then-move races against a concurrent privileged writer | Accepted |
| — | OBS-1 | INFO | Documentation | `docs/*_LOCAL_DATA_PROBE_RUNBOOK.md` | Retired entry points still documented as runnable (fail-closed) | Banner suggested |
| — | OBS-2 | INFO | Documentation | Runbook custody | SQLite hot `-journal` sidecar not named (first session) | Open |
| — | OBS-3 | INFO | Behaviour | JForex `onStart` | A refused run on a deleted export folder creates an empty folder and `.capture.lock` (first session) | No evidence impact |
| — | OBS-4 | INFO | Coverage | Developer suites | Several R2 protections are caught only by the independent suites (P03, P06, P07, P11, P13–P16, JR2–JR4, JR6), and M12's recovery case only by this continuation suite | Keep `scripts/winprep_r2_iqa/` in CI |

## 7. Test results (this continuation)

| Run | Result |
|---|---|
| `pytest tests scripts` on the candidate with all QA sources | **449 passed, 5 xfailed** (strict: NEW-06, NEW-08 ×2, NEW-07 emulated, LIM-2) |
| `test_continuation_r2.py` alone | 14 passed, 4 xfailed; with `--runxfail` the 4 fail on their intended assertions |
| `test_continuation_r2.py` NEW-08/NEW-07 cases on R1 `7ec01c1` | Same failures: pre-existing |
| First-session suites (reproduction) | 435 passed / 1 xfailed; R1 baseline 23 failed / 3 passed; `run_r2_probes` 128/193/150 |
| Null-mutant control | 232 passed, 5 xfailed with all fingerprinted files dirty |
| M12 / M14 vs continuation suite | M12 **KILLED** (1 case); M14 survived (killed by the first-session orphan-anchor case) |
| `bash scripts/test_phase_02b_sq.sh` | Exit 0 |
| `node web/tests/parity.mjs` | 9 cases, 420 trades, 30,000 bars; 48 manual, 14 invalid-config, 2 annualization, 4 precision-boundary cases |
| Guards | Protected paths unchanged; engine identical to `355673b9`; dataset guard 0; archived checksums OK; read-only broker test passed |
| Hosted CI `47528159500` | Exact candidate SHA; 4/4 jobs success; job logs inspected |

## 8. Residual risks

1. **NEW-08** until fixed: the MT5 retained ledger can attest fabricated, never-requested provider responses for uncommitted windows.
2. **NEW-07** on real Windows: uncommitted staging can be redirected by a junction inside the private folder; unverified natively.
3. **Same-principal stores:** coordinated rollback or rewrite of both stores, and single-action deletion of both (LIM-1, LIM-2).
4. **Power loss / NTFS ordering:** NOT VERIFIED. Directory sync is a no-op on Windows, and `synchronous=EXTRA` relies on the volume honouring flushes.
5. **Vendor JAR locally unavailable:** local Java evidence is stub-only; real-JAR evidence is hosted only.
6. **Hosted Windows ≠ owner desktop:** the following are all NOT VERIFIED:
   - execution policy and Group Policy, standard-user ACLs, `w32tm`;
   - JForex sandbox root equality and behaviour with Full access disabled;
   - Ctrl+C timing and low disk.
7. **Pre-R2 artifacts** carry no commitment and are not adopted.

## 9. Authorization matrix and sign-off

| Gate | Status |
|---|---|
| Engineering remediation NEW-01 to NEW-05 | **PASS WITH LIMITATIONS** |
| Independent QA (this continuation, final) | **PASS WITH LIMITATIONS for the remediation scope; NEW-08 MEDIUM open** |
| Hosted Windows verification | PASS (hosted scope only; MT5 junction path not covered) |
| Owner desktop integration | **NOT VERIFIED** |
| Broker connectivity (XM, Dukascopy) | **NOT VERIFIED** |
| Historical UTC | **NOT VERIFIED** |
| Real historical coverage | **NOT VERIFIED** |
| Bounded historical Pilot | **NO-GO / NOT AUTHORIZED** |
| Full acquisition | **NOT AUTHORIZED** |
| Provider qualification | **NOT QUALIFIED** |
| Phase 04 | **NOT AUTHORIZED** |

**Owner desktop:** local preflight and connectivity-only checks on the pinned SHA, as described in the first-session report section 12, remain engineering-ready. That covers execution policy, ACL, time, Python, XM discovery without `-Symbol` or `-Run`, and JForex UI checks without starting a strategy. They request no history and are unaffected by NEW-08.

**Before any Pilot authorization request**, this audit requires:

1. Remediate NEW-08 together with NEW-06, preferably ledger-first. Remediate NEW-07 and add the MT5 path to the hosted junction probe.
2. Run a delta re-audit. This audit's strict xfails turn into failures when the gaps close, and M12 must stay killed.
3. Complete the remaining gates in the order of the first-session report: owner desktop preflight, written owner authorization for one bounded Pilot per provider, independent review of Pilot evidence, separate Full authorization, provider qualification, Phase 04 decision.

Written owner acceptance of NEW-08 instead of a fix is **not recommended**. The empty variant falsifies precisely the coverage evidence a Pilot is meant to produce.

**Sign-off.** I sign off this independent QA of candidate `65ab0920492d1e26d9021d6920da52a74124e404` with the verdict **PASS WITH LIMITATIONS for the R2 remediation scope, not ready for any historical stage**. That is the verdict of sections 1 and 9, based only on synthetic fixtures, mocked providers, the stub API locally, and hosted CI logs for the exact SHA. No broker, demo or live session was opened, no credential was used, no history was requested, and no approval was issued. The implementation was not modified, nothing was merged into `main`, and no provider was qualified.

## 10. Reproduction

~~~bash
cand=65ab0920492d1e26d9021d6920da52a74124e404; r1=7ec01c10eb0942fb15b32d4912367aefd66f3ee8
qa=claude/affectionate-tesla-4chd7n   # this report; first session: 8ca42459d38c7d29bcd7e72f9e40be434828d6de
scratch=$(mktemp -d); git worktree add --detach "$scratch/cand" "$cand"
git archive "$qa" scripts/winprep_r2_iqa | tar -x -C "$scratch/cand"
cd "$scratch/cand"
python -m pytest -q tests scripts                                          # 449 passed, 5 xfailed
python -m pytest -q --runxfail scripts/winprep_r2_iqa/test_continuation_r2.py # 4 intended failures
bash scripts/winprep_r1_iqa/run_java_probes.sh "$PWD" "$JAR"               # omit $JAR for the stub
python -m scripts.winprep_r2_iqa.run_r2_probes "$JAR_OR_STUB" .            # 128 / 193 / 150
# M12 against the continuation suite (disposable worktree only):
git worktree add --detach "$scratch/m12" "$cand"; cp -r scripts/winprep_r2_iqa "$scratch/m12/scripts/"
(cd "$scratch/m12" && python - <<'EOF'
import pathlib; p = pathlib.Path("scripts/mt5_history_export.py")
p.write_text(p.read_text().replace('            if gap:\n                raise ValueError("Snapshot chain is missing an earlier checkpoint")\n', '            pass\n'))
EOF
python -m pytest -q scripts/winprep_r2_iqa/test_continuation_r2.py)       # 1 failed: out-of-order forged pending
# R1 baseline:
git worktree add --detach "$scratch/r1" "$r1"; cp -r scripts/winprep_r2_iqa "$scratch/r1/scripts/"
git archive 93d3c7ae56feb10cc61c013bfb568a3549fb2530 scripts/winprep_r1_iqa | tar -x -C "$scratch/r1"
(cd "$scratch/r1" && python -m pytest -q --runxfail scripts/winprep_r2_iqa/test_independent_r2.py)  # 23 failed, 3 passed
~~~
