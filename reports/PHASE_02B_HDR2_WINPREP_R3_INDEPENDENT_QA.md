# Phase 02B HDR2 WINPREP R3 — independent QA and closure audit

Targeted closure audit of NEW-06, NEW-07 and NEW-08 on the R3 candidate. It is not a re-audit of the whole project. Findings and limitations accepted in the [final R2 independent QA](https://github.com/2013tib-droid/Xauusd/blob/8a35bafe902ab7cce5657a471cf1f820d9592880/reports/PHASE_02B_HDR2_WINPREP_R2_INDEPENDENT_QA_FINAL.md) are reopened only where R3 changes them.

All results come from synthetic fixtures and mocked providers. No broker, demo or live session was opened, no credential was used, no history was requested and no approval was issued.

## 1. Verdicts

| # | Item | Verdict |
|---|---|---|
| 1 | NEW-06 closure (finalized window integrity) | **PASS** |
| 2 | NEW-07 closure (archive path integrity) | **PASS WITH LIMITATIONS** (LIM-3 check-then-move race, accepted earlier; owner desktop not verified) |
| 3 | NEW-08 closure (recovery evidence integrity) | **PASS WITH LIMITATIONS** (documented trust boundary; R2 pre-registration crash needs manual review) |
| 4 | R3 engineering sign-off | **PASS WITH LIMITATIONS**. No HIGH or MEDIUM finding remains |
| 5 | Owner desktop verification readiness | **PASS WITH LIMITATIONS**: engineering-ready to enter the gate. The owner desktop behaviour itself is **NOT VERIFIED** |
| 6 | Historical Pilot authorization | **BLOCKED (NO-GO)**: needs owner desktop verification and written owner authorization first |
| 7 | Historical provider qualification | **BLOCKED**: no real historical evidence exists |
| 8 | Phase 04 authorization | **BLOCKED (NOT AUTHORIZED)** |

**Recommendation:** close R3 engineering and move to the owner desktop verification gate. No further remediation cycle is required. The two new observations (section 8) are INFO only.

## 2. Provenance

| Check | Result |
|---|---|
| Candidate | `3eb7bd9a3f6eb6c228287c0b916f04819af2755b` = head of `origin/codex/phase-02b-hdr2-r1-winprep-r3` when audited |
| Parent | Exactly `65ab0920492d1e26d9021d6920da52a74124e404` (the R2 baseline); one commit, "Require registered MT5 acquisition recovery" |
| Diff R2 → R3 | 9 files, +325/−60. Code: `scripts/mt5_history_export.py` (+108/−56), `scripts/windows/winprep.py` (+11). Also a new `scripts/winprep_r3/test_lifecycle.py`, CI branch list, retirement banners on two legacy runbooks, owner-runbook paragraph, R3 reports |
| Untouched | `xauusd/`, `web/`, `tests/`, configs, data and requirements unchanged versus `726a239`; engine unchanged versus `355673b9`; `git diff --check` clean; no credential signatures; archived `SHA256SUMS` (alt2q, ev_r2, hdr, hdr2; hdr2_r1 at `726a239`) all OK |

### 2.1 Diff review summary

- **Ledger-first MT5 publication** (`publish_attempt`, `mt5_history_export.py:593`). The process writes `<key>.pending.part` privately, then registers its digest in the SQLite `pending` table. Only after that does it publish `<key>.pending`. `commit_attempt` (`:606`) now requires a matching retained intent.
- **Lineage checks over the whole ledger** (`committed_receipts`, `:461`; `verify_extension`, `:448`). These check plan-order first publications, window identity and plan fingerprint for every generation. Each generation must append exactly one attempt, and a first attempt must be `history_sync=UNKNOWN`. A closure carries no attempts. A FINAL window is never extended.
- **Recovery** (`recover_attempts`, `:652`). An unregistered `.pending` is refused for manual review, unless it is byte-identical in JSON to the latest committed receipt (a crash after the ledger commit). A registered intent is checked with `verify_checkpoint` before commit, including the staged bytes.
- **Stability rule** (`verify_checkpoint`, `:683`). This now also covers `STABLE_COVERAGE_UNKNOWN`, plus a check that the status and fingerprint match the last attempt.
- **Path redirection** (`redirected`, `:544`). The check is `is_symlink() or is_junction() or resolve() != absolute()`. It is applied to the root, plan, raw, checkpoints, staging parent, staging file and archive directory, and to `verify_chain`. On resume, the launcher (`winprep.py:227`) refuses a window that its own `*.result.json` records as finished but that lacks `plan.json` or its ledger.

## 3. Independent regression

Environment: Linux container, CPython **3.12.3** in a fresh venv with the pinned `requirements-data.txt` (numpy 2.5.5, pandas 3.1.2, pytest 9.2.0, pyarrow 21.0.0, duckdb 1.4.3). Node 22.23.5.

| Run | Result |
|---|---|
| `pytest -q tests scripts` on the candidate | **424 passed** (matches the handoff) |
| Same on the R2 baseline | 410 passed |
| Candidate + this audit's suite overlaid | **514 passed** (424 + 90) |
| `bash scripts/test_phase_02b_sq.sh` | exit 0 |
| `node web/tests/parity.mjs` | 9 cases, 420 trades, 30,000 bars; 48 manual, 14 invalid-config, 2 annualization, 4 precision-boundary cases. `xauusd/` and `web/` unchanged, so parity holds by construction too |

## 4. Hosted CI: evidence classes

| Run | Head SHA | Author of the tests | What it shows |
|---|---|---|---|
| **47602066402** (candidate push) | `3eb7bd9a…` for the run and all 4 jobs | Candidate | `regression` (Ubuntu, Python 3.12.16): suite, guards and checksums pass. `jforex-compile`: `jforex-api.jar: OK` (sha `bad5923e…`), legacy strategy `mocked requests=0`, A1–A12 refusals. **`Windows launcher 5.1` and `Windows launcher 7`** (windows-latest): 91 Python cases each with no skips, including the five native `mklink /J` cases of `test_interruption_storage_cannot_be_redirected`. Java `ArchivePathProbe`: `Junction created …`, `Redirected archive … PASS` |
| **47621949844**, **47623751820** (this audit's branch) | QA commits `5120fbd`, `9ddb9db`. Each job checks out the candidate and baseline **by pinned SHA** and asserts them | **This audit** | windows-latest (Windows Server 2025 10.0.26100, Python 3.12): native link semantics printed (`is_symlink False is_junction True resolve_differs True`). Final run: **81 passed** of the independent suite, no skips (the POSIX-only `opaque` emulation is not collected on Windows), and 14 candidate R3 cases. ubuntu-latest: **90 passed**. Both jobs also ran the reproduction probes on the baseline and the candidate |

Distinctions:

- **Native Windows, independent.** Runs 47621949844 and 47623751820 executed this audit's NEW-07 probes with real NTFS junctions and directory symlinks on a hosted runner.
- **Native Windows, candidate-authored.** Run 47602066402.
- **Linux emulation.** Locally, a junction is a directory symlink whose `is_symlink()` returns False (CPython-on-Windows semantics) and `is_junction()` returns True. The `opaque` variant also hides `is_junction()`, so only `resolve()` can detect it.
- **Vendor JAR.** Evidence comes only from the candidate's hosted job log; `www.dukascopy.com` is refused by this container's egress proxy. R3 changes no Java.
- None of this is the **owner desktop**.

## 5. Reproduction on the R2 baseline and closure on R3

### 5.1 Earlier R2 QA suite against R3

Run `scripts/winprep_r2_iqa` (from `8a35baf`) on the R3 pin: **10 failed, 34 passed** ([raw output](phase_02b_hdr2_winprep_r3_iqa/r2_iqa_suite_on_r3.txt)).

- The **4 strict xfails now XPASS**: NEW-06, NEW-08 (empty), NEW-07 (emulated junction), and LIM-2 (wildcard deletion).
- The other 6 failures are assertions written for the vulnerable behaviour: impact bounds, expected messages and the M12 gap-check message. Each fails because R3 now refuses with `Unregistered snapshot publication…` or `Linked interruption archive…`.

As the R2 report anticipated, these expectations needed updating; this audit's own suite replaces them.

### 5.2 Independent impact probes (`reproduce.py`)

Each probe ran on both pins, locally and on hosted Windows. [R2 output](phase_02b_hdr2_winprep_r3_iqa/reproduce_on_r2_baseline.jsonl) · [R3 output](phase_02b_hdr2_winprep_r3_iqa/reproduce_on_r3_candidate.jsonl).

| Probe | R2 `65ab092` | R3 `3eb7bd9` |
|---|---|---|
| NEW-06: forged pending appends an empty read to an OBSERVED window | Accepted; **2 requests** for the FINAL window; **3 generations** added | Refused (manual review); 0 requests; 0 generations |
| NEW-08: forged two `SDK_NO_HISTORY` reads for a never-requested window | Accepted; **0 requests** for that window, while its neighbour got 2; forged generation retained | Refused; forged generation absent |
| NEW-08: fabricated rows claiming `VERIFIED_STABLE` | Accepted; **replay yields the fabricated rows** | Refused; replay refuses |
| NEW-08: out-of-order first attempt | **Committed to the ledger**, then refused by the local gap check | Refused before any ledger write |
| NEW-07: junction at `raw/interrupted` and `checkpoints/interrupted` | **Staging bytes moved outside** the private folder | Refused; staging in place; outside unchanged |

### 5.3 Independent suite on the R2 baseline

Run with `-k "not r2_"`: **51 failed, 32 passed** ([classified list](phase_02b_hdr2_winprep_r3_iqa/r3_iqa_suite_on_r2_baseline.txt)).

| Class | Count | Breakdown |
|---|---|---|
| **REPRODUCED** | 35 | NEW-06: 4; NEW-07: 16; NEW-08: 15. R2 accepted the invalid state, issued requests from it, or changed evidence before refusing |
| R2 refused differently | 8 | R2 was fail-closed, but with a different error, or created a window folder before refusing |
| Harness only | 8 | Cases that depend on R3's `.pending.part` boundary, which R2 does not have |

All 90 cases pass on R3.

## 6. Closure analysis

### 6.1 NEW-06: finalized windows

| Requirement | Probe (`test_independent_r3.py`) | R3 |
|---|---|---|
| A pending receipt cannot reopen a FINAL window | Unregistered pending, 4 variants: append empty, append drift, replace, exact copy with one flag changed. Each is attempted 3 times on every surface | Refused everywhere. Files and ledger unchanged; pending preserved; 0 requests |
| Even a ledger-registered intent cannot reopen it | `test_new06_registered_intent_that_reopens_final_window_is_refused` | Refused: "reopens a final window" |
| A crash after the ledger commit | An exact leftover is removed with no new generation and no request. A leftover equal to an **older** generation is refused | Pass |
| Missing records do not cause silent reacquisition | Launcher test with 5 loss patterns: plan only, ledger only, window and ledger, window only, both renamed. `-Resume` is attempted twice each time | Refused with **0 requests**. No window or ledger file created or changed |
| Interrupted commits cannot contradict a finalized state | Fault injection (section 7) asserts that no committed FINAL window is ever re-requested | Pass at every boundary |

### 6.2 NEW-07: archive paths

Each case was run as a symlink and as a junction (native on Windows, emulated on Linux), plus `opaque` on Linux.

| Case | R3 |
|---|---|
| `interrupted/` redirected under the root, `raw/` and `checkpoints/` | Refused. Staging and the outside tree are byte-identical before and after |
| `raw/` or `checkpoints/` redirected | Refused by acquire. Inventory, replay and dataset validation also refuse valid evidence reached through the redirect (added after mutation round 1) |
| Parent of the window folder redirected | Refused before any file is written; no ledger created |
| Nested chain: `raw/interrupted` → `holder/hop` → `outside` | Refused; outside empty |
| `.part` file symlinked to an outside file | Refused; target unchanged |
| Destination collisions | An `interrupted` that is a regular file fails with `OSError`; staging and file are preserved. An existing archive with prior content is kept and a new unique `.incomplete` is added |
| Path swapped between the check and the move (**characterization**) | The move escapes. This is LIM-3, a race with a concurrent writer that has the same privileges; it was accepted in R2 and is not a regression |

**Native Windows** (runs 47621949844 and 47623751820): every symlink and junction variant above passed, and the junction semantics were confirmed on the host.

### 6.3 NEW-08: recovery evidence

| Requirement | Probes | R3 |
|---|---|---|
| Forged or missing retained registration | **Unregistered pending for an uncommitted window**, 7 variants: legitimate-looking single read, two empty reads, fabricated stable rows, fabricated OBSERVED, out of order, closure claim, wrong plan fingerprint. **Unregistered pending for a committed non-final window**, 3 variants. **Registration row deleted** after a genuine crash | Refused on all four surfaces (resume, inventory, replay, `validate`). State byte-identical; pending preserved; ledger `pending` empty |
| Wrong window identity, plan-order error, invalid history extension | **Registered intent**, 11 variants: out of order, two attempts, first read claims stable, window swapped, plan fingerprint, status ≠ last attempt, OBSERVED without coverage, closure without evidence, single-read stability, digest mismatch (published or prepared). Plus extending a committed window by two attempts and a closure carrying attempts | Refused before commit with the specific error; nothing published |
| Duplicate or stale pending; partial evidence loss | Starting from a genuine crash immediately after registration: a pending for another window, two pendings, both intent files lost, stage `.csv.part` lost, earlier snapshot lost | Refused on every surface, twice; state unchanged |
| Replay or inventory inconsistency; recovery vs validator | Every refusal case above is checked on all four surfaces. Unregistered staging (`.pending.part` without registration) is ignored by every consumer and archived by recovery, which then re-reads. This is consistent: it is not evidence | Consistent |
| R2 pending receipts without retained intent | **The genuine R2 exporter** was driven to all 122 crash boundaries and each state was resumed with R3 | 57 registered states recovered; 12 exact leftovers removed; 35 pre-publication states retried. **18 unregistered published pendings refused for manual review**, files unchanged. This matches the documented limitation |
| Ledger already contaminated by R2's NEW-08 behaviour | The ledger holds a forged two-empty-read generation, a first read claiming stable, or an out-of-order first publication. In each case ledger and artifacts agree | Refused everywhere |
| R2 → R3 compatibility | A completed R2 acquisition, resumed and inventoried under R3 | Accepted, no requests |
| Empty-read cap | Counts only registered reads; resume stops at `MAX_EMPTY_READS` | Pass |

Trust boundary respected: coordinated rewriting of **both** stores is not treated as a defect. The probes that edit the ledger do so only to show that R3 refuses inconsistent ledger content: the older-generation rewrite, contaminated history, and a registered invalid intent.

## 7. Fault injection

A `Crash` (a `BaseException`, like Ctrl+C) is raised at the n-th persistence boundary. The boundaries are every `os.replace`, `os.link`, `os.fsync` and `Path.unlink`, and **both sides of every SQLite commitment transaction**. After each crash the run is resumed with a healthy provider and the following invariants are asserted:

- no spurious manual-review refusal;
- the ledger `pending` table is empty;
- every receipt equals its latest ledger generation;
- every consumer accepts;
- no committed FINAL window is re-requested;
- the end state equals the uninterrupted reference;
- a second resume is also clean.

| Sweep | Boundaries | Result |
|---|---|---|
| OBSERVED ×2 + CALENDAR_CLOSED | 127 | All recover |
| HISTORY_UNSTABLE + EMPTY + STABLE_COVERAGE_UNKNOWN | 148 | All recover |
| Second crash during recovery itself: 6 registration points × every boundary of the following recovery | — | All recover |
| Genuine R2 exporter crash states resumed by R3 | 122 | See 6.3 |

Power loss and NTFS write ordering are **not** reproduced in-process and remain NOT VERIFIED.

## 8. Mutation testing

`mutation_r3.py` applies one source edit to a disposable copy of the candidate (the anchor text must match exactly once), then runs two suites:

- **CAND**: every candidate-authored test in `tests scripts`, without the QA directories;
- **IQA3**: this audit's suite.

The candidate checkout itself was never modified. A null-edit control survives both suites in both rounds, so a "kill" never comes from the launcher's clean-checkout fingerprint.

Round 1 ran 36 mutants. Round 2 re-ran the survivors, the R2 audit's M12 (G1) and paired removals, after adding targeted tests. Raw data: [round 1](phase_02b_hdr2_winprep_r3_iqa/mutation_round1.jsonl), [round 2](phase_02b_hdr2_winprep_r3_iqa/mutation_round2.jsonl).

| Mutant | CAND | IQA3 (final) | Disposition |
|---|---|---|---|
| X1 drop FINAL-reopen refusal | survived | **killed** | Candidate gap; covered here |
| X2 drop exactly-one-appended rule | killed | killed | — |
| X3 drop first-read UNKNOWN rule | survived | **killed** | Candidate gap |
| X4 closures may carry attempts | survived | **killed** (round 2) | Candidate gap |
| L1 ledger plan-order rule | survived | survived | **Redundant with G1** (local gap check): L1+G1 killed |
| L2 / L3 ledger window / plan fingerprint | survived | **killed** (round 2) | Defence in depth for older generations; for the latest one, marker `verify_checkpoint` also catches it |
| L4 ledger lineage (`verify_extension`) | survived | **killed** (round 2) | Detects ledgers contaminated in the R2 era |
| I1 intent plan order; I3 intent lineage; I5 `.pending.part` fallback | killed | killed | — |
| I2 intent digest | survived | **killed** | Candidate gap |
| I4 uncommitted-receipt digest | survived | **killed** (round 2) | Without it a tampered uncommitted receipt is silently overwritten, which is strictness only |
| R1 delete unregistered pending; R2 commit it (R2 behaviour) | killed | killed | — |
| R3 pending/intent conflict | survived | **killed** | Candidate gap |
| R4 multiple-pending refusal | survived | survived | **Redundant with R3**: R4+R3 killed |
| R5 verify before committing intent; P1 publish before registering; V1 STABLE_COVERAGE_UNKNOWN stability; V2 last-attempt consistency | killed | killed | — |
| V3 accept any staged bytes | survived | **killed** | Candidate gap |
| C1 commit without intent | survived | survived | **Unreachable**: both callers register first. Defence in depth for future callers |
| A1 no `resolve()`; A3 `is_symlink()` only; A5 archive `is_symlink()` only | killed | killed | — |
| A2 no `is_junction()` | survived | survived | **Redundant with `resolve()`**, which follows junctions natively (host print), and A3 is killed |
| A4 archive parent/file check | survived | survived | Redundant with acquire-time root, raw and checkpoint checks, except under LIM-3 races |
| A6 / A8 acquire raw/checkpoints `is_symlink()` only or check after create | survived | survived | Layered with A4 and A9: A6+A9 and A6+A9+A4 killed |
| A7 no root/plan redirection check | survived | survived | Redundant with `commitment()` sibling-path `resolve()` check |
| A9 `verify_chain` `is_symlink()` only | survived | **killed** (round 2) | Was the **only** guard for replay and validation; candidate gap |
| G1 (= R2 audit M12) local gap check | survived | survived | **Now redundant with L1** (L1+G1 killed). The R2 audit predicted this once a plan-order rule exists. Keep both |
| W1 no finished-window check | killed | killed | — |
| W2 check plan only | survived | survived | Redundant: acquire refuses a missing ledger before any request |
| W3 check ledger only | survived | **killed** | Candidate gap (window-only loss) |

**Summary.** 36 distinct single mutants, plus the null control and 4 pairs:

- **IQA3 kills 26/36**; the candidate suites kill 14/36.
- The 10 single survivors are 8 overlapping safeguards and 2 others. The overlapping ones are L1, G1, R4, A6, A8, A2, A7 and W2; each is killed with its pair or covered by an equivalent check. The other two are an unreachable precondition (C1) and a race-only guard (A4).
- No survivor allows forged evidence or redirected bytes past every layer.

## 9. Findings

No HIGH, MEDIUM or LOW findings. Two INFO observations:

| ID | Severity | Location | Observation | Action |
|---|---|---|---|---|
| IQA-R3-01 | INFO | `mt5_history_export.py:663` | A `.pending` whose JSON is literally `null`, for an uncommitted window, compares equal to "no committed receipt", so recovery deletes it without manual review. No evidence is lost or fabricated, and the window is requested normally. Pinned by `test_characterize_null_pending_…` | Optional: require `committed.get(stem) is not None` |
| IQA-R3-02 | INFO | Candidate suites | The candidate suites miss X1, X3, X4, I2, I4, L2–L4, R3, V3, A9 and W3; only this audit's suite detects them | Keep `scripts/winprep_r3_iqa` in CI alongside `scripts/winprep_r3` |

Earlier observations closed by R3: **OBS-1** (retirement banners added), **OBS-2** (SQLite `-journal` sidecar named in the runbook) and **LIM-2** hardening (launcher finish records consulted).

## 10. Finding closure matrix

| ID | R2 status | R3 status | Basis |
|---|---|---|---|
| NEW-06 LOW | Open | **CLOSED** | Section 6.1; reproduced on R2 (4 cases), refused on R3; X1 and W1 killed |
| NEW-07 LOW (not verified on Windows) | Open | **CLOSED, natively verified on hosted Windows**; LIM-3 race remains accepted | Section 6.2; 16 reproduced on R2; native junction runs 47621949844 and 47623751820 |
| NEW-08 MEDIUM | Open, blocked the Pilot | **CLOSED** within the documented trust boundary | Section 6.3; 15 reproduced on R2; ledger-first ordering verified by 122 genuine R2 crash states and two R3 sweeps |
| NEW-02 / NEW-03 (mitigated with limitations) | Limited by NEW-08 / NEW-07 | Those dependencies are removed; the coordinated two-store limitation remains | — |
| LIM-1 two-store rewrite | Accepted | Accepted (unchanged) | — |
| LIM-2 wildcard deletion | Accepted; hardening suggested | **Hardened** for finished windows; started-but-unfinished residual remains (R-3) | — |
| LIM-3 check-then-move race | Accepted | Accepted (characterized) | — |
| OBS-1 / OBS-2 | INFO open | Closed | — |
| OBS-3 | INFO | Unchanged (JForex not touched) | — |

## 11. Residual risk register

| ID | Risk | Likelihood / impact | Owner action |
|---|---|---|---|
| R-1 | Coordinated rewrite or rollback of both MT5 stores (or the JForex equivalent) | Needs deliberate tampering with both stores; undetectable by design | Versioned custody outside the window folder (runbook) |
| R-2 | An R2-era crash between `.pending` publication and registration requires manual review | Only R2 runs; none exist, because the Pilot is NO-GO | Preserve and escalate if found |
| R-3 | A window that was **started but not finished**, with both stores lost, is re-requested on `-Resume`, because only finish records are consulted | Needs the loss of both stores; requests stay within the approved plan | Keep stores separate from window prefixes (runbook) |
| R-4 | LIM-3 race: a concurrent privileged substitution between check and move | Same-principal attacker | Accepted; standard-user ACLs on the private folder |
| R-5 | Power loss and NTFS ordering; `sync_directory` is a no-op on Windows | Not reproducible in-process | Owner desktop observation only |
| R-6 | Owner desktop (execution policy, ACLs, `w32tm`, JForex sandbox, Ctrl+C timing, low disk), broker connectivity, real coverage, historical UTC | All NOT VERIFIED | Owner desktop gate |
| R-7 | Vendor JAR only in hosted CI | Local Java evidence is stub-only; R3 changes no Java | — |
| R-8 | `resolve()`-based checks refuse case-variant, 8.3 short-name or `subst` paths | Fail-closed availability only; the launcher's `child()` already enforces the same | Use the exact long path |

## 12. Authorization matrix

| Gate | Status |
|---|---|
| R3 engineering remediation (NEW-06/07/08) | **PASS WITH LIMITATIONS** |
| Hosted Windows verification, including MT5 junctions | PASS (hosted scope) |
| Owner desktop integration | **NOT VERIFIED**; engineering-ready to start |
| Broker connectivity, historical UTC, real coverage | **NOT VERIFIED** |
| Bounded historical Pilot | **NO-GO / BLOCKED** |
| Full acquisition | NOT AUTHORIZED |
| Provider qualification | **BLOCKED** |
| Phase 04 | **NOT AUTHORIZED** |

**Next action.** Run the owner desktop verification gate on the pinned SHA: preflight, ACL, clock and Python checks, XM discovery without `-Symbol` or `-Run`, and JForex UI checks without starting a strategy.

After that, the remaining order applies:

1. written owner authorization for one bounded Pilot per provider;
2. independent review of the Pilot evidence;
3. separate Full authorization;
4. provider qualification;
5. the Phase 04 decision.

## 13. Reproduction

~~~bash
cand=3eb7bd9a3f6eb6c228287c0b916f04819af2755b; base=65ab0920492d1e26d9021d6920da52a74124e404
qa=claude/phase-02b-hdr2-r3-iqa-tnf9vp
python3.12 -m venv venv && venv/bin/pip install -r <(git show $cand:requirements-data.txt)
git worktree add --detach cand $cand; git worktree add --detach base $base
git archive origin/$qa scripts/winprep_r3_iqa | tar -x -C cand
git archive origin/$qa scripts/winprep_r3_iqa | tar -x -C base
export IQA_R2_EXPORTER=$PWD/base/scripts/mt5_history_export.py
(cd cand && ../venv/bin/python -m pytest -q tests scripts)                    # 514 passed
(cd cand && ../venv/bin/python -m pytest -q scripts/winprep_r3_iqa)           # 90 passed
(cd base && ../venv/bin/python -m pytest -q scripts/winprep_r3_iqa -k "not r2_")  # 51 failed, 32 passed (5.3)
(cd base && ../venv/bin/python -m scripts.winprep_r3_iqa.reproduce)           # R2 impact
(cd cand && ../venv/bin/python -m scripts.winprep_r3_iqa.reproduce)           # R3 refusals
git archive 8a35bafe902ab7cce5657a471cf1f820d9592880 scripts/winprep_r2_iqa | tar -x -C cand
(cd cand && ../venv/bin/python -m pytest -q scripts/winprep_r2_iqa)           # 10 failed, 34 passed (5.1)
(cd cand && bash scripts/test_phase_02b_sq.sh && node web/tests/parity.mjs)
venv/bin/python cand/scripts/winprep_r3_iqa/mutation_r3.py cand mutwork --jobs 4      # round 1
venv/bin/python cand/scripts/winprep_r3_iqa/mutation_r3.py cand mutwork --jobs 4 \
  --only NULL,X4,L1,L2,L3,L4,I4,R4,C1,A2,A4,A6,A7,A8,A9,W2,G1,L1+G1,A6+A9,A6+A9+A4,R4+R3   # round 2
~~~

Native Windows: `.github/workflows/phase-02b-hdr2-r3-iqa.yml` on this branch (push or `workflow_dispatch`).

The QA files sit on top of `main`. `scripts/winprep_r3_iqa/conftest.py` skips collection in trees without the R2/R3 MT5 commitment code, so a stray `pytest scripts` on `main` stays green.

**Environment limitations.**

- No owner desktop, no Windows host locally. Native Windows evidence comes from hosted runners only.
- The vendor JAR is unreachable from this container (proxy 403).
- Power loss is not reproducible in-process.
- Locally the Python is 3.12.3; hosted CI uses 3.12.x.
- Mutation testing ran on Linux only, so the junction mutants use emulation.

## 14. Sign-off

I sign off this independent closure audit of candidate `3eb7bd9a3f6eb6c228287c0b916f04819af2755b`:

- **NEW-06 PASS**;
- **NEW-07 PASS WITH LIMITATIONS**;
- **NEW-08 PASS WITH LIMITATIONS**;
- **R3 engineering PASS WITH LIMITATIONS**.

I recommend engineering closure and transition to the owner desktop verification gate. The historical Pilot remains **NO-GO**, provider qualification and Phase 04 remain **BLOCKED / NOT AUTHORIZED**. The candidate implementation was not modified and nothing was merged into `main`.
