# XAUUSD QuantLab: independent consolidated readiness review

Independent system-level review of the consolidated readiness package. This review targets the package's claims, the gaps between components, and the proposed operational and research gates. It does not repeat the component audits. Prior independent QA is reused wherever its evidence is pinned and still current. New probes were run only where the package's claims conflicted or where integration created a question that no isolated audit covered.

Nothing in this review authorizes a pilot, broker or demo connection, historical acquisition, Phase 04 execution, actionable signals, trading or deployment. No implementation file was modified. Nothing was merged into `main`.

## 1. Audited reference

| Item | Value |
|---|---|
| Readiness branch | `codex/xauusd-consolidated-system-readiness` |
| **Audited SHA** | **`db34963263e0fba6b97bb37e4cae55ea58af22b5`**. It equals the remote branch head at audit time and the pinned commit in the request. |
| Base | `main` `18f7510802f4fc8bde244564a787fe4e9377bdd9`. Five commits, 14 Markdown files, +402 lines. No code, config, test or workflow change. |
| Primary handoff | `reports/XAUUSD_CONSOLIDATED_READINESS_HANDOFF.md` |
| Review date | 2026-12-06 UTC |
| Environment | Linux container. CPython 3.12.3 in a clean venv with pinned `requirements-data.txt` (plus `requirements-realtime.txt`, `jsonschema==4.26.0` and `httpx==0.28.1` where stated). CPython 3.13 for two probes, as noted. Node 22.23.5. No Windows host, MT5 terminal, broker account or vendor JAR. |

## 2. Verdicts

The six required verdicts are kept separate. None of them is a blanket PASS.

| Gate | Verdict | Basis (sections) |
|---|---|---|
| **Consolidated documentation readiness** | **CONDITIONAL PASS.** The authorization boundaries are stated correctly and conservatively. Pins, links and CI references are accurate. Four claims are stale or overstated (F-03, F-04, F-05, F-12), and one cross-component gap is missing (F-01). Correct them before the package is used as the gate record. | 3, 4 |
| **Integration readiness** | **NO-GO.** The candidates merge without textual conflict in the proposed order. But the only workflow that runs on `main` and on PRs fails from step 2 (INT-CAL F01) and again from step 4 (missing `jsonschema`, then `fastapi`). No dedicated workflow runs after a merge, so the candidates' hosted CI evidence does not carry over to `main`. Three research and realtime components have only implementer-authored QA. | 5 |
| **Windows/MT5 diagnostic pilot readiness** | **NO-GO (BLOCKED).** The plan, envelope and stop rules are sound, and the code enforces demo-only and trade-API-disabled guards on the batch path. All eight R5.1 §8 prerequisites are still unmet, R51-IQA-01/02/03 are open, and no native Windows or MT5 evidence exists. Offline synthetic Windows drills are the next permissible step, at the owner's discretion and with no broker connection. | 6 |
| **Historical research readiness (Phase 04)** | **NO-GO (BLOCKED, NOT AUTHORIZED).** No qualified dataset, verified calendar, historical loader or authorization exists. The protocol also needs three pre-registration corrections (F-06, F-07, F-08) before it can be frozen. | 7 |
| **Actionable signal readiness** | **NO-GO.** There is no qualified strategy, approved realtime feed contract, risk approval or independent 05A v2 disposition. | 5, 8 |
| **Production trading readiness** | **NO-GO.** Every upstream gate is blocked. `docs/TRADING_PLAN.md` §8 requires backtest → demo → live 0.25% → full risk, and not even the first stage has qualified evidence. | 8 |

### 2.1 Component-level readiness

| Component (pin) | Engineering QA status | Readiness verdict |
|---|---|---|
| 01 legacy research and web (`main`) | No signed record. Main CI green at `18f7510` (47524876688). | Research and demonstration only |
| 02A engine `355673b9` | Independent delta PASS WITH LIMITATIONS (#6). Parity re-verified on the integrated tree (§5.3). | **Ready** as the research engine within its assumptions |
| 02B pipeline / INT (`f8198a93`, `3cc61372`) | INT independent QA merged (#9). The dataset is on recorded HOLD. | Quarantine only. Dataset **not accepted** |
| 02B INT-CAL `e9b5ffb1` | Independent QA conditional (synthetic). IQA-F01 HIGH open, F03 and F05 MEDIUM open. | **Not mergeable.** Synthetic quarantine only |
| 02B HDR2 R3 `3eb7bd9a` and readiness `264b7948` | **Two independent verdicts now exist**, both PASS WITH LIMITATIONS, and they agree (§4.1). | Engineering-ready for the **owner desktop gate**. Probe, Pilot and Full are **NO-GO** |
| 03A design | Design input only | Unchanged S01–S05 |
| 03B registry `e30c5b85` | QA authored by the implementer on the same branch (F-04) | Synthetic only. **Separate independent QA required before Phase 04** |
| 03C evaluation `4d0b52b1` / `dfd230c5` | Same as 03B (F-04). Registry digest reproduced independently (§7.1). | Synthetic freeze is reproducible. **Separate independent QA required before Phase 04** |
| 05A v2 `16fe479b` | Implementer-authored QA only (F-04). No v2 sign-off. | Synthetic only |
| 05B UAT-R1 `ecbbb8d2` | UAT-01 independent delta PASS (`edb95580`) | Owner retest pending. Release withheld |
| 05C R5.1 `5acf8ec6` | Independent PASS WITH LIMITATIONS (Linux synthetic). Three LOW/INFO findings open. | Pilot **BLOCKED** |

## 3. Evidence and provenance verification (Task A)

### 3.1 What was verified and holds

| Claim in package | Independent check | Result |
|---|---|---|
| Every implementation, QA and report pin (29 full SHAs) | `git cat-file -e` for each SHA. Remote branch listing compared with the matrix. | All 29 exist. Every branch-tip pin equals the current remote head (§3.3). |
| 36 relative links | Resolved every link against the tree at `db34963` | 36 resolve, 0 broken. The `#8-pilot-prerequisites` anchor matches §8 of the R5.1 report. |
| 19 cited Actions runs | `gh api …/actions/runs/<id>`: head SHA, event, conclusion | All 19 match the stated SHA and conclusion, including the failures 30970957538, 47524712298 and 47513382153. |
| "#7 merged despite recorded HOLD" | PR #7 body | Confirmed: "Merge recommendation — HOLD". It was merged 2026-12-04. |
| PR #11 sole open PR, no formal review | `pulls?state=all`, `pulls/11/reviews` | Confirmed: open, 0 reviews, `mergeable_state: unstable`. |
| Zero shared changed paths between `main` and each candidate | Path intersection from each candidate's merge base with `main` | Confirmed for all 7 candidates. |
| 05B and 05C diverge after `fc9645ae`, and both touch `dashboard.ts` | `git merge-base`, `git diff` | Confirmed. See §5.2 for why this overlap is not a material conflict. |
| 03C walk-forward registry is reproducible, SHA-256 `6baa1d4c…ce8d` | Two fresh generations at `dfd230c` on Python 3.12.3, then `cmp` against the archive | Byte-identical, same digest. |
| Storage table (13,895 B/poll basis) | Arithmetic; R5.1 report row 11 | Every row is correct. Two hours is 95.4 MiB. A 4× margin plus the 128 MiB reserve is 509.6 MiB, which is below the 1,024 MiB cap. A 5 GiB free-space floor is 1,024 + 2×1,024 + 2,048 MiB. |
| Clock limits (RTT ≤500 ms, age ≤15 s, ±(750 ms + RTT/2), +2 s/−250 ms) | `utc_reference.py:13-31`, `tick_capture.py:155` at `5acf8ec6` | Match the code. |
| CLI template (`mt5-batch`, `--environment "DEMO LIVE"`, budget flags) | `tick_capture.py:384-391` | Matches. `--environment` accepts only `"DEMO LIVE"`. |
| Demo account and trade API disabled | `tick_capture.py:52-53`, `market_data/mt5.py:23-32` | **Enforced in code** on the batch path. It is not only a procedure. |
| Statistical illustrations | 1.96·√(0.25/300) = 5.66 pp; 1/0.85 − 1 = 17.65% | Correct. |
| No implementation change on the readiness branch | `git diff --stat 18f7510 db34963` | Confirmed: 14 Markdown files only. |

### 3.2 Engineering, operational and owner evidence are kept distinct

The package keeps these classes apart, and this review confirms that it does so correctly. Engineering verification is synthetic tests, hosted CI and independent audits on pinned SHAs. Operational verification is native Windows, MT5 terminal, NTFS, UTC and storage on the target host; **none exists**. Owner authorization is written, stage-specific decisions; **none has been issued for any operational or research stage**. The package does not infer authorization from CI or from QA verdicts. Its operational authorization matrix (handoff §"Operational authorization matrix") is accurate.

### 3.3 Stale, contradictory, missing or overstated claims

Each item is detailed as a finding in §9.

| # | Claim | Status | Finding |
|---|---|---|---|
| 1 | "A completed signed verdict for R3 or its operational readiness descendant was not found." The matrix and blocker register treat R3/readiness disposition as pending. | **Stale.** An independent R3 verdict was committed at 07:49:09 UTC (`3f87c03`), 89 s before the handoff commit (07:50:38). A second independent verdict covering R3, readiness `264b7948` and cut 44 followed at 07:57:20 (`8cb2a05`). Both are signed and they agree. | F-03 |
| 2 | "Two preserved R2 Python suites had 11 failures on R3, including 5 strict XPASS." | **Incorrect count.** The audits and this review find four strict XPASS. The eleventh outcome depends on the filesystem (§4.2). | F-03 |
| 3 | 03B, 03C and 05A rows describe "IQA PASS", and the master report counts them under "Independent QA". | **Overstated.** The QA commits were authored by the same identity as the implementation, on the same branch, and some audit and fix in one commit. No separately authored audit exists for 03B, 03C or 05A. | F-04 |
| 4 | The Phase 04 Sharpe uses "times sqrt(252)". The frozen 03C config and code use `periods_per_year = 365`. The bootstrap seed is proposed as 20261206; the frozen value is 0. | **Contradiction** with the frozen manifest the protocol says it reuses | F-06 |
| 5 | "Final holdout has never been accessed for this assignment." | **True but insufficient.** The 03C runner locks the holdout in code. The holdout period was already handled by other tools, and S01–S05 were specified on 2026-12-03, after the holdout window ended. | F-07 |
| 6 | The dependency map finds no conflict in pinned requirement files. | **Missing gap.** The required repository workflow installs only `requirements-data.txt`, which cannot run the integrated `tests/`. | F-01 |
| 7 | The UAT-R1 and 05C dashboard "divergence" is listed as a release blocker (sequence step 6). | **Overstated as a conflict.** Two disjoint one-line hunks merge cleanly. A combined retest is still required. | F-12 |
| 8 | Local verification uses `/tmp/xau-check-docs.py` and a `/opt/codex/...` path injection. | **Not reproducible** from the repository. This review re-ran the link and SHA checks independently. No hosted run exists at `db34963`. | F-13 |

## 4. Outstanding independent audits: Phase 02B-HDR2 R3 and readiness

### 4.1 Status

| Audit | Commit (UTC) | Scope | Verdict |
|---|---|---|---|
| `claude/phase-02b-hdr2-r3-iqa-tnf9vp` | `3f87c03a` (07:49:09) | R3 `3eb7bd9a` closure of NEW-06/07/08 | NEW-06 PASS. NEW-07 and NEW-08 PASS WITH LIMITATIONS. R3 engineering PASS WITH LIMITATIONS. Pilot NO-GO. |
| `claude/epic-planck-rhtoiv` | `8cb2a05f` (07:57:20) | R3 `3eb7bd9a` **and** readiness `264b7948`. Cut 44/38, JForex integration, owner preflight. | NEW-06/07/08 FIXED. PASS WITH LIMITATIONS for the R3 scope. Readiness has no implementation change. IQA-R3C-01…08 LOW/INFO. Probe and Pilot NO-GO. |

**Reconciliation.** The two audits ran concurrently and neither cites the other's verdict. `8cb2a05` saw the `3f87c03` branch only as "suite, no verdict". They agree on every closure verdict, both reject Probe and Pilot authorization, and both find no HIGH or MEDIUM issue. This review finds no contradiction between them. **The independent engineering disposition of R3 and of its readiness descendant is therefore complete.** Two things remain open:

- (a) Neither report is archived on `main`.
- (b) The owner desktop gate and IQA-R3C-03/04 (owner-document clarifications) are still open.

Passing CI was not treated as approval. Both verdicts are explicit signed reports.

### 4.2 Targeted probe: cut 44

The package and the readiness branch flagged the R2 suite's durable-boundary failure at cut 44 as needing independent disposition. The handoff's "11 failures, 5 XPASS" conflicted with the `3f87c03` result of 10 failures and 4 XPASS. Because of that conflict, this review ran its own probe.

| Probe | Command / file | Result |
|---|---|---|
| R2 audit suites on R3 | R3 `3eb7bd9a` + `scripts/winprep_r2_iqa` from `8a35bafe`; `pytest -q scripts/winprep_r2_iqa` (Python 3.13) | **10 failed, 34 passed, 4 strict XPASS.** The durable-boundary sweep **passes** here. |
| Every victim at every cut | [`cut_victims_probe.py`](xauusd_consolidated_readiness_iqa/cut_victims_probe.py) → [`cut_victims_r3.jsonl`](xauusd_consolidated_readiness_iqa/cut_victims_r3.jsonl) | 205 loss cases. **204 refused** with state unchanged and 0 provider calls. **1 proceeds: cut 44**, and only when the victim is `…0e81ae1b….csv`, which is not the file this filesystem's `glob` returns first. |
| What cut 44 deletes | [`cut44_restore_probe.py`](xauusd_consolidated_readiness_iqa/cut44_restore_probe.py) → [`cut44_restore_r3.json`](xauusd_consolidated_readiness_iqa/cut44_restore_r3.json) | The victim is the open intent's published hard link, not committed evidence. Before any provider call, R3 restores it **byte-identical** (`0e81ae1b…`) from registered staging. It commits generation 2 with the pending table empty and keeps the committed snapshot `3c3af073…` intact. The next request is the planned continuation. |

**Disposition.** Cut 44 is a test-oracle ambiguity, not an implementation defect. The original test picks its victim with `next(glob(...))`, so the result depends on directory order. This matches `8cb2a05` §5.2 exactly: 205 cases, 109 + 88 + 7 refused and 1 legitimate restore. That makes three concordant observations from separate sessions.

## 5. Integration readiness (Task B)

### 5.1 Trial integration in the documented order

In a disposable worktree, `main` `18f7510` was merged with `--no-ff` in this order: INT-CAL `e9b5ffb1` → HDR2 readiness `264b7948` → 03B `e30c5b85` → 03C `dfd230c5` → 05A `16fe479b` → 05B `ecbbb8d2` → 05C `5acf8ec6`. **All seven merges are textually clean.** The result is 342 files and +64,998/−439 lines.

| Check on the integrated tree | Result |
|---|---|
| `node web/tests/parity.mjs`, `engine_regression.mjs` | Pass. 9 cases, 420 trades, 30,000 bars. |
| `make_fixture.py`, then `git diff -- web/tests` | 0 lines. The fixture is current. |
| `check_dataset_commit.py` | Exit 0 |
| Required gate replica: clean venv with `pip install -r requirements-data.txt`, then `pytest tests/ -q`, exactly as in `pages.yml` | **Exit 2: 6 collection errors.** `test_phase_03c_walk_forward.py` needs `jsonschema`. Five `tests/realtime/*` modules need `fastapi`. [Log](xauusd_consolidated_readiness_iqa/integration_ci_equivalent_pytest.txt) |
| Same tree with realtime and test dependencies installed, `pytest tests/ scripts/test_phase_02b_alt2.py` | 1,100 passed, 5 failed (F01 ×1, missing dashboard build ×4; those 4 pass after the build). See §10. |

### 5.2 Dashboard overlap: UAT-R1 versus R5.1

The merge base is `fc9645ae`. On UAT-R1, `dashboard.ts` changes one line in the timezone `change` handler (`renderHistory()` becomes unconditional), which is the UAT-01 fix. On R5.1 it changes one line plus one inserted line in `poll()` (it captures `schema` and toggles `market-data-link`). The hunks are about 135 lines apart. `git merge-tree --write-tree ecbbb8d 5acf8ec` exits 0, and the cumulative trial merge is clean.

**Assessment.** This is a path-level overlap, not a textual or semantic conflict. The two changes have independent triggers and state. It does not need a "reconciliation" design task. It needs one combined synthetic verification on the merged tree:

- the 05B browser suite, including `history_timezone.py`, which is the UAT-01 regression;
- the 05C dashboard market-data-link and diagnostic-display checks;
- stale/503 and expired fixtures.

The package's step 6 "branch divergence" blocker should be reduced to that combined retest (F-12).

### 5.3 INT-CAL repository check failure

PR #11's "Situs & Uji" run 47524712298 failed in `test_protected_baseline` because `git merge-base 3cc6137… HEAD` exits 128 in the depth-1 checkout. This review reproduced the next layer at full depth: on a local merge of `e9b5ffb1` into `18f7510`, the same test fails on `assert not git("rev-list", "--merges", f"{BASE}..HEAD")` because `main` contains merge commits. A later assertion, `git diff ENGINE HEAD -- xauusd …`, would also fail once 03B–05C land. The INT-CAL independent QA already recorded this as **IQA-F01 HIGH** with the same reproduction, so this is corroboration, not a new finding.

**Implication.** Increasing checkout depth does not fix it. The provenance assertion must move out of the repository-wide `tests/` collection into the dedicated workflow or a script given explicit SHAs. Until then, merging #11 makes every later `main` run red, which blocks Pages deployment and hides regressions from every later candidate. The handoff's phrase "local topology differs from PR merge context" understates this; the remediation it names is still correct.

### 5.4 Do the approved candidates keep their assurance after integration?

**Not automatically.** Three structural reasons:

1. **The CI evidence does not transfer.** Every dedicated workflow triggers only on `push` to the candidate's own branch, plus `workflow_dispatch`. Examples: `phase-03c.yml` on `codex/phase-03c-iqa`, and `phase-05c-r5-1.yml` on `codex/phase-05c-r5-1-atomic-publication`. After merging, only `pages.yml` runs on `main` and PRs, and it installs only `requirements-data.txt`. From step 4 on it fails at collection. 03B's `jsonschema` cases would **skip silently** in that gate. The handoff observed this locally: 121 passed and 2 skipped before `jsonschema` was installed.
2. **The INT-CAL topology assertion** makes the gate red from step 2 (§5.3).
3. **The QA independence differs per component** (F-04). The 02A, 02B INT, INT-CAL, HDR2, 05B UAT-R1 and 05C audits are separately authored. 03B, 03C and 05A have only implementer-authored QA.

Integrated full-dependency result: see the addendum in §10. Cross-component risks that the isolated audits did not cover:

| Risk | Why the isolated audits miss it | Mitigation |
|---|---|---|
| Required gate red or silently skipping after merge | Each audit ran on the candidate's own workflow | F-01 CI consolidation before step 2 |
| A merge into `main` with red or unreviewed checks | `main` has **no branch protection** (API: "Branch not protected"). #7 merged with HOLD. | F-02 owner governance |
| Older 05C tooling reading an R5.1 journal | R51-IQA-02 tested R5 against R5.1. After integration, `main` holds only R5.1, but owner hosts can hold older checkouts. | F-09 deployment control |
| The 03C holdout guard aborts fold 8 on real labels | The synthetic tests never present an outcome that crosses 2025-01-01 inside an approved fold | F-08 adapter rule |
| Portfolio risk lockout absent from 03C standalone replay | Acknowledged in the package. 03B and 03C were audited separately. | Already a documented blocker |

## 6. Phase 05C Windows/MT5 diagnostic pilot (Task C)

Synthetic Linux evidence and hosted runners are **not** treated as native Windows or MT5 verification here.

| Area | Assessment | Gaps |
|---|---|---|
| Prerequisites and native environment | Correctly gated on R5.1 §8 items 1–8, all currently unmet. Pins Python 3.12 x64, NTFS, owner-only ACLs and `MetaTrader5==5.0.6231` (matches the pinned runbook). | The pinned runbook's first step clones `codex/phase-05c-live-market-data` (pre-R5.1, the R51-IQA-02 class) and documents a real-account `--environment LIVE` sampled path. The pinned code accepts it (`market_data/__main__.py:51`). The package warns about the older checkout but has no clone step and no explicit prohibition (F-09). |
| Clock and timestamp integrity | Thresholds match the code. Pre/during/post `w32tm` and reference comparison are required. | The attestation source is hard-coded to `https://www.google.com/generate_204` (`utc_reference.py:11`) and is not named in the package. "Direct TLS" fails behind an intercepting proxy. The owner's "approved independent reference" is a second, different source. Both must be recorded (F-10). |
| Startup, shutdown, recovery, containment | One foreground writer, Ctrl+C shutdown, descendant inventory, replay to a fresh path, quarantine preservation, no older tools. Forced-kill and collision drills stay offline. Sound. | Single-writer is procedural until R51-IQA-01's OS lock exists. Accept it explicitly or remediate. |
| Storage, retention, monitoring | Arithmetic verified. A 4× margin is reasonable because ticks are about 8% of bytes per poll (R5.1 row 11), so bytes per poll is not very sensitive to tick density. No automatic retention exists; the manual procedure and 7-day proposal are stated. | Real tick density is unmeasured (§8.4). The proposed envelope is a sizing hypothesis. |
| Failure thresholds and abort | Explicit stop rules: identity/clock/quarantine, 60 s without progress, growth projection, CPU >85% / RSS >1 GiB for 60 s. Operator owns stop. | The window does not exclude the broker's daily rollover or maintenance break, or thin-liquidity periods. These would trip the 60 s rule or bias availability. About 5 complete M15 bins in 80 minutes makes "≥95% M15" effectively 5/5 and statistically weak (the package acknowledges this) (F-11). |
| Evidence and owner authorization | Two separate authorizations: demo verification, then the pilot window and operator. A signed post-pilot disposition is required. Correct and consistent with the rulebook (§8: demo first). | None beyond the above |

**GO/NO-GO.** Pilot **NO-GO**. Demo terminal verification **NO-GO** (not authorized). Offline synthetic Windows drills (R5.1 §8 items 1, 5, 6, 7, with no broker connection) **may be scheduled by the owner**; this report does not authorize them.

## 7. Phase 04 historical research (Task D)

| Requirement | Present in package | Assessment |
|---|---|---|
| Dataset qualification | Provider and legal entity, feed, instrument spec, UTC and DST audit, lineage, reconciliation, bid/ask suitability, immutable fingerprints, verifier identity | Complete as a requirement list. **Blocked on an external data dependency.** The frozen config requires `execution.resolution = "tick"`, which means qualified tick-level bid/ask history from 2020. If only M1 qualifies, the config must be re-versioned before any outcome is viewed (F-08). |
| Calendar verification | Exact broker/server schedule, dated DST, closures with evidence availability. Resolve INT-CAL F03 and F05 first. | Correct. Also depends on F01 (§5.3). |
| Execution manifest | Engine, registry and research pins. Outputs, reproducibility and authorization keys. ID pattern. | Adequate as a blocked template |
| Walk-forward reproducibility | 03C v1: 8 folds, 12-month train, 3-month test, 1-day embargo, 7-day warmup | **Verified.** `folds()` yields exactly 8 folds from 2023-01-01 to 2025-01-01. The registry is byte-reproducible (§3.1). |
| Look-ahead and leakage | Causal prefix invariance, training-only fitting, embargo and purge, `available_at` ordering. Code gate: historical source → `HISTORICAL_QUALIFICATION_UNAVAILABLE`; holdout → `FINAL_HOLDOUT_LOCKED`. | Code-level locks verified (`protocol.py:21-26`, `walk_forward.py:52`). Leakage safeguards rest on implementer-authored QA only (F-04). Fold 8 needs an outcome censoring rule (F-08). |
| Transaction costs | Executable-side bid/ask, slippage by side, commission, financing, 1×/1.5×/2× stresses. Fixed-fill versus re-simulation identified. | Sound and conservative. `cost_stress` implements 1.0/1.5/2.0 (`statistics.py:49`). |
| Acceptance criteria | PF ≥1.30, ≥300 OOS trades, Sharpe ≥1.0, MDD ≤15%, DSR ≥0.95, positive lower bootstrap bound, positive at 1.5× cost, zero leakage | Match the frozen `acceptance` block, **except that the Sharpe annualization conflicts** (F-06). Rejection or "no qualified strategy" is an allowed outcome. Good. |
| Research quarantine | INT quarantine. INT-CAL F07 (CSV loses quarantine). Holdout locked in the runner. | Holdout purity cannot be attested beyond the runner (F-07) |
| Explicit authorization | Separate owner decisions for acquisition, dataset, calendar, execution and single-use holdout | Correct. **None issued.** |

No historical execution, optimization or profitability assessment was performed.

## 8. Signal and production gates

The architecture correctly treats the 05C collector as diagnostic-only, with no route into 05A signals. Actionable signals need all of the following, and none exists:

- a qualified strategy from Phase 04;
- an approved realtime feed contract;
- risk and eligibility approval;
- an independent 05A v2 disposition;
- owner release.

Production also requires the rulebook's staged validation (`docs/TRADING_PLAN.md` §8). Both gates are **NO-GO**. Separately, `CLAUDE.md` still says the repository "is not connected to a broker" and has "55 tests". `main` now contains read-only MT5/JForex history scripts and 163 test functions. That is stale project guidance (F-14).

## 9. Findings

Severity: HIGH blocks a gate and was not identified; MEDIUM materially misstates or weakens a gate; LOW is a correctness or completeness gap with limited impact; INFO is an observation. Reproducibility: **R** = deterministic with a given command; **D** = documentary, from Git or API objects.

| ID | Sev. | Area | Finding | Repro | Minimal remediation |
|---|---|---|---|---|---|
| F-01 | **HIGH** | Integration | The required `pages.yml` gate (the only workflow on `main` and PRs) installs only `requirements-data.txt` and does not build `web/quantlab`. After step 4 it fails at collection (`jsonschema`); after step 5 also `fastapi`. After step 6, four dashboard API tests fail without `dist`. 03B schema cases skip silently. Dedicated workflows never run after a merge. Not identified in the package. | R: §5.1, §10 logs | One CI change, reviewed before step 2: install `requirements-realtime.txt` with pinned `jsonschema`/`httpx` in the gate (or add a `main`/PR integration workflow), run `npm ci` and the build before pytest, and fail on unexpected skips |
| F-02 | MEDIUM | Governance | `main` has no branch protection or required checks. #7 merged on HOLD. #11 has 0 reviews. The release sequence relies entirely on owner discipline. | D: `branches/main/protection` → 404 | Owner: protect `main` with required checks (after F-01) and a required review |
| F-03 | MEDIUM | Documentation | R3 and readiness disposition is reported as pending, but two signed independent verdicts exist (`3f87c03`, `8cb2a05`). The "5 strict XPASS" count is wrong (4). | D: commit times; R: §4.2 | Update the matrix, blockers, sequence step 3 and handoff. Archive both HDR2 QA reports. |
| F-04 | MEDIUM | QA independence | The 03B, 03C and 05A "IQA" is implementer-authored on the same branch, with audit and fix in the same commits (e.g. `e30c5b85`, `ab2088d1`). The package labels it IQA. | D: `git log --format=%an` | Separately authored targeted QA of 03B/03C (causality, fold isolation, freeze, metrics) before Phase 04, and of 05A v2 before any signal path. Relabel in the matrix. |
| F-05 | LOW | Documentation | The master report says 02A/02B INT "are integrated" and INT-CAL "needs integration work" but omits INT-CAL IQA severities (F01 HIGH, F03 and F05 MEDIUM) | D | Carry severities into the matrix |
| F-06 | MEDIUM | Phase 04 | The protocol states Sharpe ×√252. The frozen config and code use 365 (`metrics.py:93,108`; `phase_03c.v1.json`). That is a factor of 1.2035 on the ≥1.0 threshold, depending on the return calendar. The seed is 20261206 versus 0. The day-clustered circular bootstrap is unimplemented (acknowledged). | D | Choose one annualization consistent with the daily return calendar. Re-version the config with a new hash before pre-registration. |
| F-07 | MEDIUM | Phase 04 | Holdout purity cannot be attested. The period 2025-01-01 to 2026-12-01 was handled by other tools (e.g. the 2026-03 HistData partition in `DATA_PIPELINE_RUNBOOK.md`), and S01–S05 were specified on 2026-12-03, after it ended. The code lock covers the 03C runner only. | D | Record designer and operator exposure attestations. Treat the holdout as confirmatory only. Make a prospective post-freeze forward period (demo, per rulebook §8) the decisive out-of-sample gate. |
| F-08 | LOW | Phase 04 | `_inputs` raises `FINAL_HOLDOUT_LOCKED` for any row with `outcome_end ≥ 2025-01-01`, which aborts fold 8 instead of purging it. The manifest does not state the censoring rule. Tick-resolution data is required by the frozen config but not stated explicitly. | R: `test_phase_03c_walk_forward.py:199-200` | Specify in the adapter design: censor or close at the fold end and record open positions. State the tick or bar resolution dependency. |
| F-09 | LOW | 05C ops | The pinned runbook clones a pre-R5.1 branch (`docs/PHASE_05C_WINDOWS_DEPLOYMENT.md:8`) and documents a real-account `LIVE` sampled path (`:47`). The code accepts `LIVE` on the sampled subcommand. The checklist does not prohibit either. | D | Checklist: fresh clone, detach `5acf8ec6`, no other checkouts on host, sampled subcommands and `LIVE` forbidden during 05C |
| F-10 | LOW | 05C ops | The UTC attestation host `www.google.com/generate_204` is hard-coded and unnamed in the package. It needs direct TLS egress. | D: `utc_reference.py:11` | Name the host. Require egress and no TLS interception. Record it alongside the owner's reference. |
| F-11 | LOW | 05C ops | The pilot window does not exclude the daily rollover or maintenance break, or thin liquidity. The 80-minute M15 criterion covers about 5 bins. | D | Schedule inside one continuous liquid session away from rollover. Report M15 as descriptive, with M1/M5 as the screening series. |
| F-12 | INFO | Integration | The dashboard "divergence" is two disjoint one-line hunks and merges cleanly | R: `git merge-tree` | Replace the reconciliation task with a combined browser retest |
| F-13 | INFO | Provenance | The handoff's doc check uses an uncommitted `/tmp` script and an environment-specific path. No CI ran at `db34963`. | D | Commit the checker or cite this independent re-check |
| F-14 | INFO | Guidance | `CLAUDE.md` ("not connected to a broker", "55 tests") is stale relative to `main` | D | Owner updates project guidance |

**No finding contradicts the package's authorization boundaries.** Every gate the package marks blocked or unauthorized remains so.

## 10. Addendum: integrated full-dependency run

This run used the integrated tree from §5.1 with `requirements-data.txt`, `requirements-realtime.txt`, `jsonschema==4.26.0` and `httpx==0.28.1` on CPython 3.12.3, and ran `pytest tests/ scripts/test_phase_02b_alt2.py -q -rs`:

- **1,100 passed, 5 failed, 5 skipped, 3 xfailed** in 603 s ([log](xauusd_consolidated_readiness_iqa/integration_full_dependency_pytest.txt)).
- One failure is INT-CAL F01 (§5.3).
- Four failures (`test_dashboard_api_opt_in_and_execution_isolation[SYNTHETIC|DEMO LIVE|LIVE]` and `test_batch_db_cannot_feed_dashboard_or_execution_api`) need `web/quantlab/dist`. After `npm ci && npm run build --prefix web/quantlab`, **all 4 pass** against the merged `dashboard.ts`.
- `npm test --prefix web/quantlab` passes 13/13, including the type check.
- The 5 skips are the R3 characterization skips already reported by the R5.1 audit.

**Conclusion.** No new cross-component regression was found in the integrated code. Apart from INT-CAL F01, every integration failure comes from the required gate's environment (F-01): missing pins, and no `npm` build before pytest. The F-01 fix must cover all three. These results apply to this local trial merge only. They are not hosted CI on an integrated SHA, which does not yet exist.

## 11. Shortest evidence-supported path to operational validation

Operational validation here means the bounded 05C diagnostic pilot, which is the nearest real-environment gate. It runs from the audited R5.1 pin and does **not** depend on any `main` merge, so F-01, F-02, F-04 and the integration blockers are off its critical path.

1. **Owner documentation fixes** (no code): the F-09, F-10 and F-11 checklist items, and a written disposition of R51-IQA-01/02/03. Either accept them with procedural controls (single pinned checkout, single writer) or request the small engineering fixes the R5.1 audit recommends.
2. **Native environment verification, offline:** on the target Windows host, with no broker, run R5.1 §8 items 1 (worker/Job Object), 5 (abrupt kill, ack-window quarantine, replay), 6 (deployment control) and 7 (runbook). Run §8.3 UTC qualification (HTTPS Date host, W32Time slew).
3. **Independent QA** of that native evidence (targeted delta).
4. **Owner authorization A:** read-only demo terminal verification (§8.2 identity, `tradeapi_disabled`, worker replacement; §8.4 real tick density and bytes per poll), then re-size the envelope.
5. **Owner authorization B:** the two-hour window, operator and stop authority.
6. Run the pilot. Then an independent review of the evidence and a signed owner disposition.

The historical path is longer and depends on external data. It is listed in [`XAUUSD_FINAL_BLOCKER_REGISTER.md`](XAUUSD_FINAL_BLOCKER_REGISTER.md) §3.

## 12. Restrictions observed

There was no broker, demo or live connection, credential, history request, historical run, optimization, holdout access or trading. Disposable worktrees and probe files lived in a scratch directory outside the repository. Candidate checkouts were not modified apart from adding probe files in throwaway copies. Nothing was pushed to any branch except this QA branch, and nothing was merged.

## 13. Reproduction

```bash
git fetch origin '+refs/heads/*:refs/remotes/origin/*'
# Provenance
git rev-parse origin/codex/xauusd-consolidated-system-readiness      # db34963…
git log -1 --format=%cI 3f87c03 8cb2a05 db34963                      # verdict ordering
gh api repos/2013tib-droid/Xauusd/branches/main/protection           # 404: not protected
# Cut-44 probe (R3 + R2 audit suites)
git worktree add --detach r3 3eb7bd9a3f6eb6c228287c0b916f04819af2755b
git archive 8a35bafe902ab7cce5657a471cf1f820d9592880 scripts/winprep_r2_iqa | tar -x -C r3
cp reports/xauusd_consolidated_readiness_iqa/cut_victims_probe.py r3/scripts/winprep_r2_iqa/
(cd r3 && python -m pytest -q scripts/winprep_r2_iqa/test_*.py)       # 10 failed, 34 passed
(cd r3 && PROBE_OUT=$PWD/../v.jsonl python -m pytest -q scripts/winprep_r2_iqa/cut_victims_probe.py)
# Trial integration and required-gate replica
git worktree add --detach integ 18f7510802f4fc8bde244564a787fe4e9377bdd9
for c in e9b5ffb 264b794 e30c5b8 dfd230c 16fe479 ecbbb8d 5acf8ec; do git -C integ merge --no-ff --no-edit $c; done
python3.12 -m venv v && v/bin/pip install -r integ/requirements-data.txt
(cd integ && ../v/bin/python -m pytest tests/ -q)                    # 6 collection errors
# INT-CAL at full depth
git worktree add --detach ic 18f7510 && git -C ic merge --no-ff --no-edit e9b5ffb
(cd ic && python -m pytest -q tests/phase02b_int_cal/test_calendar.py::test_protected_baseline)
# 03C reproducibility
git worktree add --detach c03 dfd230c
(cd c03 && python -m xauusd.research.phase03c.walk_forward_registry \
   --source-sha 4d0b52b1ef15fcc23638f6d2339f77d75a3d2120 --output /tmp/r.json)
sha256sum /tmp/r.json   # 6baa1d4c…ce8d
```
