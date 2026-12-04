# Phase 02B-HDR2 independent QA report

**Candidate** `6580f4f3ad62387a3e374de90dff59af8e34e5e7` on `codex/phase-02b-hdr2-direct-broker`. **Immutable base** `7760a1c0cb155641b3e9a9c0a2d8b46e581ed6f8`. This QA branch adds files only. It does not modify the candidate or any approved baseline. All checks below are synthetic engineering checks unless stated otherwise. **No broker connection was made and no broker data was observed.**

## Verdicts

| Dimension | Verdict |
|---|---|
| Engineering | **PASS WITH FINDINGS.** No critical defect. One high-severity latent defect (F-01, MT5 clock labelling) must be fixed before XM output can support G04. |
| Operational readiness | **Owner pilots: READY**, but only as clock and extent discovery runs. **Full 83-month XM acquisition: NOT READY** until F-01 and F-02 are fixed. Broker connectivity: **NOT VERIFIED.** |
| Historical qualification | **NOT QUALIFIED.** 0 broker files, 0 bytes and 0 observations. G01–G10 are NOT VERIFIED for XM and Dukascopy. Inherited HistData failures remain. |
| Phase 04 authorization | **NO-GO.** 0 of 10 mandatory gates are independently satisfied. |

## 1. Identity, ancestry, CI and protected references

| Check | Result |
|---|---|
| Branch head | `6580f4f…` matches the stated candidate. Parent is the base. There is 1 commit from base to candidate. |
| Diff scope | 22 files, all additions. `git diff --check` is clean. No `.csv`/data files. The only account-like value is the fixture login `987654321`. |
| Protected paths vs runtime baseline `6410c619` | `xauusd web tests configs requirements*.txt` are identical. |
| Protected ref snapshot (35 refs) | 34 refs are unchanged, including **R5.1 `5acf8ec`**, R5 capture isolation `4bd6979` and R5 delta QA `8dcc632`. None of these is in the candidate's ancestry, and none is touched. `main` moved from `d12e5e8` to `5540646` (the PR #7 merge). That commit's tree is identical to `f8198a9`, which is already in the candidate's ancestry, so there is no drift. |
| Hosted CI on the exact SHA | [Run 47267486432](https://github.com/2013tib-droid/Xauusd/actions/runs/47267486432): push, `head_sha` = candidate, `regression` succeeded and `jforex-compile` succeeded (vendor API JAR pinned by SHA-256). Base [run 47142026034](https://github.com/2013tib-droid/Xauusd/actions/runs/47142026034) also succeeded on `7760a1c`. |
| Local reproduction (CPython 3.12.3) | `test_phase_02b_sq.sh` passed: 161 tests, JS/Python parity on 9 cases and 487 fills, byte-identical fixture regeneration, Pages build, dataset guard. The historical suites passed 70 tests. All 9 `phase_02b_hdr2` checksums verify, and so do the `alt2q`, `ev_r2` and `hdr` checksums. |

## 2. Exporter inspection

**MT5 (`scripts/mt5_history_export.py`).** It only reads from the broker. The SDK surface is limited to `initialize, terminal_info, account_info, symbols_get, symbol_info, version, copy_ticks_range, copy_rates_range, last_error, shutdown`. There is no `order_*`, no `symbol_select` and no login parameter. Ownership is half-open `[start, end)`, so the inclusive-end row goes to the next chunk (confirmed by probe P4). Native order and ties are preserved in the raw files. The validator sorts stably by `(epoch, source_row)` and counts regressions (P9). Chunks are contiguous, do not overlap and never cross a UTC month (P6, full plan). Resume is guarded by plan and identity equality, checkpoint window checks and raw size plus SHA-256. A lock excludes concurrent writers (P7). Raw output inside a Git work tree is refused.

**JForex (`scripts/JForexHistoryExport.java`).** It reads only (`getHistory().getTicks`; no `getEngine`). It requests `getTicks(from, to-1)` hourly, filters to `[from, to)`, writes an atomic CSV and then a receipt, and verifies receipts on resume. The vendor API is not reachable here. QA compiled the strategy against a minimal API stub and drove it with a fake history (`probes/jforex_stub/run.sh`). An injected `JFException` followed by a resume produced output **byte-identical** to a clean run. A changed request and a tampered CSV both stop the run. An empty hour is retried on resume.

**Validator (`scripts/validate_broker_history.py`).** It re-hashes raw files and checks counts and extents. It flags crossed or invalid quotes, regressions and M1 OHLC conflicts. Bars are labelled with `available_at` = bucket close, and it never writes an accepted export. Tamper and missing-checkpoint cases fail closed (P8).

## 3. Adversarial probes (`reports/phase_02b_hdr2_iqa/probes/`)

| Probe | Result |
|---|---|
| P1 chunk-width invariance (7/60/180 min, ties, out-of-order ticks, gaps) | M1/M5/M15 bytes identical |
| P2 prefix invariance (13 cutoffs including unaligned 14/16/29/31/97/119 min, 2 seeds) | Pass. No bar with `available_at` > cutoff |
| P3 fault injection at every `os.replace`/`atomic_json`, then resume | Pass. Summary and raw hashes equal a clean run, and no `.part` residue remains |
| P4 half-open boundaries through the real `save_rows` | Pass |
| P5 / P5a clock offset (+3h) | **Not detected.** See F-01 and F-02 |
| P6 full-plan shape | 10,104 windows, 20,208 jobs, contiguous. About 25% of windows are fully in weekend closure (F-06) |
| P7 resume guards and lock | Changed plan, identity or window is refused. A concurrent writer is blocked |
| P8 validator tamper | Count mismatch is rejected. A missing checkpoint gives `unattempted_chunks` and the check fails |
| P9 same-millisecond tie order | Source order is kept within ties |

Reproduce from the repository root:

```bash
PYTHONPATH=. python -m pytest -q -s reports/phase_02b_hdr2_iqa/probes/test_qa_probes.py
bash reports/phase_02b_hdr2_iqa/probes/jforex_stub/run.sh
```

## 4. Finding matrix

The full evidence is in [`findings.json`](phase_02b_hdr2_iqa/findings.json).

| ID | Sev. | Finding | Evidence |
|---|---|---|---|
| F-01 | **HIGH** | MT5 `time_msc`/`time` values are written as `timestamp_utc` with no clock mapping. This repository's own `docs/DATA.md` and `docs/BRIEFING.md` say MT5 times are broker server time (UTC+2/+3 with DST). If the SDK returns server-clock epochs, every XM label, probe window, month boundary and cross-broker comparison shifts by 2–3h. The validator's UTC check is only self-consistency, so it would not catch this. | `mt5_history_export.py:138-142`; `validate_broker_history.py:105-107`; P5a passes shifted data with `diagnostic_checks_ok=true` |
| F-02 | MEDIUM | Out-of-window rows are dropped silently with no limit, and the status stays `OBSERVED`. | P5: 704 of 1,328 rows (53%) dropped, still OBSERVED and the check still passes |
| F-03 | MEDIUM | The first non-empty MT5 response is frozen as final. There is no second read or sync-stability check, and resume never re-requests it. | `mt5_history_export.py:363-366`; NOT VERIFIED on a terminal |
| F-04 | MEDIUM | The JForex capture is not tied to the account environment, client build or API version, so resume would accept a different session. | `JForexHistoryExport.java:85-95` |
| F-05 | LOW | JForex drops out-of-window ticks with no counter, and API failures are logged to the console only. | stub run `oob`; `:69-72,123` |
| F-06 | LOW | Empty and no-history chunks are retried with a fresh worker on every run and every resume, and exit code 2 is guaranteed on the full target. | P6 |
| F-07 | LOW | The `GOLD` fallback accepts any USD symbol containing "gold" without a spot or expiry check. | `:108-113` |
| F-08 | INFO | JForex raw bytes depend on the JRE's `Double.toString` (for example `1.2E-4`), so hashes reproduce only on the same client JRE. | stub output |
| F-09 | INFO | Actions are pinned by tag, CI uses Node 22 while the evidence records Node 24, and the workflow triggers on push only. | workflow |
| F-10 | INFO | Windows-only paths (msvcrt lock, the real MetaTrader5 package, the JForex desktop runtime) were not run by CI or by this QA. | — |

The candidate's evidence is internally consistent and honest. `acquisition_attempts.json`, `dataset_fingerprints.json` and `coverage_probes.json` record 0 broker bytes and `NOT RUN`. `qualification_gates.json` has `phase_04_authorized=false` and `independent_qa=PENDING`, and leaves no provider gate above NOT VERIFIED for XM or Dukascopy. I found nothing synthetic presented as broker evidence.

## 5. Gates G01–G10 (independent status)

The full status is in [`gate_status.json`](phase_02b_hdr2_iqa/gate_status.json).

| Gate | XM | Dukascopy | QA note |
|---|---|---|---|
| G01 Provenance and instrument | NOT VERIFIED | NOT VERIFIED | MT5 has an identity binding. JForex has none (F-04), and the spot/expiry check is weak (F-07). |
| G02 Rights | NOT VERIFIED | NOT VERIFIED | No grant. |
| G03 Complete target | NOT VERIFIED | NOT VERIFIED | 0 bytes. Sync completeness is uncontrolled (F-03). |
| G04 UTC and unambiguous records | NOT VERIFIED | NOT VERIFIED | **F-01 blocks XM G04 even once data exists.** |
| G05 Structure and conflicts | NOT VERIFIED | NOT VERIFIED | Detection logic passes on synthetic data. |
| G06 Calendar and missingness | NOT VERIFIED | NOT VERIFIED | No dated calendar. Missing ratio is null. |
| G07 Independent comparison | NOT VERIFIED | NOT VERIFIED | No second window. Would be misaligned if F-01 holds. |
| G08 Deterministic, no lookahead | NOT VERIFIED | NOT VERIFIED | Synthetic P1/P2 pass. Calendar and gaps are open. |
| G09 Execution realism | NOT VERIFIED | NOT VERIFIED | No account or product evidence. |
| G10 Manifest and replay | NOT VERIFIED | NOT VERIFIED | Checksums and fault-injection resume pass on synthetic data. No accepted export. |

HistData keeps its inherited **FAILED** on G03, G04 and G05. QA verified those checksums but did not re-derive the results. Overall: **NO QUALIFIED PROVIDER.**

## 6. Minimal corrective actions (proposed HDR2-R1 delta; not applied here)

1. **F-01:** Stop asserting UTC for MT5. Write the raw epoch as `source_epoch_ms` and record `clock_basis: UNVERIFIED`. At preflight, add a read-only offset estimate: `symbol_info_tick(symbol).time_msc` against host UTC during an active session, added to the SDK allowlist test. Require an owner-supplied, evidence-backed IANA zone or offset table in the plan before the validator emits UTC-labelled derived bars. Otherwise label derived bars `SERVER_CLOCK_UNVERIFIED` and fail `diagnostic_checks_ok`. Capture windows should then be widened by the maximum offset and assigned after conversion.
2. **F-02:** Tolerate only rows exactly at the inclusive upper bound. Treat any other excluded row as a non-success status (`UNEXPECTED_OUT_OF_WINDOW_ROWS`), and add excluded counts to the validator's serious list.
3. **F-03:** Mark a chunk OBSERVED only after two consecutive reads return the same count and SHA-256, or record `stable_reads` and let the validator require it.
4. **F-04 and F-05:** Write a JForex session manifest (client build, API version, DEMO/LIVE, UTC display; no account ID) and bind it on resume. Persist per-chunk error and excluded counts in the receipt or a status file.
5. **F-06:** Recheck an empty chunk at most once per run, and return a distinct exit code when the only non-success status is "unclassified empty".

Each fix needs a synthetic regression test. None of them touches `xauusd/`, `web/`, strategies or Phase 05C code, so parity fixtures are unaffected.

## 7. Owner action list

1. Decide whether to commission HDR2-R1 (F-01 and F-02 at minimum) **before** the full XM acquisition. The 1h XM pilot may run now as a clock-discovery exercise only.
2. On the authorised XM terminal: run preflight, the pilot and the probes. Record the server clock against an independent UTC reference at summer and winter anchors, `Max bars in chart`, and the exact symbol specification and expiry. Keep the outputs private.
3. In the JForex desktop client: run the same-window pilot, and record the client build, API version, DEMO/LIVE and the console log.
4. Get written rights for acquisition, storage and internal research from each broker (G02), plus dated session and holiday calendars (G06).
5. Send the HistData inquiry (not yet sent according to `acquisition_attempts.json`).
6. Return redacted summaries, hashes and clock evidence for a QA delta review. Phase 04 stays **NO-GO** until G01–G10 are all independently satisfied on full-period evidence.

## Limits of this review

QA had no authorised XM terminal, no JForex desktop session and no raw broker data, so every broker-dependent check is **NOT VERIFIED**. The JForex runtime was exercised against a QA-written stub, not the vendor API. The vendor-API compile was verified only through hosted CI.
