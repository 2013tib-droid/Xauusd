# XAUUSD QuantLab coordinated remediation completion

The corrected research and realtime writer are published for synthetic review. The 13 archived research failures were reproduced independently of one another and dispositioned. The actual v2 writer now gates release on commit timing and clock confidence. Independent delta approval and operational authorization remain open.

## Exact candidates and hosted CI

| Candidate | Branch | Exact SHA | Hosted result |
|---|---|---|---|
| Research | `codex/coordinated-completion-research` | `7888e6d5b6339fe160e355217fcebaa0bbe29cef` | Success, 550 passed and 3 inherited xfails in [47659647402](https://github.com/2013tib-droid/Xauusd/actions/runs/47659647402) |
| Realtime | `codex/coordinated-completion-realtime` | `625e4f02e018acdd02ac3a5a0973a6f9ac590e8b` | Success, 324 regression assertions and 292 separate archived assertions in [47659881966](https://github.com/2013tib-droid/Xauusd/actions/runs/47659881966) |
| Collector contract, unchanged | `codex/coordinated-collector` | `a417d0cb0945ba11b04ba76b96ef78ad89a9e318` | Success, 8 contract cases in [47657538542](https://github.com/2013tib-droid/Xauusd/actions/runs/47657538542) |
| Integrated | `codex/coordinated-completion` | `98950e3d194cbbfce5953ae4b4951ae242cf2d30` | Success, 1,187 passed and 3 inherited xfails. Hosted dashboard passed in [47660089303](https://github.com/2013tib-droid/Xauusd/actions/runs/47660089303) |

GitHub verified both integrated jobs against the exact published SHA. The synthetic job regenerated the registry under two hash seeds, compared the component trees, ran the complete integrated regression suite and reproduced engine parity.

The integrated branch descends from the previous synthetic integration pin `12db284f8eba792929820ce413bb7644b0f440f8`. Its research and realtime trees compare byte-for-byte to their respective component candidates over the checked paths. The approved engine files and bilingual parity fixture are identical to the approved comparison baseline. Parity reproduced 9 cases, 420 trades and 30,000 bars. Dataset quarantine passed. The dashboard source and unchanged browser tests were extracted at `69b45062ebb8b615b46f200c28a078e71b4e503c`. All 13 frontend unit tests passed locally and in hosted CI. Chromium verified pending, eligible, invalidated and expired presentation, including fresh read failures, visibility and offline transitions and stale response refusal. Browser fixtures use actual integrated API projections and a full synthetic mock journal.

### Protocol v2 hashes after re-freeze

The registry source reference is `8259d01a3839943541da0aa0b7fed82d6fc0bb94`.

| Artifact | SHA-256 |
|---|---|
| Configuration | `38b026097100729617b1ba656b4aacf291f18c440a3cfe07b7c7cc44cf996431` |
| Protocol | `6e53e75e7efd989ff68987b7ed9f09e811ada07c6da4aa0d0e7d1f1a95eb1403` |
| Synthetic registry | `5dadd602e999107128f1b49e3d012a912459d4ab13b8fd2379d8f021fe6b3173` |

## Before and after

| Finding | Previous checkpoint | Current engineering status |
|---|---|---|
| 13 archived 03BC test failures | 128 passed, 13 unresolved | 13/13 individually reproduced and dispositioned. Replacement acceptance exercises the new public contract. Independent delta approval **OPEN**. |
| 03BC-01 / 02 | M1 stop corrected in candidate, censoring demonstrated on ineligible selections | M1 stop, exclusive fold-8 cutoff, retained earlier scores and material selection at the 30-trade floor verified. Tick-only late-breach limitation **OPEN**. |
| 03BC-03 / 04 | Synthetic provenance and news fixture introduced | Provenance and news policy boundaries verified. Unregistered generated recipes now fail closed. Qualified data and historical calendar/news **OPEN**. |
| 03BC-05 / 07 / 10 | Frozen family and sparse diagnostics, historical holdout confirmatory only | Material selected test replay and actual bootstrap, unequal calendar-length CSCV corrected, full-family statistical code exercised with generated daily inputs. Ten-member market-replay DSR/PBO and formal qualification **OPEN**. Holdout confirmatory only. |
| RT2-IQA-01 / 02 | Separate deadline and clock prototype | Observed synthetic timing is wired into the actual SQLite writer and latest API. Transport, processing, commit and read clocks are distinguished. Independent delta, native clock/feed and cross-process trusted clock distribution **OPEN**. |
| RT2-IQA-03 / 04 | API checkpoint-only tampering guard, unbounded replay | Archived tampering and rollback guards retained. Checkpoint-bound release, observed recovery budget and stale receipt fencing added. External watermark, coordinated-store corruption and native incremental recovery **OPEN**. |
| RT2-IQA-05 / 07 | Standalone completeness contract and imported independent tests | Synthetic receipt bridge exercises the actual writer and API, and exact CI reruns the archived realtime assertions. Native bridge and independent delta **OPEN**. |
| DC-IQA-01 / R51-IQA-01–03 | No controlled same-host availability comparison, R51 engineering fixes pending IQA | **OPEN**. Collector implementation unchanged. Preserve the exact 150 ms cutoff and fail-closed session stop. |
| PR #11 / CAL-IQA-R-01 | Green head checks and stale base | **OPEN**. Hosted check topology differs from current main as detailed below. |
| Branch protection | Classic replacement blocked and additive ruleset returned HTTP 403 | **OPEN**, owner gate. GitHub returned `protected=false` for main and no repository rulesets. Prior permission outcomes stand. |

## PR #11 and collector residuals

GitHub reports PR #11 open and mergeable against its recorded topology. Its head is `55aff7269b8895f12ce781e0f8b614556e4d9c2f`, reported base `e59fa052c303df62700f0585364a6100dc168bb9` and current main `6c3e68bf2ee7cd7bd97d22f5e42072ac4bc8f71f`. The GitHub merge ref `c60129efb8e586ab9f45e1f81b2a4eaed192c510` has first parent `a3d19acd97440e4d4879b64c177ec9139bbb2785` and the pinned PR head as second parent. Its first parent differs from both the API-reported base and current main. Local `git merge-tree` against current main completed without textual conflicts, yielding tree `a3a1dcc626019db05fe53a945b17411894f21b8a`. Exact-head hosted Situs & Uji, PR provenance and push regression succeeded on [47642120486](https://github.com/2013tib-droid/Xauusd/actions/runs/47642120486), [47642120432](https://github.com/2013tib-droid/Xauusd/actions/runs/47642120432) and [47642115623](https://github.com/2013tib-droid/Xauusd/actions/runs/47642115623). Current-base hosted provenance is still open. [PR #11](https://github.com/2013tib-droid/Xauusd/pull/11)

The existing 3/7,642 and 58/2,606 recovery-overrun observations came from different CPU quotas. This delta adds a synthetic interface bridge and adds no same-host paired availability evidence. DC-IQA-01 remains open. The bridge rejects recovery at 150 ms and stops the receipt generation while propagating a fault to the writer and API.

## Deliverables and gate

- [All 13 research dispositions](XAUUSD_03BC_INDEPENDENT_FAILURE_DISPOSITION.md)
- [Actual realtime writer verification](XAUUSD_REALTIME_WRITER_INTEGRATION_VERIFICATION.md)
- [Minimum independent delta scope and MASTER LOG UPDATE](XAUUSD_COORDINATED_DELTA_IQA_HANDOFF.md)

The USD 100 adaptive-risk research directive remains in the frozen protocol. Main and the canonical log are untouched. Phase 04, historic-data execution or optimization, broker connectivity, demo, pilot, actionable signals, trading and deployment remain gated. Engineering evidence does not confer independent approval or operational authorization.
