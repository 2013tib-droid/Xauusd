# XAUUSD CI and branch protection verification

## RC-IQA-01 · HIGH

With only the pinned `requirements-data.txt` installed, Python 3.12.14 reproduced the collection failure on `d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe`. `tests/test_phase_03c_walk_forward.py` imports `jsonschema` during collection and pytest exited 2 with `ModuleNotFoundError`.

The CI-only patch installs `jsonschema==4.26.0`, consumes the existing pinned realtime requirements plus `httpx==0.28.1` when present, checks dependency compatibility, and builds the dashboard from its npm lockfile before pytest when present. The workflow retains dataset validation, Python regression, JavaScript parity and fixture regeneration. Independent local installation of the pinned data, realtime and schema requirements passed `pip check`. The dashboard lockfile built and all 13 frontend unit cases passed locally. The local Node version was 24.22.3. Hosted Situs & Uji uses Node 22.

| Scope | Exact head | Hosted result |
|---|---|---|
| Draft PR #13 on `main`, `codex/xauusd-final-ci` | `a71b92ebccaa113f9d3803b261a40968d49881da` | Run 47641627559, `uji` success, 344 passed, 3 strict xfails, no skips |
| Draft PR #14 on `codex/xauusd-integration-rc`, `codex/xauusd-final-ci-rc-verification` | `0875b37609a9d770d619d1d0e9b838f47834e63d` | Run 47641912676, `uji` success, 542 passed, 3 strict xfails, no skips |
| Dedicated synthetic push baseline | `d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe` | Run 47627047468, archived result 589 passed, 3 xfailed. The command also selected the ALT2 suite |

The hosted PR merge commits were `4296f3c0343b18dbd63db3c58cfb3d962943bef4` and `b8acba59921b63045984bec7772d494e02e53ffd`, respectively. Each PR skipped the Pages build and deploy jobs by design. The strict xfails remain inherited INT findings for reconciliation decimals, empty BI5 partitions and XM volume placeholders. The CI change awaits review and adoption on `main`.

## Main protection gate · PENDING

Repository API returned `protected: false` on `main` at `a3d19acd97440e4d4879b64c177ec9139bbb2785`. Repository rulesets and active branch rules each returned `[]`. The classic branch-protection details endpoint returned HTTP 403, `Resource not accessible by integration`, for both connector and CLI. Automatic approval review blocked a classic protection PUT because it could replace settings whose full details were inaccessible and did not include INT-CAL. The replacement write did not run. A separate additive, main-only ruleset request preserved existing rules and required only the already universal uji context. GitHub returned HTTP 403 for that request. Protection remains unapplied.

Repository owner steps

1. In **Settings → Rules → Rulesets**, inspect existing rules with an account that has repository administration permission. Create or extend an **Active** branch ruleset scoped to exactly `main`. Preserve existing entries and leave the bypass list empty wherever supported.
2. Enable **Require a pull request before merging**, require **1 approval**, and enable **Require approval of the most recent reviewable push**. Enable **Block force pushes** and **Restrict deletions**.
3. Require the GitHub Actions status context `uji`, emitted by **Situs & Uji**. Select GitHub Actions as the source. On classic protection, enable **Do not allow bypassing the above settings**, leave **Allow force pushes** and **Allow deletions** disabled, and preserve any existing configuration.
4. Require the GitHub Actions context `INT-CAL provenance` only after an independently reviewed bootstrap makes its workflow report on every PR to `main`. Confirm a hosted unrelated PR reports success via the inapplicable-delta path and a relevant PR runs the verifier. Requiring it now would block unrelated PRs because the workflow presently lives on the calendar head.
5. Capture `gh api repos/2013tib-droid/Xauusd/rulesets`, `gh api repos/2013tib-droid/Xauusd/rules/branches/main`, and `gh api repos/2013tib-droid/Xauusd/branches/main --jq .protected`. For classic protection also capture `gh api repos/2013tib-droid/Xauusd/branches/main/protection`. Confirm rule enforcement, exact check contexts and app binding, scoped branch, approval count and bypass state.

[CI PR #13](https://github.com/2013tib-droid/Xauusd/pull/13) · [RC verification PR #14](https://github.com/2013tib-droid/Xauusd/pull/14) · [Ruleset settings](https://github.com/2013tib-droid/Xauusd/settings/rules)
