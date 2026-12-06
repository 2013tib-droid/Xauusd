# INT-CAL PR #11 verification

## Before

PR #11 was open on `codex/phase-02b-int-cal` at `e9b5ffb1b9b68fd96a0e67d9f8219fa092366ba9`. Its **Situs & Uji** run 47524712298 failed in the shallow merge checkout. The push-only regression run 47524119855 passed. The independently reviewed repair `e601b10d99e463a6db4b1bab211d193d9c86b60a` was two linear commits ahead through `3991182`.

## After

The PR branch advanced with ordinary fast-forward pushes after checking its remote head and ancestry. The final head is `55aff7269b8895f12ce781e0f8b614556e4d9c2f`. GitHub's final merge ref is `c60129efb8e586ab9f45e1f81b2a4eaed192c510`. Its first parent is actual `main` at `a3d19acd97440e4d4879b64c177ec9139bbb2785`. Its second parent is the exact PR head. The PR remains open.

| Event and check | Run | Result |
|---|---:|---|
| PR · Situs & Uji / `uji` | 47642120486 | PASS · 374 passed, 9 skipped, 3 strict xfails |
| PR · Phase 02B INT-CAL / `INT-CAL provenance` | 47642120432 | PASS · standalone verifier logged final head |
| Push · Phase 02B INT-CAL / `regression` | 47642115623 | PASS · 230 passed, parity and dataset guard passed |

The first refreshed head `07d6864d022c7406f08be62eaad7fc07b33b3a6b` had a hosted provenance failure in run 47641767359. GitHub reported stale base metadata `e59fa052c303df62700f0585364a6100dc168bb9`, while the merge ref used current `main`. The final verifier checks the exact event merge SHA, requires two parents with the exact event head second, and requires the reported base to be an ancestor of the actual first parent. It computes the change set from the actual merge base. It sources the standalone verifier from the reviewed immutable commit and requires that commit to be an ancestor of a relevant PR head. The dedicated job uses full history. The nine skips in `uji` come from schema tests on the existing main workflow and persist until the CI change becomes effective.

Four new tests each exercised full-history and depth-one merge clones. Coverage includes reviewed provenance, unrelated deltas, missing verifier, untrusted lineage, malformed SHAs, wrong merge parents and an advanced base. Removing the pinned ancestry check caused the untrusted-lineage test to fail. The unchanged archived calendar suite passed 234/234 on the final head. The prior independent 20/20 relevant mutation evidence remains pinned at 7428e846. The new ancestry mutation is separate.

INT-CAL F01 has the requested hosted PR evidence. CAL-IQA-R-01 enforcement is operational on this PR and still depends on a reviewed bootstrap and a repository rule for future PRs. Before a later calendar-maintenance PR, independently review how the provenance policy will recognize its approved lineage. The calendar is synthetic and quarantined. Production calendar findings and authorization remain open.

[PR #11](https://github.com/2013tib-droid/Xauusd/pull/11) · [Situs & Uji](https://github.com/2013tib-droid/Xauusd/actions/runs/47642120486) · [Provenance](https://github.com/2013tib-droid/Xauusd/actions/runs/47642120432) · [Push regression](https://github.com/2013tib-droid/Xauusd/actions/runs/47642115623)
