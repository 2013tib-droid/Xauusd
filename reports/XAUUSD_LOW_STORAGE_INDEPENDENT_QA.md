# XAUUSD QuantLab — Phase 02B low-storage independent QA

Role: Independent Principal Data Infrastructure QA. Single targeted cycle. Synthetic, mock and local-Linux
evidence only: no broker connection, OAuth, Google Drive call, historical acquisition, pilot, optimization,
trading, implementation change, merge or deployment. The canonical master log was not modified.

Companion reports: [safety gate matrix](XAUUSD_LOW_STORAGE_SAFETY_GATE_MATRIX.md) ·
[native readiness handoff](XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md).

## 1. Pins and inputs

| Item | Value | Independently checked |
|---|---|---|
| Master log read | v1.12 at `fb149e132d4b4ce5c734bb17c2e16d59f42a27d5`; `main` has since advanced to v1.13 `c7192d7cf9fdc8d03042b5504e6a4560ccf853c8` (adds the unrelated targeted-final-remediation entry; low-storage entries unchanged) | yes (`git show`) |
| Candidate | `78d9498cd527903fae2960a1f0fdd8697a10701e`, branch `codex/phase-02b-low-storage-implementation` (still the remote head at audit time), parent `6ae1503fb12e6b8d9a99a03fcba987b028e9df31` | yes (`git ls-remote`) |
| Audited HDR2 R3 baseline | `3eb7bd9a3f6eb6c228287c0b916f04819af2755b` is an ancestor; 18 files / +1763 −5 vs baseline; protected paths (`scripts/windows`, `mt5_history_export.py`, `validate_broker_history.py`, `hdr2_evidence.py`, `probe_mt5_history.py`, `winprep_*`, `xauusd`, `tests`, `configs`, `data`) byte-identical | yes |
| Architecture | `81c4550fa7ec84e815691f0a61d4e8c43c6e3f22` (`docs/xauusd-low-storage-acquisition` head) | yes |
| Hosted CI | run `47709589374`, event push, attempt 1, `head_sha` = candidate, conclusion success. Ubuntu job `146271900925`: 135 passed + `JF-REJECT passed`. Windows job `146271901215`: 134 passed, 1 deselected (`test_replay_prefix_conflicts_and_utc`); **Java compile/probe step skipped on Windows** | yes (API + job logs; `evidence/hosted_ci_*`) |
| Local reproduction | Python 3.12, CI-pinned deps: same 135 tests pass; `check_exporter` passes | yes |
| Reports read | `XAUUSD_LOW_STORAGE_IMPLEMENTATION.md`, `XAUUSD_GOOGLE_DRIVE_ARCHIVE_VERIFICATION.md`, `XAUUSD_PARTITION_REPLAY_VERIFICATION.md`, `XAUUSD_LOW_STORAGE_IQA_HANDOFF.md` at the candidate | yes |

Scope was limited to the 18 changed files and their contract with unchanged HDR2 code. Previously closed HDR2,
research, realtime and collector findings were not reopened.

## 2. Method

Independent code was written for this cycle; none of the implementer's fixtures (`seal_day`, `MockDrive`,
`jforex_fixture`) is used.

- **Real exporter in stage `Bounded`.** The candidate never executes Java Bounded mode in any test or CI step
  (the unchanged `DesktopProbe` has no Bounded case; the Windows job skips Java). `BoundedHarness.java` drives the
  candidate `JForexHistoryExport` in stage Bounded with in-process API proxies, and every sealed day used by
  Tracks B–D comes from that exporter, so HDR2 receipt compatibility is tested end to end.
- **Independent Drive v3 double** (`iqa_drive.py`) with fault injection: crash before/after any call, lost
  response, timeout, partial byte acceptance, corrupt storage, corrupt reads, range lies, missing server checksum,
  search-index lag, permission widening, 401, quota, 429, unlimited quota.
- **Independent oracles**: CSV reader, M1/M5/M15 aggregator and gap counter written from raw lexemes, plus a
  monolithic `aggregate_day` run built from raw CSVs (not Parquet).
- **Real Linux volumes** (privileged container): 1–4 MiB tmpfs, a bind-mount alias of the same tmpfs, actual
  ENOSPC. These are local measurements, not Windows evidence.
- **Targeted mutation testing**: 42 mutants on safety controls (storage, Java, conversion, replay, Drive, archive),
  each applied to a private copy after a mandatory unmutated control run; run against the independent suite and,
  for comparison, the implementer's test file.

Reproduce (from a checkout of the candidate, with this QA branch at `$QA`):

```bash
LSIQA_CANDIDATE=$PWD python -m pytest -q -p no:cacheprovider $QA/scripts/low_storage_iqa
python $QA/scripts/low_storage_iqa/mutate.py . /tmp/mutation.json --jobs 4
LSIQA_CANDIDATE=$PWD python $QA/scripts/low_storage_iqa/measure.py /tmp/m 20000 /tmp/measure.json
```

The tmpfs/bind-mount tests skip when not root; the CLI test xfails under tzdata 2025.2 (LS-IQA-04).

## 3. Results

| Suite | Tests | Result |
|---|---:|---|
| Track A storage (`test_a_storage.py`) | 40 | 40 passed (incl. 3 real tmpfs/bind-mount, 12 Java Bounded) |
| Track B integrity (`test_b_integrity.py`) | 26 | 26 passed (incl. real ENOSPC) |
| Track C archive (`test_c_archive.py`) | 45 | 45 passed (incl. 5 crash sweeps, 981 s) |
| Track D replay (`test_d_replay.py`) | 23 | 23 passed with configured tzdata 2026.6; under CI pin 2025.2 the CLI test xfails (LS-IQA-04) |
| **Total** | **134** | **134 passed** (configured tzdata); 133 passed + 1 xfail under CI pins |

Crash sweeps: remote faults (`crash` before call, `crash-after`, lost response, timeout) at 109 stratified points
of the 1,818 calls in one 126-object publication — every call of the first object, all of the last 46 calls
(archive-manifest upload, readback and catalog), and a fixed stride of 53 in between — × 4 fault types; local
crash at **every one** of the 380 durable journal/manifest/catalog writes. In every case: no catalog before
restart; restart publishes; exactly one object per key; every pinned object hashes correctly on the server;
custody bytes unchanged; no `DELETE` request.

Mutation testing (`evidence/mutation.json`), 42 mutants after a passing unmutated control:

| Area | Mutants | Independent killed | Implementer's suite killed |
|---|---:|---:|---:|
| Python admission (S1–S7) | 7 | 7 | 5 |
| Java Bounded (J1–J5) | 5 | 5 | 0 |
| Conversion (P1–P5) | 5 | 5 | 0 |
| Replay (D1–D8) | 8 | 7 | 0 |
| Drive/archive (C1–C17) | 17 | 15 | 10 |
| **Total** | **42** | **39** | **15** |

Survivors are not test gaps: D7 is unreachable (ticks are bounded to the catalog days before the trailing
check); C16 is masked by `find`'s duplicate refusal and the post-upload uniqueness check; C17 is masked by the
post-transfer local digest re-check. Process note: the first mutation pass reported 42/42 because the control
run failed in copies without `.git`; the control was made mandatory, the test was corrected, and the honest
first-pass figure was 33/42. Six targeted tests were then added (P1, P5, D2, D3, D4, C13) and those six mutants
re-run killed.

Synthetic Linux measurement (`evidence/measure_*.json`; deterministic price pattern, **not** market data and
**not** native): 120,000 / 480,000 ticks per day → raw CSV 4.8 / 19.3 MB, Parquet ratio 0.276, conversion
peak RSS 148 / 186 MiB, replay peak RSS 142 / 186 MiB. Conversion memory grows sub-linearly, consistent with the
claimed 4,096-row streaming.

## 4. Findings (severity-ranked)

No CRITICAL or HIGH finding. No finding shows a path to a false verified publication, unverified Parquet,
corrupted replay, unauthorized deletion or a breached reserve under the Python day admission.

### LS-IQA-01 — MEDIUM — Backup independence is a self-declared label

`Archive._publish_locked` rejects only `failure_domain in {"", <primary folder id>, "google-drive"}`. `None`,
`"Google-Drive"`, `"google drive"`, another folder ID, or any other string is accepted, and a `restore` callable
that streams from **the same Drive client** then yields `backup_verified: true`
(`test_backup_independence_is_only_a_label`, 6/6 labels). The catalog records neither the domain nor the adapter.
The implementer's own acceptance test builds its "independent" backup from a copy of the primary mock's objects.
The restore digest check itself is sound (wrong/short/long/empty restores never mark backup; mutants C10, C14
killed).
*Impact:* the catalog flag can claim independent backup that does not exist — exactly the "multiple copies in one
Google account" case. No data is lost today because deletion is disabled.
*Disposition:* treat `backup_verified` as "restore digests matched" only; independence is an owner native gate
(N6). Targeted fix, if wanted: record the backup adapter identity/failure domain in the catalog and require an
owner attestation reference. *Re-verify:* invert `test_backup_independence_is_only_a_label`.

### LS-IQA-02 — LOW — Java per-hour storage re-check does not aggregate aliased volumes

`checkBounded` groups claims by `FileStore.equals`. On Linux a bind-mount alias of one volume compares unequal
(raw probe: `equals=false`, Python `st_dev` equal). With staging on a 4 MiB tmpfs and cache on its alias, the
Python `Admission` refuses the per-hour claim (3 + 2 MiB > 4 MiB) while the exporter admits all 24 hours
(`test_java_bounded_does_not_aggregate_bind_alias`). The day-start Python preflight (volume GUID on Windows)
still aggregates correctly, so exposure is limited to in-run free-space changes, bounded by day peak plus cache
budget (≤ 12 GB in the 9 + 3 GB scenario) against the 20 GB reserve. Windows `FileStore` semantics for mount-point
aliases are unverified. *Disposition:* native check N1.2; runbook forbids aliased layouts if any pair compares
unequal. No code change required for synthetic acceptance.

### LS-IQA-03 — LOW — Duplicate prevention depends on the local journal and search consistency

If the journal is lost after a crash in which the server already created an object, and Drive search has not yet
indexed it, the restart allocates a new ID, uploads a second copy under the same archive key and publishes
(`test_journal_loss_with_search_lag_creates_duplicate`). The published catalog stays correct (it pins and has
read back the verified ID); the next run fails closed with `duplicate`. Not reachable with an intact journal:
the 109-point × 4-fault remote sweep and the exhaustive 380-point local write sweep restart with zero duplicates.
*Disposition:* operating rule (never delete/edit the journal), native lag measurement N5.4.

### LS-IQA-04 — LOW — Replay CLI entry point unexercised; refuses under the workflow's tzdata pin

The workflow installs `tzdata==2025.2`; `configs/historical_data.yaml` requires `2026.6`, and
`config.load` refuses. `python -m scripts.replay_historical_pilot --partition-catalog …` therefore cannot run under
the CI pins, and no candidate test calls it. With tzdata 2026.6 the independent end-to-end CLI test passes (bar
counts equal the oracle; wrong digest and mixed-mode invocation refused). Fail-closed; evidence gap only.
*Re-verify:* CI pin aligned with the config, or a CLI test in the candidate workflow.

### LS-IQA-05 — LOW — No candidate coverage of the Java Bounded stage

See §2. All 12 Java Bounded tests here match the implementation report, but the candidate's own
evidence for them is compile-only; the implementer's suite plus `check_exporter` killed 0 of 5 Java mutants. *Disposition:* adopt
`BoundedHarness` (or equivalent) into the candidate workflow on the next engineering touch; no re-audit needed.

### Informational

- **LS-IQA-06** — Vendor cache growth inside one indivisible `getTicks` is detected only after the call:
  reproduced overshoot 200,000 B used vs 150,000 B budget (one call's growth). As documented; native N2.
- **LS-IQA-07** — A dense hour above `hour_bytes` is refused deterministically and each retry archives another
  partial (≤ `hour_bytes`) into `interrupted/`, consuming staging. The day then needs a new run and approval with
  a larger `hour_bytes`. Size from native N3.
- **LS-IQA-08** — Conversion accepts an unsorted vendor hour and a crossed quote; replay refuses the whole
  window (`Unordered…`, `Quarantined quote`). Fail-closed, but one anomalous tick blocks an entire replay; the
  legacy validator counts such ticks diagnostically. Needs a disposition policy before pilot.
- **LS-IQA-09** — An `about.storageQuota` without `limit` (unlimited plans) raises `KeyError`; fail-closed,
  unclear message.
- **LS-IQA-10** — Windows path-separator limitation (see §5): confined to the unchanged legacy validator, fails
  closed, does not affect the new workflow.
- **LS-IQA-11** — The local `*.published.json` catalog is not itself hashed or signed; its integrity rests on
  private local storage. Nothing in the candidate consumes it automatically; the replay uses a separately supplied
  catalog digest.

## 5. Windows fingerprint path-separator investigation

`validate_broker_history.py:416` writes `fingerprints = {str(path.relative_to(out)): …}` — on Windows
`derived\m5.csv` — while the `--reference` reader looks up the literal `derived/m5.csv`. Re-creating a
Windows-keyed reference summary on Linux makes the prefix/cross-revision comparison raise
`Reference fingerprint mismatch` (`test_legacy_reference_with_windows_keys_fails_closed`); the POSIX-keyed run
passes. So on Windows the legacy comparison **refuses**, it does not mis-compare.

The new workflow does not reach that code: no `scripts/low_storage` module imports `validate_broker_history` or
renders `str(relative_to)`/`os.sep`; custody paths use `as_posix()`; hour entries are bare file names;
`replay_historical_pilot --partition-catalog` returns before any legacy manifest/reference logic and refuses
`--baseline-root` in the same invocation; every manifest produced in Tracks B–D is separator-neutral.
**Conclusion:** the limitation does not affect acquisition, conversion, archive or partition replay. It does mean
the legacy prefix/cross-revision diagnostic cannot be produced on a Windows host; run it on Linux, or fix the
audited validator in a separately reviewed change. Not dismissed on the grounds that the validator is unchanged.

## 6. Accepted claims and reported-vs-verified

Independently confirmed: per-volume admission with the 20 GB decimal reserve and the 50/75/100 GB → 18/43/68 GB
table (configured fixture), refusal on unmeasurable storage, budget enforcement incl. existing usage, real-volume
refusal and ENOSPC restart (Linux), legacy 250 GiB gate untouched, receipt/seal/commitment validation, exact
Parquet parity, interrupted-conversion recovery, readback-before-publication, resumable upload/download,
identity/permission/version checks, quota/authorization refusal, deletion disabled, partition = monolithic replay.

Not established by any evidence in this cycle (remain native gates): Windows GUID identity, Java `FileStore`
semantics on Windows, JForex cache placement/limits, peak memory/disk of the densest real hour, real OAuth and
`drive.file` permission visibility, real resumable/quota/search behaviour, independent backup and restore,
provider rights, historical depth/UTC/calendar/completeness.

## 7. Verdicts

| Area | Verdict |
|---|---|
| Synthetic engineering | **PASS WITH LIMITATIONS** |
| Storage safety | **PASS WITH LIMITATIONS** — synthetic + local Linux measured; LS-IQA-02 native check |
| Archive integrity | **PASS WITH LIMITATIONS** — mock only; backup independence NOT ENFORCED (LS-IQA-01) |
| Partition replay | **PASS WITH LIMITATIONS** — synthetic; CLI under CI pins LS-IQA-04 |
| Windows readiness | **NO-GO** — no native evidence |
| Google Drive native readiness | **NO-GO** — no OAuth, no real transfers |
| Historical pilot readiness | **NO-GO** |
| Provider qualification | **BLOCKED** |

No merge, deployment, OAuth, acquisition, pilot or Phase 04 authorization is implied.

## 8. Recommended targeted re-verification (only for confirmed items)

1. LS-IQA-01: if the catalog is changed to bind backup identity, re-run `test_backup_independence_is_only_a_label`
   (expected to invert) and `test_failed_or_wrong_restore_never_marks_backup`.
2. LS-IQA-04: confirm the workflow tzdata pin matches the config and `test_cli_partition_diagnostic_end_to_end`
   passes without xfail.
3. LS-IQA-05: confirm the adopted Java Bounded harness runs in hosted CI.
4. LS-IQA-02/03: native evidence only (N1.2, N5.4); no code re-audit.

## 9. MASTER LOG UPDATE

Proposed append for the canonical log (apply on top of current `main` v1.13; this QA did not edit the log):

```
Version: 1.14 | Updated: 7 December 2026

### 7 December 2026 — Phase 02B low-storage independent QA
Source: Claude independent QA, branch claude/xauusd-low-storage-qa-y278uh, reports/evidence/tests at 2587fa9c937f07f5259344507749733b59505c87. Audited candidate 78d9498cd527903fae2960a1f0fdd8697a10701e (parent 6ae1503f), baseline HDR2 R3 3eb7bd9a, architecture 81c4550f; hosted run 47709589374 verified via API/logs: exact SHA, Linux 135 passed + JF-REJECT, Windows 134 passed/1 deselected, Java step skipped on Windows. Local reproduction 135 passed.
- Independent suite (real exporter in stage Bounded via new harness, independent Drive double, independent oracles, real tmpfs/bind-mount/ENOSPC): 134 tests pass (133 + 1 xfail under CI tzdata pin). Mutation 39/42 killed independent vs 15/42 implementer suite, after passing control; 3 survivors masked/unreachable.
- Storage: 50/75/100 GB → 18/43/68 GB reproduced (configured); per-volume aggregation, fail-closed measurement, budgets, real-volume refusal and ENOSPC restart verified; legacy 250 GiB gate byte-identical. LS-IQA-02 LOW: Java FileStore re-check does not aggregate bind-mount alias (Python does); native N1.2.
- Integrity: exporter receipts accepted; exact CSV→Parquet lexeme/order/multiplicity/ms parity; 9/9 custody tamper refusals; UTC boundaries, duplicate day, interrupted conversion verified.
- Archive (mock only): readback before publication, 109-point × 4-fault remote sweep and local write sweep restart exact with no duplicates; identity/permission/version/quota/auth refusals; deletion disabled. LS-IQA-01 MEDIUM: backup independence is a label; same-account restore accepted as backup_verified. LS-IQA-03 LOW: journal loss + search lag publishes beside a duplicate; later runs refuse.
- Replay: partitioned = independent oracle = monolithic over 3 days incl. midnight, duplicates, gaps; partition errors refused. LS-IQA-04 LOW: replay CLI refuses under CI tzdata 2025.2 vs config 2026.6 (passes under 2026.6). LS-IQA-05 LOW: no candidate coverage of Java Bounded stage. Windows separator limitation confined to legacy validate_broker_history --reference, fails closed, not used by new workflow.
- Verdicts: synthetic engineering, storage safety, archive integrity, partition replay PASS WITH LIMITATIONS; Windows readiness NO-GO; Google Drive native NO-GO; historical pilot NO-GO; provider BLOCKED; independent backup NOT ESTABLISHED.
- Next: owner native checks N1–N7 in XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md under separate authorization; optional targeted fixes LS-IQA-01/04/05 with targeted re-verification only.
- Reports: XAUUSD_LOW_STORAGE_INDEPENDENT_QA.md, XAUUSD_LOW_STORAGE_SAFETY_GATE_MATRIX.md, XAUUSD_LOW_STORAGE_NATIVE_HANDOFF.md; evidence reports/xauusd_low_storage_iqa/evidence/, tests scripts/low_storage_iqa/.

Phase register 02B: "HDR2 R3 engineering PASS WITH LIMITATIONS; low-storage independent QA PASS WITH LIMITATIONS (synthetic/mock/Linux)" | remaining gate: "Native N1–N7 (Windows identity/cache/peak, Drive OAuth/transfers, independent backup), rights, pilot/provider/calendar qualification".
Next action 2: replace "independent delta QA pending" for low-storage with "independent QA PASS WITH LIMITATIONS; LS-IQA-01 MEDIUM open; native handoff published".
Change log: | 1.14 | 2026-12-07 | Low-storage independent QA PASS WITH LIMITATIONS; backup independence not enforced; native/Drive/pilot gates remain NO-GO. |
```
