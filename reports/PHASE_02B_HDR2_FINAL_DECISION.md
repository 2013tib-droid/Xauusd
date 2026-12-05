# Phase 02B-HDR2 final decision

| Dimension | Verdict |
|---|---|
| Exporter engineering | PASS for local tests and official JForex API compilation. |
| Actual broker connectivity | NOT VERIFIED for XM and JForex. |
| Historical acquisition | 0 new broker files, bytes or observations. |
| Historical data integrity | NOT VERIFIED on direct broker exports. Inherited HDR blockers are open. |
| Provider qualification | NO QUALIFIED PROVIDER. |
| Independent QA | PENDING. Upstream HDR dependency is provisional. |
| Phase 04 authorization | UNAUTHORIZED. All mandatory gates and independent acceptance are required. |

The owner should run the XM November 30 pilot and five-month probes on the authorized Windows terminal, then run the same-window JForex pilot. Review actual extents, hashes, broker rights and dated session evidence before running the full 83-month acquisition. Keep accepted exports gated. [Runbook](PHASE_02B_HDR2_OWNER_RUNBOOK.md) · [QA handoff](PHASE_02B_HDR2_INDEPENDENT_QA_HANDOFF.md)

Resolve the published candidate SHA from the dedicated branch and match it to the hosted result. The immutable parent is `7760a1c0cb155641b3e9a9c0a2d8b46e581ed6f8`. [Candidate branch](https://github.com/2013tib-droid/Xauusd/tree/codex/phase-02b-hdr2-direct-broker) · [Hosted CI](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-02b-hdr2.yml?query=branch%3Acodex%2Fphase-02b-hdr2-direct-broker)
