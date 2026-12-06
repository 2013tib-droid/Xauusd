# Engineering release sequence

Read-only repository snapshot, 2026-12-06. Treat the six-report branch as a documentation handoff. Implementation promotion remains gated.

| Object | Observed ref or evidence |
|---|---|
| Actual remote default branch | `main` at `cde6a1bc785d5fabb6607f8dabf58505774ed855`, canonical log v1.8 |
| PR #11 | Open, ready for review, no submitted reviews returned, API mergeable=false at inspection; head `55aff7269b8895f12ce781e0f8b614556e4d9c2f` on `codex/phase-02b-int-cal`; API base `main` with SHA `e59fa052c303df62700f0585364a6100dc168bb9` |
| #11 recorded hosted merge | `c60129efb8e586ab9f45e1f81b2a4eaed192c510`; tested first parent `a3d19acd97440e4d4879b64c177ec9139bbb2785`, second parent exact #11 head. Hosted PR runs 47642120486 and 47642120432 succeeded for that head; push run 47642115623 is reported green. |
| PR #13 | Open draft to main, API mergeable=false, head `a71b92ebccaa113f9d3803b261a40968d49881da`, reported base `a3d19acd97440e4d4879b64c177ec9139bbb2785`; historic CI run 47641627559. |
| PR #14 | Open draft to synthetic RC `d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe`, head `0875b37609a9d770d619d1d0e9b838f47834e63d`, historic CI run 47641912676. Keep it as evidence. |
| Branch protection | Prior report observed protected=false and empty rulesets/rules; admin-only details returned 403 and settings writes were blocked/denied. Effective rules were unavailable via the read-only connector used here. Owner must verify current state. |

Sources: [PR #11](https://github.com/2013tib-droid/Xauusd/pull/11) · [#13](https://github.com/2013tib-droid/Xauusd/pull/13) · [#14](https://github.com/2013tib-droid/Xauusd/pull/14) · [PR topology report](https://github.com/2013tib-droid/Xauusd/blob/d9eb9f62e283f27d42312305cae68b0e4481f1e1/reports/XAUUSD_INT_CAL_PR11_VERIFICATION.md) · [Governance verification](https://github.com/2013tib-droid/Xauusd/blob/d9eb9f62e283f27d42312305cae68b0e4481f1e1/reports/XAUUSD_CI_AND_BRANCH_PROTECTION_VERIFICATION.md)

## Current-base verification for the owner

Run in a review clone after authorization for any PR updates. The commands below only inspect and fetch refs. For any PR, rerun with its number and the base expected for that stage.

~~~sh
repo=2013tib-droid/Xauusd
pr=11
gh api "repos/$repo/pulls/$pr" --jq '{state,draft,mergeable,mergeable_state,head:.head.sha,base:.base.sha,merge:.merge_commit_sha}'
gh api "repos/$repo/branches/main" --jq '{sha:.commit.sha,protected}'
git fetch origin main "refs/pull/$pr/head" "refs/pull/$pr/merge"
git ls-remote origin refs/heads/main "refs/pull/$pr/head" "refs/pull/$pr/merge"
merge_sha=$(git ls-remote origin "refs/pull/$pr/merge" | cut -f1)
git show -s --format='%H %P' "$merge_sha"
gh pr checks "$pr" --repo "$repo"
~~~

If no merge ref exists or parents disagree, hold. Require exactly two parents, first equal to actual current base and second equal to current PR head. Verify the workflow event, merge checkout SHA logged by jobs, exact effective job definitions and results. Allow stale event-base metadata only where the reviewed verifier establishes it as an ancestor of the actual first parent. Require current-base uji with schema/FastAPI/dashboard coverage as applicable, dataset guard and parity, and relevant calendar provenance on full history. Resolve unexpected skips and compare the three inherited strict INT xfails to the pinned evidence. A green head badge alone carries no current-base assurance. Recapture this record immediately before any merge and after any head/base change.

## Minimum reviewed path

The inspected main `.github/workflows/pages.yml` triggers on pushes to main and includes Pages deployment. Treat its enabled deployment path as a release dependency even for CI-only merges. Before any future merge, the owner must separately approve the resulting Pages run or arrange a reviewed governance change that prevents deployment during engineering-only adoption. A pull_request run that skips Pages does not satisfy this check.

1. Owner reviews #13’s CI-only changes and verifies or applies protections requiring the universal uji, with independent reviewer available. Refresh #13 or replace it with a reviewed CI-only equivalent from current main if stale topology cannot be resolved. Confirm hosted current-base checks, pinned Python schema/realtime dependencies, pip check, synthesis-only tests and lockfile-driven dashboard build. Merge only under separate owner release. Time budget ~0.5–1.5 hours plus reviewer queue.
2. Bootstrap universal INT-CAL provenance in a small reviewed main PR containing the workflow and required dispatch/verifier code, with the exact trust anchor and ancestry rule carried from #11. This may share the CI-only PR if the owner explicitly approves the combined isolated infra diff and it yields both hosted proofs. Verify trust anchor reachability for the calendar PR and full history; preserve relevant-delta and fail-closed rules including malformed ancestry. After bootstrap lands, prove an unrelated hosted main PR emits successful `INT-CAL provenance` via the inapplicable path. Also verify the exact relevant #11 merge invokes the pinned verifier. Enable the rule for everyone only after both paths report. Resolve missing context or verifier reachability without bypass. Budget ~1–3 hours plus review and Actions queues.
3. Verify #11 against the post-bootstrap current base, including its calendar diff, only necessary infra reconciliation, fresh reviews and required Actions. Use owner-approved refresh if needed. Recheck exact integration topology and synthetic dataset quarantine. Only then may the owner authorize the calendar merge. The synthetic calendar does not qualify market data.
4. After Claude accepts the exact delta pins and any scoped unresolved findings are addressed, review a main-based integration PR with approved research, realtime and collector changes and the accepted dashboard overlay. Compare source trees against approved pins and review meaningful differences. Repeat only integration/current-base checks invalidated by the new bootstrap or merge topology. Require dataset guard, full suite with inherited limitations tracked, registry reproduction, parity, browser flows, observed writer/API and collector handoff acceptance. Resolve the standalone dashboard freeze guard’s topology policy before requiring it repository-wide. Separate an engineering merge decision from operational promotion. DC-IQA-01, native timing/clock/bridge, Windows UAT, activation and data/Phase 04 authorizations remain explicit releases.

## Owner protection actions

In [Settings → Rules → Rulesets](https://github.com/2013tib-droid/Xauusd/settings/rules), inspect current rules with repo-admin access. Create or extend an **Active** ruleset scoped exactly to `main`, preserving existing requirements and leaving the bypass list empty where supported. Enable **Require a pull request before merging**, ≥1 independent approval, dismiss stale approvals and require approval of the most recent reviewable push. Block force pushes and restrict deletions. Configure required checks from GitHub Actions with branch up-to-date required: `uji` first, `INT-CAL provenance` only after universal bootstrap proof. Confirm an eligible reviewer can approve. For classic protection take equivalent settings and enable no administrator bypass. Record effective rules and selected app identity:

~~~sh
gh api repos/2013tib-droid/Xauusd/rulesets
gh api repos/2013tib-droid/Xauusd/rules/branches/main
gh api repos/2013tib-droid/Xauusd/branches/main --jq '{sha:.commit.sha,protected}'
# If classic protection is used
gh api repos/2013tib-droid/Xauusd/branches/main/protection
~~~

Stop for effective-rule ambiguity, stale base, broken required context or unresolved reviews. For each authorized merge retain prior main SHA, exact approved head/base, checks/jobs, workflow revision, rules snapshot and resulting merge SHA. If green evidence is lost before merge, leave the candidate staged. If a merged regression surfaces, freeze downstream promotion, preserve the evidence and use a reviewed revert PR against current main, newest dependent change first. If bootstrap rollback would remove a required context, restore a valid emitter or have the owner review the corresponding rule repair before rollout. Keep candidate refs, journals and manifests available for diagnosis. This preparation did not refresh any PR, merge, or edit settings.
