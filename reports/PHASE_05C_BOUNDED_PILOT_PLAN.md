# Proposed Phase 05C bounded Windows pilot

Status **BLOCKED**. Observation only, on pinned R5.1. Obtain a distinct owner authorization for demo terminal verification before requesting pilot authorization. Complete the target-host prerequisites in the [independent audit](PHASE_05C_R5_1_INDEPENDENT_QA.md#8-pilot-prerequisites) and disposition its open findings. A successful pilot would apply only to the observed diagnostic setup and session.

## Scope and limits

One dedicated Windows workstation, terminal, demo account, XAUUSD symbol and foreground writer. Schedule one two-hour active-session window, including 15 minutes monitored startup, 80 minutes steady observation and up to 25 minutes for a supervised healthy stop/restart and shutdown. Schedule forced-abrupt-kill, blocked SDK and writer-collision drills in offline synthetic rehearsal. Use a manual end timer and observe the process through termination. Allocate a 1,024 MiB journal guard and 2,048 MiB minimum free space. Require at least 5 GiB free at start if replay/staging shares the volume. Two hours extrapolate to 95.4 MiB synthetic base growth; a provisional 4x growth margin plus the 128 MiB admission reserve stays below the cap. Review this envelope with target-volume evidence first. Record CPU/RSS every minute and stop on sustained host pressure, with provisional triggers of host CPU >85% or collector + worker RSS >1 GiB for 60 seconds.

## Proposed decisions

| Evidence | Acceptance and stop rules |
|---|---|
| Terminal/session identity, restrictions and UTC | All gates satisfied at startup and throughout. Immediate stop for account/symbol ambiguity, trading settings change, clock fault, or missing required attestation. |
| Availability and freshness | At least 99% of scheduled steady-state 10 s samples have a current publication within 5 s, with unknown samples counted as unavailable. Report separately during the planned restart. Stop after 60 s without eligible progress during the active session. |
| Processing and storage | Successful batch p95 ≤500 ms at 1 s polling, with all watchdog/faults reported separately. Stop on a publication deadline fault, any quarantine, or measured growth projected to reach the configured cap or headroom floor before completion. |
| Coverage and candles | Explain all missing complete bins and demonstrate at least 95% eligible availability in each M1/M5/M15 series for complete steady-state open bins. Report actual numerator/denominator, quality flags and data corrections. Provider tick completeness remains unknown. |
| Recovery and shutdown | One supervised restart advances from the recorded cursor within 60 s in an open session. Prove the writer and worker stopped, record terminal state, verify journal integrity and compare fresh-destination replay against eligible tables/views. Stop and retain files if there is quarantine, identity mismatch, an unexpected descendant or restart exhaustion. |

These are proposed diagnostic screening thresholds. A short observation with few M15 bins warrants publishing those counts and the sampling limitations. The operator owns start/stop, private access, timestamped observations and escalation. If a stop condition occurs, preserve evidence and close the session. Review deviations and raw evidence privately, sign a pass/fail/inconclusive disposition against each criterion, and reassess findings before any new observation decision. No promotion to production or signal qualification follows automatically.

Use the [owner checklist and evidence template](PHASE_05C_OWNER_CHECKLIST.md) and [Windows procedure](PHASE_05C_WINDOWS_OPERATIONAL_READINESS.md).
