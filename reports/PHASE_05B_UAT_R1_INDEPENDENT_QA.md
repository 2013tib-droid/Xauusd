# Phase 05B-UAT-R1 · Independent QA of the UAT-01 remediation

This is a targeted independent engineering QA. It does not repeat the full Phase 05B audit. It covers only the UAT-01 remediation delta, plus regression checks around that delta. It does not replace owner UAT or release approval.

| Reference | Value |
| --- | --- |
| Original owner UAT candidate | `fc9645aec861b0593cba9b635df312f817e4d5a9` |
| Remediation candidate (audited) | `ecbbb8d2b6511677ed8ca47ff5ef4c850e93c7d3` (`origin/codex/phase-05b-uat-r1` tip at audit time) |
| Audit branch | `claude/phase-05b-uat-r1-iqa-y5v1rt`, branched directly from the remediation candidate |
| Audit date | 5 December 2026 |
| Environment | Linux container, Python 3.12.3, Node.js 22.23.5, npm 10.9.9, Playwright (Python) 1.62.0, headless Chromium 158.0.8127.88 |
| Data | Synthetic `MOCK_V1` v2 replay (23,826 committed events) plus the expired fixture from `web/quantlab/tests/expired_fixture.py` |

## 1. Candidate and ancestry

- Both SHAs resolve to commits. `fc9645a` is an ancestor of `ecbbb8d`.
- `fc9645a..ecbbb8d` contains exactly one commit: `ecbbb8d Synchronize cached History timestamps with the global timezone`.
- The delta changes 5 files (+182/−3):

| File | Change |
| --- | --- |
| `web/quantlab/src/dashboard.ts` | The only production change, at line 632: `if (route === 'history') renderHistory();` becomes `renderHistory();` in the timezone `change` handler |
| `web/quantlab/tests/history_timezone.py` | New owner regression test |
| `.github/workflows/phase-05b.yml` | Adds the branch trigger and the new test step |
| `scripts/check_phase_05b_freeze.py` | Adds the owner UAT report to the allowlist |
| `reports/PHASE_05B_OWNER_UAT_REPORT.md` | New report |

- The delta touches no protected path: nothing under `xauusd/`, `data/`, `configs/`, `schemas/`, `journal/` or `tests/`, and no engine, strategy, execution or dataset code. `scripts/check_phase_05b_freeze.py` passed on the candidate ("Both approved baselines verified · 51 scoped additions"). `scripts/check_dataset_commit.py` exited 0.

### Root cause (code review)

`renderHistory()` builds the History table from the cached `history` page. On the original candidate, a timezone change repainted History only while History was the active route. `navigate()` reloads History only when `!history`. So returning to a cached page showed the DOM built under the old timezone. The fix repaints the cached page on every timezone change. Hidden views are repainted too.

The handler still changes only presentation and browser storage. It does not call `loadHistory`, change `pageIndex`, `cursorStarts`, filters or `snapshot_id`, or touch validation or eligibility state. With `history` undefined, `renderHistory()` writes only the Loading or error placeholder into the hidden view. That is the same text the view already shows.

## 2. Reproducing the defect on the original candidate

Both candidates were built and served side by side from the official launcher (`python -m web.quantlab.serve`). The remediation ran on port 3000 and the original on port 3100, each with its own regular v2 replay. The served `dashboard.js` bundles differ.

| Test | Original `fc9645a` | Remediation `ecbbb8d` |
| --- | --- | --- |
| Owner `history_timezone.py` | **FAIL**: expected `26 Mar 2026, 02:45:00`, actual `26 Mar 2026, 09:45:00` | PASS at 1440×900 with the owner sequence, and at 1440×900, 390×844 and 360×800 |
| Independent `iqa_uat_r1.py --expect-defect` (UAT-01 scenario only) | **Defect reproduced**: on the same `hashchange` the header read `Snapshot 6,350 · Journal order · WIB` and the rows read `09:45:00 … ` while the selector was UTC | "UAT-01 defect NOT reproduced", non-zero exit |

The independent test therefore discriminates between the two candidates. It is not a test that passes either way.

## 3. Independent adversarial browser regression

New file: [`web/quantlab/tests/iqa_uat_r1.py`](../web/quantlab/tests/iqa_uat_r1.py). It was written separately from the owner test and does not reuse its helpers. Each viewport runs these steps:

1. **Exact UAT-01 scenario.** Open History and select M15 and S01, then go to Page 2. The first row reads `26 Mar 2026, 09:45:00`. The detail shows WIB, `NO TRADE` and signal ID `ce67e602…5177`. Then hide History by going to System. Switch to UTC, and System shows `29 Mar 2026, 07:25:00 UTC`. Then return to History.
   - **Immediate repaint.** The DOM is read inside the same `hashchange` dispatch that reveals History, with no wait for network or polling. The first row already reads `02:45:00`, the header reads `Snapshot 6,350 · Journal order · UTC`, and the page reads `Page 2`.
   - **Every row is checked, not only the first.** All 10 rows keep the same series, direction and reason codes. Each timestamp moves back exactly 7 h.
   - **Filters, snapshot and pagination are unchanged.** The filters are still M15 and S01. The snapshot ID is unchanged.
   - **No new `/signals/history` request** is sent for any timezone change.
   - The detail dialog shows Published at, Candle closed at and Entry deadline (`02:45:05`) in UTC, `NO TRADE`, and the same signal ID.
2. **Repeated changes.** Five changes happen while History is hidden, ending in WIB. History is correct on the same `hashchange`. Three more changes happen while History is visible. Each produces the exact WIB or UTC row set.
3. **Every route.** All five routes are traversed. Each is checked for horizontal overflow and for the safety assertions below. History then still shows UTC on Page 2.
4. **Delayed and out-of-order responses.**
   - (a) Two journal requests are held at once: the stale S01 request and the current S02 request. The timezone changes while both are pending. The current request is released first and the stale one last. The S02 rows display in WIB on Page 1, and the stale S01 response never overwrites them.
   - (b) A held request is pending while History is hidden. The timezone changes and History is shown again. The held response is released late. History shows S01 M15 in UTC, the filter is kept, and the late response is ignored.
5. **Reload persistence.** After a reload, UTC is kept. `localStorage['quantlab-timezone']` is `UTC`, and the header ends in UTC. After switching to Asia/Jakarta and reloading, WIB is kept, and the first row reads `07:05:00`, which is `00:05:00` UTC.
6. **UTC → Asia/Jakarta round trip.** This starts from a persisted UTC preference in a separate context. The page opens on Page 2 at `02:45:00`, then goes to Signals while hidden. After a switch to Asia/Jakarta, History immediately shows `09:45:00` and WIB, and the detail is in WIB.
7. **Blocked expired fixture** on port 3001. `/health` returns HTTP 503 with `ok: false`. Every route is checked under UTC, WIB and UTC.

Viewports:

- Desktop 1440×900.
- 390×844 and 360×800, emulated with `is_mobile`, `has_touch` and a device scale factor of 3. Navigation uses touch `tap()`. Each bottom-navigation link is asserted at ≥ 44×44 px and fully inside the viewport.

Safety assertions, applied on every route, after timezone changes and after a reload:

- The feed chip never reads `Feed healthy`. It reads `Stale feed` on both fixtures.
- No uppercase `QUALIFIED` appears unless it is negated.
- No `ELIGIBLE` state is visible.
- The `EXPERIMENTAL` scope badge is present.
- Every `historical_qualification` value seen in any `/api/v2/` response equals `NOT_QUALIFIED`.
- There are no page errors and no console errors. The exception is the expected HTTP 503 resource message for blocked `/health` (OBS-01), which is counted separately.

Result: **PASS at 1440×900, 390×844 and 360×800.** Evidence is in [`reports/phase_05b_uat_r1_iqa/`](phase_05b_uat_r1_iqa/):

- `iqa_browser_evidence.json` holds the DOM captured on `hashchange` and the safety observations.
- `screenshots/*-history-p2-utc.png` shows Page 2 in UTC after returning to History, at each viewport.
- `logs/` holds the run logs.

The Playwright "Task was destroyed but it is pending" lines were removed from `logs/iqa_remediation.log`. They come from intentionally held routes that the dashboard had already aborted, and they are not assertion failures.

## 4. Reported test totals, independently re-run on `ecbbb8d`

| Reported item | Independent result |
| --- | --- |
| 719 Python tests (`pytest tests/ scripts/test_phase_02b_alt2.py`) | **719 passed**, 128 warnings, 272 s |
| 13 frontend unit tests (`npm test --prefix web/quantlab`, including `tsc --noEmit`) | **13/13 pass** |
| Browser E2E: `browser.py` (regular and expired fixtures) | **PASS** at 1440×900, 390×844, 768×1024 and 360×800 |
| Browser E2E: `history_timezone.py` | **PASS**, 4 runs |
| Signal safety: `signal_browser.py` | **PASS**, "Targeted signal-state and snapshot browser checks passed" |
| v2 HTTP smoke test (`smoke_phase_05a_latency_v2.py`) | PASS. `/api/v2/system/status` returned 200 and `/health` returned 503 (blocked, as expected) |
| Cross-engine parity: `parity.mjs` and `engine_regression.mjs` | PASS: 9 cases, 420 trades, 30,000 bars match. 48 manual execution, 14 invalid config and 2 annualization cases. 4 precision boundary cases |
| Fixture freshness: `make_fixture.py` then `git diff --exit-code web/tests/` | Clean, no change |
| `web/build.sh` | Succeeded |
| Dataset guard: `check_dataset_commit.py` | Exit 0 |
| Freeze guard: `check_phase_05b_freeze.py` | PASS on the candidate |

## 5. Observations, none blocking UAT-01

- **IQA-OBS-1 (pre-existing, not a regression).** If the user leaves History while a journal request is still in flight, `navigate()` cancels the request. On return, `!history` triggers `loadHistory(true)`, which goes back to Page 1. Filters are kept, the timezone is correct, and the stale response is ignored. Safety is not affected. The owner may still want to note this when retesting under slow networks.
- **IQA-OBS-2.** Each blocked `/health` poll writes a "503 (Service Unavailable)" resource error to the Chromium console. This matches OBS-01 and is expected while health is blocked. It is not hidden or converted by the frontend: the chip stays `Stale feed`.
- **IQA-OBS-3 (process).** `scripts/check_phase_05b_freeze.py` allows only enumerated UAT deliverables. It will reject this audit's additive paths: this report and `reports/phase_05b_uat_r1_iqa/**`. The new test `web/quantlab/tests/iqa_uat_r1.py` matches the existing allowlist pattern. Per instructions, the audit did not modify the guard. If these files are ever merged, the owner must decide whether to allowlist them. The audit branch is not intended to be merged as-is.
- The audit added no step to the CI workflow. `iqa_uat_r1.py` must be run manually against the two launcher instances, ports 3000 and 3001.

## 6. Verdicts

| # | Item | Verdict |
| --- | --- | --- |
| 1 | UAT-01 remediation | **PASS (engineering-verified).** The defect reproduces on `fc9645a` and does not on `ecbbb8d`. Repaint is immediate on return, with correct labels, detail and identity. Snapshot, filters and pagination are preserved, and no extra requests are sent |
| 2 | Dashboard regression integrity | **PASS.** All reported suites re-run green. No protected paths changed. Blocked health stays blocked, qualification stays `NOT_QUALIFIED`, no signal is presented as eligible or qualified, and parity and fixtures are unchanged |
| 3 | Mobile browser emulation (390×844, 360×800) | **PASS (emulation only).** Headless Chromium with touch emulation, no horizontal overflow, and usable bottom navigation |
| 4 | Physical-device UAT | **NOT PERFORMED.** No physical iPhone, Android or Windows device was used. Browser emulation is not a substitute |
| 5 | Owner acceptance | **PENDING.** This is owner-only. Independent QA cannot grant it |
| 6 | Dashboard release readiness | **NOT APPROVED.** Release approval remains withheld until the owner retests and accepts. Historical validation is still BLOCKED, live trading is still DISABLED, and profitability is still NOT VERIFIED |

## 7. Remaining owner retest checklist

Use the remediation checkout `ecbbb8d` with the [synthetic Windows launcher](../docs/PHASE_05B_UAT_WINDOWS_STARTUP.md).

- [ ] Confirm the checkout is `ecbbb8d2b6511677ed8ca47ff5ef4c850e93c7d3` with `git rev-parse HEAD`.
- [ ] In Asia/Jakarta, open History, select M15 and S01, and go to Page 2. The first row reads `26 Mar 2026, 09:45:00` and the header ends in WIB.
- [ ] Open Research and then System. Switch to UTC. Last received reads `29 Mar 2026, 07:25:00 UTC`.
- [ ] Return to History. Without waiting or refreshing, the first row reads `02:45:00`, the header ends in UTC, and the view is still Page 2 with M15 and S01.
- [ ] Open the first detail. Published at and Candle closed at read `02:45:00 UTC`, Entry deadline reads `02:45:05 UTC`, and the decision is NO TRADE.
- [ ] Switch back to Asia/Jakarta, both while History is visible and from another page. Timestamps return to `09:45:00` and WIB.
- [ ] Reload with UTC selected. UTC persists. Note that reload returns History to Page 1 with default filters, as already disclosed in OBS-03.
- [ ] Repeat on a physical phone, not only browser simulation: viewport behavior, bottom navigation, and no sideways scrolling.
- [ ] Confirm the chip never shows `Feed healthy` on the synthetic fixture, and that Research still shows Historical data qualification as Blocked and No qualified strategy.
- [ ] Capture owner screenshots and a clean-profile console log. Extension warnings (OBS-02) should be excluded by using a profile without extensions.
- [ ] Record the owner acceptance decision and the release decision as separate entries.

## 8. Limitations

- Linux headless Chromium only. No Firefox or WebKit/Safari engine and no Windows host were tested. Physical devices were not tested.
- The Python 3.12 patch (3.12.3) and Chromium build (158) differ from the owner's (3.12.10 on Windows) and CI's pinned environment.
- Only synthetic `MOCK_V1` fixtures were used. No live feed and no real broker were involved, by design.
- The audit is scoped to the remediation delta and its surroundings. The rest of Phase 05B was re-run through the existing suites but not re-audited.
