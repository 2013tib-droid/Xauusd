# Phase 05B-UAT-R1 · Owner UAT and remediation

The owner completed initial UAT on 5 December 2026. Windows native startup and all 12 initial desktop checks passed. All five dashboard routes opened in responsive simulation. The owner marked cross-page timezone synchronization as failed and withheld release approval.

| Reference | Value |
| --- | --- |
| Dashboard baseline | `6c37159b645366e5cbf5022765d3766f258d3945` |
| Owner UAT candidate | `fc9645aec861b0593cba9b635df312f817e4d5a9` |
| Remediation branch | `codex/phase-05b-uat-r1`, based directly on the owner UAT candidate |
| Owner environment | Windows, PowerShell 5.1, Python 3.12.10, Node.js 22.23.4, npm 10.9.9, Chromium-based browser |
| Dashboard scope | Synthetic `MOCK_V1` data and execution API 2.0.0 |

## UAT-01 · History timezone synchronization

**Severity MEDIUM (provisional). Engineering fix verified locally. Owner retest pending.**

1. Start the [synthetic Windows launcher](../docs/PHASE_05B_UAT_WINDOWS_STARTUP.md) from the remediation checkout.
2. Open History in Asia/Jakarta. Choose M15, S01, then Page 2. The first record reads `26 Mar 2026, 09:45:00` and the snapshot header ends in WIB.
3. Open Research, then System. Change the timezone to UTC. For the regular fixture, System's **Last received** changes from `29 Mar 2026, 14:25:00 WIB` to `29 Mar 2026, 07:25:00 UTC`.
4. In responsive simulation, open Overview, Signals, then History. Confirm the same snapshot and filters remain on Page 2. The first row reads `26 Mar 2026, 02:45:00`, and the snapshot header ends in UTC.
5. Open the first publication detail. Published at and Candle closed at read `26 Mar 2026, 02:45:00 UTC`. Entry deadline reads `26 Mar 2026, 02:45:05 UTC`. The decision remains NO TRADE.
6. While History is visible, switch back to Asia/Jakarta. Confirm the first row returns to `26 Mar 2026, 09:45:00`, and the header and reopened detail use WIB. Select UTC again and reload to verify that the preference persists.

The pinned candidate reproduced the owner's stale `09:45:00` row when the selector and System had already switched to UTC. It repainted History on a timezone change only when History was visible. Returning to a cached History page reused the existing DOM. The fix repaints the cached journal on a timezone change even while History is hidden. Delayed responses render using the current preference, with the existing request cancellation and stale-response checks in place. The timezone handler changes presentation and browser preference storage only.

## Other owner observations

| Observation | Verification or disposition |
| --- | --- |
| OBS-01 · Repeated HTTP 503 on `GET /health` | The v2 endpoint returns HTTP 503 when health is blocked. The browser test verified `ok: false` and the four expected fixture blockers for stale data, connection health, calendar recheck, and news recheck. |
| OBS-02 · Content-script and i18next warnings | Extension origin remains unverified. The targeted runs used clean Chromium contexts and recorded no page runtime errors. |
| OBS-03 · History filters reset after reload | Ordinary route and timezone changes retained the selected filters and Page 2. Reload returned to Page 1 with the persisted timezone. Default History behavior on reload remains in scope for the existing design. |

## Evidence and release status

The targeted Playwright test failed against the pinned candidate with expected `02:45:00` and actual `09:45:00`. It passed with the fix on Linux using headless Chromium 156, Python 3.12.14, Playwright 1.62.0, and Node.js 24.22.3. The run used the official synthetic launcher, independently checked 1440×900, 390×844, and 360×800, and repeated the owner's route sequence with a desktop-to-mobile viewport change. It checked both conversion directions, repeated toggles, detail timestamps and identity, delayed response rendering, and reload persistence. [Targeted browser regression](../web/quantlab/tests/history_timezone.py)

Owner screenshots and a complete console audit were unavailable for this run. The owner confirmed shutdown verbally. The precise owner simulation viewport was unconfirmed, and physical mobile and Windows remediation retests remain pending.

**Owner UAT retest pending. Release approval withheld. Historical validation BLOCKED. Live trading DISABLED. Profitability NOT VERIFIED.**
