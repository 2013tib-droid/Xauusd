# Phase 03C QA handoff

Approved baseline `e30c5b858e33864d0147e0abd68bfdbbdf36a53d`. Review branch `codex/phase-03c-research-evaluation`.

1. Inspect candidate ancestry and the workflow's protected-path comparison. The standalone legacy replay, Phase 02B gates, and Phase 03B-IQA tests and implementation are included in the protection.
2. Inspect the Actions artifact named `phase-03c-<commit SHA>`. It contains `candidate.sha`, `experiment-registry.json`, and `SHA256SUMS`. Validate artifact checksums and match the SHA against the Actions run. The registry generator is in `xauusd.research.phase03c.registry`.
3. Reproduce the synthetic evidence with the pinned dependencies and the commands in the test report. Review tick/M1 differences using the same generated path and the legacy M5/M15 experiment as a comparison.
4. Check the unresolved production dependencies before any historical activation. These include dataset qualification, coverage semantics for mixed-resolution feeds, authenticated holdout controls, durable portfolio state, a broker adapter, and calibrated transaction costs.

Research status remains historical validation BLOCKED and profitability NOT VERIFIED.
