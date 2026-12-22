# Contribution guide (English)

[Indonesian contribution policy](../../CONTRIBUTING.md) · [Code of conduct (ID)](../../CODE_OF_CONDUCT.md) · [Synthetic quickstart](QUICKSTART_EN.md) · [Private security reporting](SECURITY_EN.md)

This is an English companion to the existing policy, not a new approval or license grant. Public contributions, publication and redistribution remain subject to maintainer approval and license/provenance clearance. The current feature freeze limits work to approved scope and launch-blocking fixes; do not propose implementation of new features as already authorized.

## Prepare an approved, focused change

- Check open issues and pull requests. Read [the binding plan](../TRADING_PLAN.md), [repository rules](../../CLAUDE.md) and the [Master Log §6](../../XAUUSD_MASTER_PROJECT_LOG.md).
- For a documentation fix, identify the exact ambiguity and a reproducible way to verify the correction.
- For an approved research proposal, use synthetic input only. Specify the hypothesis, comparison, costs, information cutoff, rejection criteria and negative controls before an experiment. A proposal is not execution approval.
- Preserve close-time confirmation and next-open execution, shifted H4/H1 features, one sizing function and conservative stop-first handling. Approved changes that affect indicators, strategy, engine or metrics must update the browser port, run `python3 web/tests/make_fixture.py`, review and include the fixture changes, then repeat parity. Do not regenerate to hide divergence.
- If provenance, time zone, partition, permission or evidence is unclear, stop and record it as unverified. Never open the holdout or a mixed input file. Wait for written owner instructions on D-TZ, provenance and L5 when relevant. No historical, collection, pilot, native, demo, live or risk change follows from an issue, PR or passing test.

## Validate only within the approved synthetic scope

Use a clean checkout, CPython 3.12 and Node 22 as in the uji job. Follow the [quickstart](QUICKSTART_EN.md) to capture versions and synthetic output. The existing contribution policy additionally lists:

```sh
node web/tests/parity.mjs
node web/tests/no_lookahead.mjs
```

Both Node checks must exit with code zero. Simulated numbers have no predictive value. For CI-like coverage, the Indonesian policy also lists `npm ci --prefix web/quantlab`, `npm run build --prefix web/quantlab` and `python -m pytest tests/ -q`. The full order is in the [workflow](../../.github/workflows/pages.yml). Review the extra dependencies and access boundaries before running them. Record installation failures and skipped tests, and do not quietly change versions to make a check pass.

## From issue to pull request

1. Use the existing bug, documentation or methodology form; give a minimal synthetic reproduction only. Never post market exports, account identifiers, credentials, raw logs, personal screenshots or local paths, including in Git history and artifacts. Sensitive issues must use a verified private route.
2. Branch from current main, keep a single focused diff, and follow the repository's Indonesian documentation/commit convention (approved English companion documents retain their language). Identify origin and distribution authority for each new item, and hold third-party material whose permission is unclear; public visibility is not a license.
3. Review the staged diff. Record base and tested candidate SHAs, environment, commands, passed/failed/skipped counts and limitations. Separate direct evidence from reports by others. For a project-status change, check the log numbers used by other open PRs and follow §6 in the same PR, including the progress page and blocker matrix when affected. If your scope forbids that, hold integration for owner reconciliation. Never claim completion before integration.
4. An independent reviewer repeats the relevant evidence and negative controls on the final candidate; record the reviewer, tested SHA, verdict and limits, and repeat after relevant changes. Wait for required CI and owner approval. Never self-approve or bypass branch protection.
