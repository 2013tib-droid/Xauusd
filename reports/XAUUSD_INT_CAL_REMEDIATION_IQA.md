# XAUUSD QuantLab: independent QA of the INT-CAL remediation (Track B)

Targeted independent QA of the INT-CAL remediation. It is a delta against the original independent INT-CAL audit (`cfa845dc`, candidate `e9b5ffb1`) and does not re-audit the calendar adapter as a whole. The archived independent suite and mutation harness were replayed unchanged against the remediation.

PR #11 was **not** updated or commented on. No owner authorization to refresh it was available, so the hosted required PR check is recorded as **PENDING**. The local shallow-merge simulations below are evidence about the code. They are **not** proof that the actual PR event passes.

> **Ringkasan (ID).** Akar masalah F01 terbukti dua lapis: `git merge-base` gagal (exit 128) di checkout dangkal, dan asersi "tanpa merge" pasti gagal setelah merge. Remediasi `e601b10d` memindahkan cek provenance ke workflow khusus yang memakai riwayat penuh. Simulasi lokal lolos, tetapi cek PR resmi belum dijalankan. F08 dan F11 tertutup. Ada celah penegakan baru: cek provenance kini tidak berjalan pada event PR dan tidak diwajibkan. Verdict: **PASS WITH LIMITATIONS (karantina sintetis); merge NO-GO sampai cek PR terverifikasi.**

## 1. Audited reference

| Item | Value |
|---|---|
| Remediation branch | `codex/xauusd-int-cal-remediation` |
| **Audited SHA** | **`e601b10d99e463a6db4b1bab211d193d9c86b60a`** (equals the remote branch head) |
| Parent chain | `e601b10` → `3991182` → `e9b5ffb` (original PR #11 head) → `3cc6137` (INT). The history is linear. `main` is **not** an ancestor, by design. |
| Delta vs original | 4 files, +58/−16: `.github/workflows/phase02b-int-cal.yml`, `tests/phase02b_int_cal/test_calendar.py`, `tools/phase02b_int_cal/adapter.py` (+2), new `tools/phase02b_int_cal/check_candidate.py` (+27) |
| Original independent evidence | `cfa845dce06425b434a676c9c872ce401e6d7fae` (234 IQA tests, 21 mutants, `PHASE_02B_INT_CAL_IQA_FINDINGS.json`) |
| PR #11 (read-only) | Open, head `codex/phase-02b-int-cal` @ **`e9b5ffb1`** (unchanged since 2026-12-05 13:22 UTC). Check runs on that head: `uji` failure (47524712298), `regression` success (47524119855). |
| Review date / environment | 2026-12-06 UTC. CPython 3.12.3, gate-replica venv (`requirements-data.txt` only), Node 22.23.5. |

## 2. Verdict

| Scope | Verdict |
|---|---|
| **Calendar integration (engineering, synthetic quarantine)** | **PASS WITH LIMITATIONS.** F01's root cause is fixed in code. F08 and F11 are closed. The archived independent suite passes 234/234. The mutation kill pattern is identical to the original, except that the two mutants behind F08 are now killed by the candidate's own suite. |
| **F01 closure** | **ENGINEERING VERIFIED, HOSTED PENDING.** Local depth-1 and full-history merges into `18f7510` and into current `main` `cdc536e4` pass the gate-replica suite. No `pull_request` run of Situs & Uji exists for `e601b10`. |
| **Merge of INT-CAL into `main`** | **NO-GO** until the required PR check is green on the refreshed PR head (§6). It is also subject to CAL-IQA-R-01 and B-15. |
| Real-calendar adoption / Phase 04 | **NO-GO.** F03 and F05 (MEDIUM) and B-18 are unchanged. |

## 3. F01: root cause and remediation

### 3.1 Reproduction of the original failure

| Run | Tree | Result |
|---|---|---|
| Hosted 47524712298 (PR #11, `pull_request`) | GitHub merge ref, depth 1 | `1 failed, 366 passed, 9 skipped, 3 xfailed`. `git merge-base 3cc6137… HEAD` returned exit 128. |
| Local depth-1 checkout of `e9b5ffb` | Candidate only, 1 commit | `1 failed, 222 passed`. Same `CalledProcessError` (exit 128). |
| Local full-history merge `e9b5ffb` → `18f7510` | Merge commit `5b00b519` | `1 failed, 366 passed, 9 skipped, 3 xfailed`. The `not git rev-list --merges BASE..HEAD` assertion fails. |
| Same, depth-1 clone of that merge | `5b00b519`, depth 1 | Same failure |
| Full-history merge `e9b5ffb` → current `main` `cdc536e` | `18685cc4` | Same failure, at full and at depth 1 |

**Root cause (two layers).** (1) Shallow checkout: `actions/checkout@v4` defaults to depth 1, so the INT commit `3cc6137` is absent and `git merge-base` fails with 128. (2) Topology: the test asserted properties of an *unmerged standalone branch* (no merge commits since INT, only INT-CAL paths added since INT). Those properties are false by construction on any merge into `main`. A deeper checkout would turn (1) into (2), so depth alone could never fix it. This confirms the consolidated review's statement.

### 3.2 The remediation

`test_protected_baseline` is removed from `tests/`. Its four assertions move, unweakened, into `tools/phase02b_int_cal/check_candidate.py`. That script takes an **explicit commit argument** and inspects committed trees, not the worktree. It checks:

1. Ancestry: `merge-base --is-ancestor`.
2. No merges since INT.
3. The protected engine diff against `355673b9` is empty.
4. Every path changed since INT is an addition inside the allowed scope. It uses `--no-renames -z`, which is stricter than the original newline split.

The dedicated workflow runs it with `fetch-depth: 0` on `"$GITHUB_SHA"` before the dataset guard and pytest. `pages.yml` is unchanged.

| Run | Tree | Result |
|---|---|---|
| Local depth-1 checkout of `e601b10` | Candidate only | **226 passed**, guard OK |
| Local full-history merge `e601b10` → `18f7510` (`92c57a0c`) | Full and depth 1 | **370 passed, 9 skipped, 3 xfailed**. Guard OK. Parity 9/420/30,000. Fixture unchanged. |
| Local full-history merge `e601b10` → `cdc536e` (`645956fe`) | Full and depth 1 | **370 passed, 9 skipped, 3 xfailed**. Guard, parity and fixture as above. |
| `check_candidate.py` on those merges | Merge commits | Correctly **refuses** ("must have linear ancestry"). This is why the script must not run on merge refs. |
| Hosted dedicated 47626543839 (`e601b10`, push) | Full history | Success. `check_candidate` step green, `226 passed`. Confirmed from the job log (job 146009186765). |
| **Hosted Situs & Uji on a `pull_request` event for `e601b10`** | GitHub merge ref | **Does not exist. PENDING.** |

The 9 skips in the merged gate-replica runs are the inherited `jsonschema` skips from `main` (`tests/phase02b_int_iqa`). They are not INT-CAL tests.

## 4. Provenance gate challenge (moved checks)

`probes/probe_b_provenance_gate.sh` builds tampered descendants of `e601b10` in a disposable clone. It runs a **pinned copy** of `check_candidate.py` taken from `e601b10`.

| Tamper | Expected | Result |
|---|---|---|
| Baseline candidate | accept | accepted |
| Edit `xauusd/engine.py`; edit a `web/` file; edit `tests/test_engine.py` | reject | rejected (×3) |
| Add `xauusd/new.py`; add `xauusd/data_pipeline/new.py` (excluded from the engine diff) | reject | rejected (×2) |
| Edit `.github/workflows/pages.yml`; delete a `tools/phase02b_int/` file | reject | rejected (×2) |
| Add `reports/PHASE_02B_INT_CAL_x.json`; add lookalike `tools/phase02b_int_cal_evil/x.py` | reject | rejected (×2) |
| Merge commit on top of candidate; commit not descending from INT | reject | rejected (×2) |
| Add a file inside `tools/phase02b_int_cal/` | accept | accepted |
| **Remove the `check_candidate` step from `phase02b-int-cal.yml`** | (policy) | **accepted** |
| **Replace `check_candidate.py` with a no-op** | (policy) | **accepted** |

Every protected-tree and path-scope violation is caught. The last two rows show that the gate cannot protect itself: its own files are inside the allowed scope. The original in-suite test had the same property, because it lived in `tests/phase02b_int_cal/`. This is CAL-IQA-R-02.

### 4.1 Does moving the checks create an enforcement gap?

**Yes. The gap is about governance, not code (CAL-IQA-R-01, MEDIUM).**

- Before: the assertion lived in `tests/` and ran on every `pull_request` through Situs & Uji. It failed for the wrong reason, but it did run.
- After: the provenance assertion runs **only** on `push` to `codex/phase-02b-int-cal` or `codex/xauusd-int-cal-remediation`. It never runs on the PR event, on `main`, or on any other branch name.
- `main` has **no branch protection and no rulesets** (`GET …/branches/main/protection` → 404, `…/rulesets` → `[]`). So neither Situs & Uji nor the dedicated job is a *required* check.

The result: PR #11 could be merged with a head whose provenance was never checked. For example, a head pushed under another branch name, or a later commit that edits the gate (§4). Nothing would turn red.

The relocation itself is correct: topology checks belong to the standalone ref. The gap is that enforcement now rests entirely on a reviewer confirming the dedicated run for the exact head SHA.

## 5. F08, F11 and the other carried findings

### 5.1 Mutation replay (archived harness `cfa845d:qa/phase02b_int_cal_iqa/mutate.py`, unmodified, against `e601b10`)

| Mutant | Description | Candidate suite on e9b5ffb (32 tests) | Candidate suite on e601b10 (35 tests) | IQA suite on e601b10 (234) |
|---|---|---|---|---|
| M01 | Accept unknown gaps (skip missing open minutes) | killed (2) | killed (2) | killed (16) |
| M02a | Accept incomplete closure evidence (hole between spans) | killed (1) | killed (1) | killed (1) |
| M02b **←F08** | Accept incomplete closure evidence (partition ends early) | survived | killed (1) | killed (1) |
| M03 | Accept mismatched evidence identity | killed (1) | killed (1) | killed (2) |
| M04a | Accept synthetic evidence in production mode | killed (1) | killed (1) | killed (1) |
| M04b | Accept self-asserted 'verified' calendar status | killed (1) | killed (1) | killed (2) |
| M04c **←F08** | Accept non-synthetic / non-quarantine publication | survived | killed (2) | killed (1) |
| M05a | Permit internal partial frames | killed (4) | killed (4) | killed (5) |
| M05b | Emit partial candles instead of omitting them | killed (4) | killed (4) | killed (13) |
| M06a | Split continuous replay into separate sessions (candidate JS probe) | killed (3) | killed (3) | survived (n/a: candidate harness) |
| M06b | Split continuous replay into separate sessions (IQA JS runner) | survived | survived (n/a: IQA harness) | killed (86) |
| M07 | Accept observations inside a declared closure | killed (1) | killed (1) | killed (6) |
| M08 | Accept calendar published after the window start | killed (1) | killed (1) | killed (2) |
| M09 | Accept DST transitions that disagree with pinned rules | killed (2) | killed (2) | killed (2) |
| M10 | Accept calendar evidence hash mismatch | killed (1) | killed (1) | killed (7) |
| M11 | Accept calendar source bytes mismatch | killed (1) | killed (1) | killed (2) |
| M12 | Aggregation: candle open taken from first minute's close | killed (5) | killed (5) | killed (7) |
| M13 | Forward-fill missing open minutes with the previous price | killed (2) | killed (2) | killed (11) |
| M14 | Remove duplicate-timestamp check | killed (1) | killed (1) | killed (2) |
| M15 | Look-ahead: label candles one frame early | killed (13) | killed (13) | killed (190) |
| M16 | Remove timestamp ordering check | killed (1) | killed (1) | killed (1) |

Relevant mutants killed on e601b10: candidate suite **20/20**, IQA suite **20/20**.

The kill pattern is identical to the archived run on `e9b5ffb` (`cfa845d:qa/phase02b_int_cal_iqa/evidence/mutation_log.txt`) except for M02b and M04c. The candidate suite grew from 32 to 35 tests and now kills both (18/20 → **20/20**). M06a and M06b mutate each suite's own replay harness and are n/a for the other suite, as in the original report. Each mutant ran in a throw-away worktree. Afterwards the source clone showed a clean `git status` and no leftover worktrees (checked independently, because the harness only states this in its docstring).

### 5.2 Partition, quarantine and malformed rows

| Item | Evidence | Result |
|---|---|---|
| Partition ending before declared coverage (F08/M02b) | New `test_calendar_rejects_partition_ending_before_declared_coverage`; mutant M02b | **Rejected** with `unknown_calendar_coverage`. Mutant now killed by the candidate suite. |
| Non-quarantine namespace or `synthetic: false` (F08/M04c) | New parametrized `test_handoff_rejects_publications_outside_synthetic_quarantine`; mutant M04c | **Rejected** with `production_calendar_not_verified`. Mutant now killed by the candidate suite (2 failures). |
| Non-object M1 row (F11) | New `test_structurally_invalid_m1_row_is_rejected`; `probes/probe_b_malformed_rows.py` | `[]`, `"x"`, `1` and `null` now raise `CalendarError invalid_m1_candle`. The CLI catches it (exit 1, no traceback). On `e9b5ffb` the same four raised uncaught `TypeError`. **Closed.** |
| Other malformed rows (probe, 13 cases) | Same probe | A missing key raises `KeyError`. A non-string `bar_start_utc` raises `ValueError`. Invalid JSON and non-UTF-8 raise `JSONDecodeError`. All are caught by the CLI's `except (ValueError, KeyError, OSError)`. **A non-numeric price string (`"abc"`) raises `decimal.InvalidOperation`, which is not caught, so the CLI prints a traceback and writes no output.** That is still fail-closed. It behaves the same on `e9b5ffb` (CAL-IQA-R-03, INFO). |
| Dataset commit guard | `check_dataset_commit.py` on `e601b10` and on both merges | PASS |
| Archived independent suite | `INTCAL_CANDIDATE_ROOT=<e601b10>` `pytest qa/phase02b_int_cal_iqa` | **234 passed** (matches the claim and the original count) |

### 5.3 Calendar trust and provenance boundaries

Production mode still rejects synthetic evidence (M04a killed by both suites). A self-asserted `verified` status is still rejected (M04b killed by both). Identity mismatch is still rejected (M03). The diff touches neither `calendar.py` nor the eligibility rules. The trust boundary is unchanged: calendar timing, closure plausibility and `available_at` remain **self-asserted** (F03, F05 MEDIUM, still open). The remediation report states this correctly and does not claim otherwise.

### 5.4 Disposition of the original findings

| Finding | Severity | Status after `e601b10` | Basis |
|---|---|---|---|
| IQA-F01 | HIGH | **Engineering fix verified. Closure PENDING the hosted PR check.** | §3 |
| IQA-F02 | LOW | **CLOSED** | The verification and remediation reports now cite both the failing required run and the dedicated run. |
| IQA-F03 | MEDIUM | OPEN | Closure plausibility is unchecked. Required before real adoption (B-18). |
| IQA-F04 | LOW | OPEN | Timezone does not constrain UTC spans |
| IQA-F05 | MEDIUM | OPEN | `available_at` is self-asserted (B-18) |
| IQA-F06 | LOW | OPEN | Edge-session omission. Consumer bounds are required. |
| IQA-F07 | LOW | OPEN | Quarantine does not travel with the CSV. Required at the future loader (B-19). |
| IQA-F08 | LOW | **CLOSED** | §5.1, §5.2 |
| IQA-F09 | LOW | OPEN (documented) | Scale envelope |
| IQA-F10 | INFO | OPEN | Schema is documentation-only |
| IQA-F11 | INFO | **CLOSED** for the documented case. Residual tracked as CAL-IQA-R-03. | §5.2 |
| IQA-F12 | INFO | OPEN (out of INT-CAL scope) | Weekend and rulebook interaction |

## 6. New findings

| ID | Severity | Status | Finding | Minimum remediation |
|---|---|---|---|---|
| CAL-IQA-R-01 | **MEDIUM** | OPEN | The provenance gate runs on two branch names only, on `push` only, and is not required. With no branch protection, PR #11 can be merged without the provenance of its exact head being checked (§4.1). | (a) Make Situs & Uji **and** "Phase 02B INT-CAL / regression" required checks on `main` (B-15), **or** add a `pull_request` trigger to the dedicated workflow that runs `check_candidate.py "${{ github.event.pull_request.head.sha }}"` with `fetch-depth: 0`. (b) Until then, the merge checklist must record a green dedicated run whose `head_sha` equals the PR head. Do not move the topology assertions back into `tests/`. |
| CAL-IQA-R-02 | LOW | OPEN | The gate is self-attesting: `check_candidate.py` and `phase02b-int-cal.yml` are inside the allowed path scope, so a later commit can weaken them and still pass (§4). Pre-existing. | At merge, verify `git diff e601b10 <head> -- tools/phase02b_int_cal/check_candidate.py .github/workflows/phase02b-int-cal.yml` is empty, or review any change explicitly. Optionally add CODEOWNERS. |
| CAL-IQA-R-03 | INFO | OPEN | A non-numeric price string escapes the CLI as `decimal.InvalidOperation` (traceback, fail-closed). Pre-existing. | Optional: classify it as `CalendarError` in `ordered_m1`. Not required for synthetic scope. |

## 7. Required hosted PR check (pending, needs owner authorization)

The **minimum** evidence sequence to close F01 and B-02:

1. The owner authorizes refreshing PR #11.
2. Fast-forward `codex/phase-02b-int-cal` from `e9b5ffb` to `e601b10`. The update is linear, so no force-push is needed. This push triggers the dedicated workflow on the PR head branch.
3. Record **both** runs for `head_sha = e601b10`. These are Situs & Uji `pull_request` (expected 370 passed, 9 skipped, 3 xfailed, then parity and fixture green) and "Phase 02B INT-CAL" `push` (`check_candidate` green, 226 passed).
4. An independent reviewer confirms the two `head_sha` values and the merge-ref base. The base is the current `main` at the time of the run, `cdc536e4` or later.

Nothing in this audit performed steps 1–3.

## 8. Evidence

All under [`xauusd_integration_iqa/`](xauusd_integration_iqa/):

- `evidence/trackb_shallow.txt`: depth-1 runs.
- `evidence/trackb_merge_sim.txt`: four merge simulations, full and depth 1.
- `evidence/probe_b.txt`: provenance gate challenge (source: `probes/probe_b_provenance_gate.sh`).
- `evidence/probe_b_malformed.txt` and `probe_b_malformed_orig.txt`: malformed rows (source: `probes/probe_b_malformed_rows.py`).
- `evidence/trackb_archived_replay.txt`: 234 passed.
- `evidence/trackb_mutation_log.txt` and `trackb_mutation_results.json`.
- Hosted runs 47626543839, 47524712298 and 47524119855.

[Synthetic RC QA](XAUUSD_INTEGRATION_RC_IQA.md) · [Release gate matrix](XAUUSD_INTEGRATION_RELEASE_GATE_MATRIX.md)
