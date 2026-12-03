# Phase 05B verification report

| Check | Result |
| --- | --- |
| Python regression | 719 passed across `tests/` and `scripts/test_phase_02b_alt2.py` with pinned Phase 05A dependencies. |
| Legacy Python/JS parity | 9 cases, 420 trades and 30,000 bars. Regenerated fixtures matched the repository. The legacy Pages build completed. |
| Legacy JavaScript regression | 48 manual execution, 14 rejected config, 2 annualization and 4 precision-boundary cases passed. |
| TypeScript and unit suite | Build and 8 tests passed. Coverage includes five server states, expiry, sticky terminal state, request failure, resume suspension, config changes, cursors, schema checks and obsolete operations. |
| Chromium | Desktop 1440×900, mobile 390×844 and tablet 768×1024. Checks include all candle timeframes, ten series, navigation, pagination, filters, timezone, dialog keyboard close, offline/reconnect, resume, schema rejection, no data, safe text and read-only integration. |
| Baselines | Phase 05B contains only scoped additions after the approved v2 parent. Phase 05A, research, Phase 02B gates, strategy configuration and legacy files retain their original content. |

Browser captures use the actual mock v2 SQLite journal. Loading and malformed-response scenarios are driven by test-only Playwright request controls. Test-only clock values exercise all eligibility states in the logic suite. The ordinary demo and its captures use the real server clock. A supplemental synthetic journal exercises actual server expiry with a retained historical plan and no validated reference.

Run the checks with `npm test --prefix web/quantlab`, followed by `python web/quantlab/tests/browser.py` against a running ordinary demo. Install `playwright==1.62.0` and a compatible Chromium browser first. The legacy commands and exact GitHub candidate SHA are recorded by the Phase 05B workflow run.
