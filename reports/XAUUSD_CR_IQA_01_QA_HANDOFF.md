# Narrow independent QA handoff

> **Diperbarui 8 Des 2026 (v1.23):** pin di dokumen ini sudah usang. Kode yang ditinjau kini ada di `main`.
> Pakai [handoff gabungan B1/B16](XAUUSD_INDEPENDENT_REVIEW_HANDOFF_B1_B16.md) di commit `933cce5`.

Review the completion of DQA-R-01 in the two execution files on the exact research and integration SHAs in the [hosted CI register](XAUUSD_RELEASE_HOSTED_CI.md). Compare their Git blobs, verify the six reproduction cases are byte-identical to QA reference `1f04100`, and repeat the baseline and candidate controls in the [regression evidence](XAUUSD_CR_IQA_01_REGRESSION_EVIDENCE.md).

Check the stop-evidence cursor across an arbitrary admissible missing/late chain. Verify the adverse side, stop/target precedence, through-stop opening fill, slippage and observation time. Probe interruptions by incomplete, late and calendar-overlap bars, recovery at a valid quote, target-only evidence without corroboration, and end-of-input censoring. Kill S19 and S20 independently and inspect exact-commit hosted job results, including dense tests. Verify that synthetic registry changes are restricted to provenance and dependent hashes.

Return an independent DQA-R-01 disposition with the exact candidate and QA SHAs, counts and residuals. Leave closed HDR2, storage, realtime and collector findings at their recorded scope unless direct regression evidence warrants reopening. Native evidence review and owner authorization remain separate gates. Phase 04 and all operational NO-GOs remain in force.
