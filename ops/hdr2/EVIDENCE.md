# Evidence packaging and redaction

Menu option 7 atomically writes `evidence-review.json` in the private local workspace. It performs no upload. The owner reviews the file and decides whether the approved private QA recipient may receive it. Aggregate times, counts and hashes may still be commercially sensitive.

The JSON is built from an allowlist:

- Candidate Git SHA, immutable dependency SHA, Windows architecture, PowerShell and Python versions, and verified MetaTrader5 and NumPy pins.
- Fixed window ID, product, finite checkpoint status, observed row count, byte count, first and last observed UTC, and verified raw SHA-256. The exporter rechecks checkpoint bounds, byte lengths and fingerprints. Aggregate coverage is derived from those receipts for each observed product and month. An acquisition summary must agree with the receipts before all windows can be called observed.
- Pilot validation state, selected nonnegative diagnostic counters, and validated hashes under a fixed list of relative logical output names. The validation receipt binds the diagnostic summary to the fingerprint-checked pilot. A new pilot attempt invalidates that receipt.
- Independent QA remains pending. Actual XM connectivity, historical acquisition and coverage, clock/calendar, rights and source independence remain `NOT VERIFIED`. Provider qualification is `NO QUALIFIED PROVIDER` and Phase 04 is `UNAUTHORIZED`.

Broker logins, account numbers, broker company/server and symbol fields, terminal identity, credentials, machine paths, arbitrary SDK output, price/volume observations, individual timestamps beyond aggregate extents, and raw or derived files are excluded. Neither this packet nor the private working files belong in Git. A previously generated packet is a snapshot. Regenerate after an operation and verify that it reflects the intended run before sharing.
