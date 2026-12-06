# XAUUSD QuantLab owner action checklist (independent)

Audited readiness SHA **`db34963263e0fba6b97bb37e4cae55ea58af22b5`**, reviewed 2026-12-06 UTC. Every item here is an owner decision or an owner-run activity. Nothing in this list is pre-authorized by this review. Blocker IDs refer to the [blocker register](XAUUSD_FINAL_BLOCKER_REGISTER.md).

## 0. What stays forbidden until a separate, written decision

- [ ] No broker, demo or live terminal connection for 05C or HDR2 beyond what a written authorization names.
- [ ] No historical Probe, Pilot or Full acquisition (B-05).
- [ ] No Phase 04 execution, optimization or holdout access (B-21, B-22).
- [ ] No actionable signals, orders or production deployment (B-23, B-24). `docs/TRADING_PLAN.md` §8 order is fixed: backtest → demo → live 0.25% → full risk.
- [ ] During 05C work: do **not** run the sampled `python -m xauusd.realtime.market_data mt5 …` path, and never use `--environment LIVE` (F-09).

## 1. Repository and governance (no market access)

- [ ] **B-15.** Enable branch protection on `main`: required status checks, once B-01 is fixed, and at least one review. Today `main` is unprotected, and #7 was merged while on HOLD.
- [ ] Decide whether to open the docs-only PR for `codex/xauusd-consolidated-system-readiness`. Ask for these corrections first: F-03 (R3 verdicts exist; 4 XPASS, not 5), F-04 (03B/03C/05A QA is not independent), F-06 (Sharpe annualization).
- [ ] Decide whether to archive the two HDR2 R3 independent reports (`3f87c03a`, `8cb2a05f`) on `main` with a docs-only PR.
- [ ] Commission the CI consolidation task (B-01) and the INT-CAL F01 fix (B-02). Do not merge #11 before both workflows are green on the PR and an independent F01 check is done.
- [ ] Commission targeted independent QA for 03B/03C (B-07) before any Phase 04 decision, and for 05A v2 (B-08) before any signal work.
- [ ] Update `CLAUDE.md` (F-14). It still says the repository is not connected to a broker and has 55 tests.

## 2. Phase 05C diagnostic pilot path (shortest path to operational validation)

Run in this order. Stop at the first failure and preserve evidence.

1. [ ] **Disposition R51-IQA-01/02/03 (B-13).** Either accept them in writing with procedural controls (one pinned checkout, one writer, no older tools on the host), or request the small engineering fixes recommended by the R5.1 audit.
2. [ ] **Fix the plan documents (B-14).** Add the following:
   - a fresh clone, then `git switch --detach 5acf8ec6f47be7bd2522b0229818bbb1b7194871`, with every other checkout removed from the host;
   - the clock host `https://www.google.com/generate_204` named, with direct TLS egress and no TLS interception;
   - a window inside one continuous liquid session, away from the daily rollover or maintenance break;
   - M15 reported as descriptive, with M1/M5 as the screening series.
3. [ ] **Native offline drills (B-10), with no broker connection.** On the dedicated Windows host:
   - worker timeout, TerminateProcess, Job Object descendant kill, supervisor crash, failed `close()`;
   - abrupt kill and restart, acknowledgement-window quarantine and replay refusal on the NTFS volume;
   - single writer and version control.

   Record timings and logs privately.
4. [ ] **UTC qualification (B-11).** Record `w32tm /query /status /verbose` and `/source`, TLS and RTT to the attestation host, and comparison with your approved reference. Do this before, during and after a multi-hour idle session. Count the safe stops.
5. [ ] Send items 3–4 for **targeted independent review**.
6. [ ] **Authorization A (B-16).** In writing, scoped to read-only demo verification. Name the host, terminal, demo account (privately), symbol and duration.
7. [ ] Under A **(B-12)**:
   - confirm demo `trade_mode`, `tradeapi_disabled = True` and Algo Trading off;
   - confirm the exact Market Watch symbol and worker-replacement behaviour;
   - measure real ticks per second and bytes per poll, then re-size `--journal-budget-mib` and `--min-free-mib`.
8. [ ] **Authorization B (B-17).** In writing: the two-hour window (UTC), the operator, stop authority, retention period and evidence access list.
9. [ ] Run the pilot under the observation checklist. Halt on any stop rule. Verify shutdown, record cursor state, preserve files.
10. [ ] Commission an independent review of the pilot evidence, then **sign the pass, fail or inconclusive disposition** for each criterion. A pass qualifies only that diagnostic setup. It does not qualify signals or production.

## 3. Historical data path (longer; external dependency)

1. [ ] **HDR2 owner desktop gate (B-04).** Run the existing offline preflight checklist on `3eb7bd9a`/`264b7948`. Stay in one PowerShell session at the repository root (IQA-R3C-03). Use the checklist's own clone step, not the R2 single-branch clone (IQA-R3C-04).
2. [ ] Decide, per provider, whether to authorize a bounded historical **Pilot** in writing (B-05). Then get an independent review of its evidence before any Full authorization.
3. [ ] Provider and dataset qualification (B-06). Confirm that **tick-level bid/ask from 2020** is obtainable and licensed. If it is not, require a re-versioned research config before anyone sees outcomes.
4. [ ] Calendar evidence and INT-CAL F03/F05 resolution (B-18).
5. [ ] Commission the historical loader with fold and holdout censoring (B-19), and its independent QA.
6. [ ] Approve the Phase 04 pre-registration corrections (B-20):
   - one Sharpe annualization convention;
   - the seed and bootstrap implementation;
   - a written exposure attestation for 2025-01-01 → 2026-12-01;
   - a prospective post-freeze forward (demo) period as the decisive out-of-sample check.
7. [ ] Phase 04 execution authorization bound to the manifest hash (B-21). Separately, a single-use holdout release (B-22).

## 4. Dashboard

- [ ] Owner retest of UAT-01 on Windows, on `ecbbb8d2` (B-09).
- [ ] After steps 4–5 of the release sequence, run a combined synthetic browser retest of UAT-R1 and 05C on the merged tree. The `dashboard.ts` overlap merges cleanly (F-12).

## 5. Record template

| Decision | Scope and SHA | Date (UTC) | Signed by | Evidence reference |
|---|---|---|---|---|
| R51-IQA-01/02/03 disposition | `5acf8ec6` | | | |
| Authorization A: demo verification | | | | |
| Authorization B: pilot window | | | | |
| HDR2 desktop gate result | `3eb7bd9a`/`264b7948` | | | |
| Historical Pilot (per provider) | | | | |
| Phase 04 execution | manifest hash | | | |
| Holdout release | manifest hash | | | |
