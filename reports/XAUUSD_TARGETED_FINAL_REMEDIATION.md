# XAUUSD targeted final engineering remediation

Candidates descend from the independently audited pins. The supplied v1.11 checkpoint and the independent reports and test evidence remain at their original SHAs. The canonical main log advanced independently to v1.12 during verification.

| Candidate branch | Exact head | Hosted CI |
|---|---|---|
| `codex/targeted-final-research` | 829528b5afb49cf329c2c74c704bdc330cfb5ad0 | [47709621220](https://github.com/2013tib-droid/Xauusd/actions/runs/47709621220) |
| `codex/targeted-final-realtime` | 81d6d7ce6f10e9740c866afc0162f05ed069a243 | [47710139315](https://github.com/2013tib-droid/Xauusd/actions/runs/47710139315) |
| `codex/targeted-final-integrated` | 1c50ef61ae45f1e5d65b207bc4db8fbf75e557ba | [47721725784 synthetic/dense/dashboard](https://github.com/2013tib-droid/Xauusd/actions/runs/47721725784) · [47721725907 realtime](https://github.com/2013tib-droid/Xauusd/actions/runs/47721725907) |

## Finding dispositions

| Finding | Disposition |
|---|---|
| DQA-R-01 | Stop handling implemented for the five reproduced paths. Re-verification requested for execution chronology and model boundaries. |
| DQA-R-02 / RT2-IQA-07 | Independent CI suites promoted. Original archives retained. Research mutation S02 and S06 now reintroduce stop suppression through the new matching gate, because the old late-open capture state was removed. |
| RT-DQA-01 | Observed writer and API implement external rollback detection. Synthetic verification only. Native trust-provider and crash qualification remain open. |
| R51-IQA-01/02/03 | Independent closure carried from the collector QA. Collector candidate `a417d0cb0945ba11b04ba76b96ef78ad89a9e318`. |
| DC-IQA-01 | **OPEN** pending target Windows/MT5 measurements. Preserve 150 ms and the fail-closed session stop. |
| 03BC-06 | **Partial / deferred**. Protected engine sizing remains as audited. |
| CAL-IQA-R-01 / RC-IQA-01 | Current-base PR #11 checks passed. Main adoption, independent provenance enforcement and protection remain open. |
| INT IQA-F01/F02/F03 | Three inherited INT strict xfails carried on the research/integrated path. |

The frozen USD 100 adaptive-risk directive and existing thresholds remain byte-identical. The new synthetic registry is pinned separately to the corrected research source revision. Phase 04 still requires independent stop verification, qualified data and loader, calendar and news evidence, full-family statistics on material replay, protocol approval and explicit execution authorization. Native operation still requires the independent trust provider, qualified clocks and writer liveness, incremental recovery, native bridge completeness and target-host timing. Actionable signals remain blocked.

## Governance and exact-base evidence

- Current observed `main` was `fb149e132d4b4ce5c734bb17c2e16d59f42a27d5` (master log v1.12). Its only change since the supplied v1.11 checkpoint was the canonical log update for the separate low-storage track. GitHub reported `protected=false` and no rulesets. Drafts #13 and #14 pointed to `a71b92ebccaa113f9d3803b261a40968d49881da` and `0875b37609a9d770d619d1d0e9b838f47834e63d`. The existing INT-CAL provenance workflow and Pages dependency repair have yet to be adopted on main.
- Refreshed PR #11 with a fast-forward empty commit `6ac0653407baa9f415c004c5db74214eca58cf50`, retaining the tree and linear standalone provenance. GitHub built merge `549054f20b0e9325fab3ca25a8c68a848e18f018` with the observed main as first parent and refreshed head as second parent. The PR API still reports base field `e59fa052c303df62700f0585364a6100dc168bb9`. The observed merge parents and checkout logs establish the tested base. Hosted jobs passed on the merge checkout. [Provenance](https://github.com/2013tib-droid/Xauusd/actions/runs/47723219271) · [uji](https://github.com/2013tib-droid/Xauusd/actions/runs/47723219245) · [head regression](https://github.com/2013tib-droid/Xauusd/actions/runs/47723213707)
- The separate workflow-only bootstrap is `b1d528806defba6d01c563186b74647042a35cad`. It carries the reviewed Pages test dependency/build delta from #13 and adds a read-only PR workflow pinned to the existing provenance checker. A local synthetic PR merge verified that the pinned checker treats the bootstrap-only delta as inapplicable. The checker commit must remain reachable in GitHub Actions. Review the bootstrap, exercise the inapplicable branch on an unrelated PR, then apply owner-approved protection and required checks after validating names and exact merge behavior. Recheck PR #11 if main advances. A main adoption triggers the existing Pages workflow and requires separate review of that deployment. The independent v1.12 main update triggered the existing GitHub Pages workflow, and its deploy job passed. This remediation used candidate pushes and pull-request checks. [Main workflow](https://github.com/2013tib-droid/Xauusd/actions/runs/47721701882) [Bootstrap branch](https://github.com/2013tib-droid/Xauusd/tree/codex/targeted-workflow-bootstrap-v112)

## Verification evidence

- Local stop verification reproduced five expected failures on the baseline. Five original cases and four additional short bar cases passed. Local runs passed the four original dense fixtures, the added dense order/test perturbation and warmup/isolation regression, and 51 fast research and previously accepted stop cases.
- The untouched realtime archive from `0f7d2cc548ce4ecc4fd751f5523ee3504c303f70` passed **292 assertions** locally with `--runxfail`. The standalone synthetic collector handoff passed 20 cases.
- Protected engine and component tree comparisons passed. Quarantine and both registry checksum manifests passed. Engine parity matched 9 cases, 420 trades and 30,000 bars, plus 68 boundary/validation cases. At a fixed source SHA the corrected registry differs from the archived registry only in provenance hashes. The separate corrected SHA-pinned registry digest is `e21cdcc9ef68c2f647a2bdd173a9702c0ba6fdadda27cee6dd1e594d01da928c`.
- Ten focused rollback, restart and receipt-binding cases passed locally. Isolated local mutation runs killed R02/R03 (later clock estimate), R10 (post-commit fence) and R12 (restart withdrawal). Four focused deadline and restart regressions also passed on the final realtime pin. Registry generation matched locally for hash seeds 0, 4242 and 99.
- The exact research and realtime runs passed, including 18/18 and 21/21 mutation jobs respectively. The previous integrated SHA passed realtime and dashboard. Its combined synthetic job reached the 20-minute limit in the dense suite. The final integrated SHA changes only the workflow, running the dense suite in a separate job with its own existing 20-minute budget. On that exact integrated SHA, the synthetic workflow passed 1,187 regression tests with three inherited xfails, all 46 independent research tests including the dense fixtures, the registry and parity checks, and the dashboard job. The integrated realtime workflow passed 324 in-tree assertions, all 292 untouched archived assertions, and all 49 promoted writer/API cases.

## MASTER LOG UPDATE

Proposed append after v1.12.

- Targeted synthetic remediation candidates 829528b5afb49cf329c2c74c704bdc330cfb5ad0 (research), 81d6d7ce6f10e9740c866afc0162f05ed069a243 (realtime) and 1c50ef61ae45f1e5d65b207bc4db8fbf75e557ba (integrated). DQA-R-01’s five independent strict xfails reproduced, then passed as ordinary regressions. External high-watermark added to observed v2 with fail-closed handling for unavailable or inconsistent durable state. Native rollback protection remains unqualified. Exact-SHA hosted CI passed for all three candidates. Preserved all 13 accepted research invariants, killed 18/18 research and 21/21 realtime mutants, and passed the 292 archived realtime assertions.
- R51-IQA-01/02/03 independently closed. DC-IQA-01 open pending target Windows/MT5 evidence. Retained 150 ms deadline, single-timeout session stop, 03BC-06 sizing disposition and the frozen USD 100 directive.
- PR #11 refreshed without merge and checked against main `fb149e132d4b4ce5c734bb17c2e16d59f42a27d5`. Workflow bootstrap prepared. Main adoption, protection, native trust and bridge, incremental recovery and Phase 04 gates remain open. Request targeted independent re-verification of changed paths only.
