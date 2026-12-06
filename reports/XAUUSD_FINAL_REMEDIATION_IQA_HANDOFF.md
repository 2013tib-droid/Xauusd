# XAUUSD final remediation independent QA handoff

Start with the canonical master log at `a3d19acd97440e4d4879b64c177ec9139bbb2785` and targeted independent QA at `7428e8467bc20074aa76d17fb9c7afaa684e6bdf` on `claude/xauusd-quantlab-iqa-kur7ni`. Preserve the existing 03B/03C and realtime v2 audit pins and independent verdicts.

| Review | Exact candidate | Independent acceptance scope |
|---|---|---|
| CI | `a71b92ebccaa113f9d3803b261a40968d49881da` and RC CI-only overlay `0875b37609a9d770d619d1d0e9b838f47834e63d` | Confirm workflow diff, pinned resolved dependencies, actual PR merge topology and run results. Preserve strict xfails and dataset/fixture guards. Review build step against the pinned dashboard lockfile. |
| INT-CAL | `55aff7269b8895f12ce781e0f8b614556e4d9c2f` | Verify PR #11 check-run head and merge parents against the hosted PR and push logs. Re-run positive, missing, malformed, untrusted and unrelated cases. Independently inspect trusted verifier extraction and workflow/bootstrap tamper surface. Before requiring the check on main, prove it reports on a hosted unrelated PR. |
| Collector | `6e2608d3606c370e38e149f414faf08a1bebf0f1` | Replay safety suite and archived R5.1 probes. Mutate token fencing, late delivery stop, recovery deadline threading, acknowledgment classification and the legacy quarantine setting. Inspect worker cleanup and the one-outstanding-request lifecycle. Re-run a paired 80-trial baseline and final candidate campaign on an otherwise idle, pinned four-vCPU Linux host with identical predeclared load and disk conditions. |
| Repository protection | `main` at `a3d19acd97440e4d4879b64c177ec9139bbb2785` when inspected | Verify active rules via repository API after an authorized admin applies them, including exact status names, independent approval, force-push/deletion restrictions and bypass. |

Collector QA should test the exact archived R5 binary/source against a newly quarantined journal, a legacy quarantine reopened by the final writer, and a confirmed eligible journal. Include contention held through acknowledgment and released before FAULT, contention that outlasts the FAULT attempt, late worker finish and timely worker finish with late supervisor receipt. Check no new evidence becomes eligible and replay/cursor/seal remain consistent with the contract. Treat target Windows/MT5 timing, Job Object behavior, clock trust, and target storage as separate evidence gates under separate owner authorization.

The reviewed candidate lineages remain isolated. No new historical acquisition or research execution, live or demo pilot, actionable signal, trading, deployment or implementation merge is authorized by this handoff.

[CI and protection](XAUUSD_CI_AND_BRANCH_PROTECTION_VERIFICATION.md) · [PR #11](XAUUSD_INT_CAL_PR11_VERIFICATION.md) · [Collector](XAUUSD_COLLECTOR_TIMING_REMEDIATION.md)
