# Critical path and owner actions

Checkpoint 2026-12-06. Preparation only. Reference authority is the [canonical v1.8 log](https://github.com/2013tib-droid/Xauusd/blob/cde6a1bc785d5fabb6607f8dabf58505774ed855/XAUUSD_MASTER_PROJECT_LOG.md) and the [coordinated delta handoff](https://github.com/2013tib-droid/Xauusd/blob/f699000df06e16721bd7377c78e9f94cdc6aa0db/reports/XAUUSD_COORDINATED_DELTA_IQA_HANDOFF.md).

~~~mermaid
flowchart TD
  DOC["Preparation docs"]
  QA["Claude: exact research, realtime, collector contract and integration delta"]
  CI["Owner + reviewer: main CI, provenance bootstrap and protection"]
  INT["Owner + reviewer: current-base PR #11 and research handoff"]
  DESK["Owner + Windows: reconcile Jalur C, desktop and UAT delta"]
  RIGHTS["Owner: provider rights, access, dated quote calendar and news"]
  HIST["Owner + Windows: authorized historical probe and bounded pilot"]
  FULL["Owner: full acquisition release and coverage qualification"]
  SIGN["Qualified tick, calendar, news, cost and source manifests"]
  TIME["Owner + Windows: target-host timing and authorised native reads"]
  BRIDGE["Reviewed native bridge, clock, recovery and completeness"]
  DIAG["Owner: separately authorised diagnostic pilot"]
  R04["Owner: Phase 04 execution authorization"]
  SC["Owner: preregister USD 100 design and separately authorize after baseline"]
  DOC --> QA
  DOC --> CI
  DOC --> DESK
  DOC --> RIGHTS
  CI --> INT
  QA --> INT
  DESK --> HIST
  RIGHTS --> HIST
  HIST --> FULL --> SIGN
  INT --> SIGN
  INT --> R04
  QA --> R04
  SIGN --> R04 --> SC
  DESK --> TIME
  QA --> BRIDGE
  TIME --> BRIDGE --> DIAG
~~~

The acquisition line uses accepted HDR2 R3 engineering and its own authorization sequence. It can proceed independently of coordinated delta QA once its native desktop, provider rights and stage gates open. Raw qualification may overlap governance and calendar work. Keep the native realtime line separate from Phase 04 historical prerequisites. Native collection qualification is required later for the prospective evaluation and any operational release. Final Phase 04 approval depends on the reviewed handoff, signed qualified datasets and corrected approved freezer protocol, plus explicit authorization.

| Lane | Owner action and exit evidence | Dependency and estimate |
|---|---|---|
| A · Historical | Return existing desktop and provider evidence. Confirm licensed preferred JForex route or XM fallback, reserve private disk, obtain dated sessions and news, then explicitly release one probe/window/product. Release pilot and full acquisition separately after evidence review. | Provider response is unbounded. Allow 0.5–1 working day for owner setup and samples once authorized, and 3–14 days for full ticks plus 4–24h of processing after the full release, subject to provider rate and evidence. |
| B · Native | Return redacted Jalur C artifacts, nominate approved host/terminal/time source and scope, and sign focused UAT. Approve distinct native read and later diagnostic pilot scopes only once their prerequisites are met. | Windows required. 30–60 min each for UAT and focused native evidence, later 2h pilot plus review. |
| C · Timing | Agree availability thresholds before samples; reserve Windows bench time. Preserve the 150 ms cutoff and stop policy. Accept or disposition DC-IQA-01 with target-host data and the independent residual review. | Synthetic plan can be scheduled separately from live terminal access. ~3–5h total for the paired host campaign. Real recovery waits for approved bounded native instrumentation and demo scope. |
| D · Research | Approve provenance, broker-constraint inputs and later Phase 04 release. Review proposed adaptive-policy thresholds, path definitions and risk tolerances before any small-capital execution. | Qualification before Monte Carlo, stress and USD 100 evaluation. 0.5–1 day to sign the input and design package once evidence is available. Implementation work is separately scoped. |
| E · Engineering | Supply independent reviewer and confirm effective protection. Approve a reviewed CI/bootstrap sequence, #11 current-base update only if needed, and later scoped merges. | Can prepare and review the infrastructure while Claude audits. Allow several working hours plus reviews/Actions queues. Implementation review waits for scoped independent delta dispositions. |

## Shortest defensible route to Phase 04

Start rights/calendar/news requests, confirm JForex network status and preflight the established XM desktop while CI/bootstrap review and Claude delta QA proceed. Prefer the already installed XM path for the first approved depth comparison to avoid waiting on the JForex network decision. Preserve the long-run preferred provider criteria. Use the HDR2 month receipts and one shared manifest review to validate each completed partition, reducing end-of-run review. Align quarantine labels early and reconcile coverage progressively. Keep expensive material replay on hold until inputs and the approved handoff are locked.

Prioritize current-base CI plus provenance over duplicate synthetic reruns on old base trees. Reuse exact-pin results when hashes and applicable scope match. Request incremental review only for unresolved trust anchor/topology, writer and collector boundary changes, archived research invariants, or real provider calendar/completeness evidence. No additional HDR2 engineering audit is on this path.

## Remaining gates

- Claude exact-pin research dispositions, writer/API timing, collector residuals and integrated equivalence; no presumed result.
- PR #11 current-base topology, CI/provenance adoption, effective branch protection and reviewer; no PR mutation in this preparation.
- Owner Windows delta UAT, controlled DC-IQA-01 target-host evidence, actual UTC/clock/heartbeat/bridge and bounded recovery evidence; pilot remains separately gated.
- Provider access and rights, full qualified paired ticks, calendar/news, reviewed loader and signed manifest; no known provider is yet qualified.
- Explicit Phase 04 authorization, full-family material DSR/PBO and marked-equity expectancy evidence; separate approval of USD 100 scenario design and execution. No qualified strategy, prospective start, signal or trading authorization.

## Master log update proposal

**2026-12-06 — Parallel data and operational readiness preparation.** Six planning reports prepared from main checkpoint `cde6a1bc785d5fabb6607f8dabf58505774ed855` and remediation reports `f699000df06e16721bd7377c78e9f94cdc6aa0db`. Reconciled HDR2 R3 closure, partial Jalur C/UAT, frozen Phase 04 v2 and owner USD 100 directive. Documented the #11 head and stale tested merge parent against observed main, the reviewed CI/bootstrap/protection sequence and readiness gates. No engineering or operational gate changed. Keep the four pins under independent audit untouched. No data, native demo, pilot, simulation, merge or settings work executed.
