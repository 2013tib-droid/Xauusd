# Phase 05A Realtime v2 — Independent QA Handoff

> **Ringkasan (ID).** Celah independensi F-04 untuk 05A v2 **ditutup** oleh audit ini. Disposisi berubah dari HOLD menjadi **PASS WITH LIMITATIONS** untuk rekayasa sintetis. Native Windows/MT5 **NOT VERIFIED**; sinyal actionable **BLOCKED**. Tiga temuan MEDIUM (jam proses writer, kontrol drift jam, checkpoint yang dipercaya API) harus diperbaiki sebelum v2 boleh menyentuh sumber non-sintetis. Tidak ada otorisasi pilot, demo, eksekusi historis, sinyal, order, merge, atau deployment.

## 1. Pins

| Role | SHA | Branch |
|---|---|---|
| **Audited realtime v2 candidate** | `16fe479b3c2d280f906d64a4cee2e32996ab92f6` | `codex/phase-05a-latency-v2` (tip) |
| v1 IQA parent | `ab2088d19e04b28b1681a8c781c6e58a0d9636ba` | `codex/phase-05a-iqa` |
| Original realtime candidate | `683fff5f110711e3f5650255bc272f48b9320c80` | `codex/phase-05a-realtime-infrastructure` |
| Research baseline (unchanged in candidate) | `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120` | — |
| Hosted CI | run `47029345555` / job `143990064811` — success; 195 v2 + 719 full | — |
| Downstream consumer (realtime tree byte-identical) | `69b45062ebb8b615b46f200c28a078e71b4e503c` | dashboard/collector reconciliation |
| Not containing candidate | `origin/main` `cc41001`, `db34963`, `7428e84` | — |
| QA branch | `claude/xauusd-phase-05a-realtime-qa-e48qp6` (based on `main` `cc41001`; reports and QA code only) | — |

## 2. Verdicts

| Decision | Verdict |
|---|---|
| Realtime v2 engineering correctness | **PASS WITH LIMITATIONS** (synthetic) |
| Synthetic latency verification | **PASS** deterministic / **INDICATIVE ONLY** empirical (Linux) |
| Clock and timestamp integrity | **PASS WITH LIMITATIONS** synthetic / **NOT VERIFIED** native |
| Fail-closed guarantees | **PASS WITH LIMITATIONS** (RT2-IQA-03) |
| Integration eligibility | **ELIGIBLE WITH LIMITATIONS** — synthetic dashboard only; no collector bridge; research re-freeze dependency |
| Native Windows/MT5 readiness | **NOT VERIFIED / BLOCKED** |
| Actionable signal readiness | **BLOCKED** |

## 3. Findings

| ID | Sev. | Summary | Blocks |
|---|---|---|---|
| RT2-IQA-01 | MEDIUM | Writer eligibility uses adapter `received_at` only; no processing or commit clock; `ENTRY_VALIDATED` can be recorded after the real deadline. Read-time API guard verified. | Native, actionable |
| RT2-IQA-02 | MEDIUM | "Drift" control is price drift; no clock offset or drift measurement, no monotonic clock; mixed-domain `market_at ≥ published_at` | Native; record correction |
| RT2-IQA-03 | MEDIUM | API serves tampered checkpoint entries as `ELIGIBLE` | Actionable |
| RT2-IQA-04 | LOW | Full-replay recovery about 6 s > 5 s window; O(N) | Native sizing |
| RT2-IQA-05 | LOW | Heartbeat watermark synthetic-only; no native/collector v2 ingest | Native integration |
| RT2-IQA-06 | INFO | Exact-price drift policy; 76/162 uninformative for real markets | Disclosure |
| RT2-IQA-07 | LOW | Implementer v2 suite kills 17/31 mutants; misses clock, watermark, reconnect and API read-time checks | Test coverage |

## 4. Evidence

| Item | Result |
|---|---|
| Independent suites | 291 passed, 1 strict xfail, 0 skipped ([log](phase_05a_v2_iqa/evidence/iqa-suite-pytest.log)) |
| Original-failure reproduction | 31 failed @ `683fff5` → 31 passed @ `16fe479` |
| v1 latency reproduction | 24/24 positive delays rejected; exact boundary accepted |
| 76/162 | Oracle and implementation agree in 162/162 cells, plus 18/18 extra diagonal cells |
| Mutation | Independent 30/31 killed (1 equivalent; initial 24/31); implementer v2 suite 17/31 on the same operators |
| Timing (Linux, empirical) | Quote append p50 0.58–0.66 ms, p99 1.06–1.99 ms, max 24 ms; API p99 5.0–5.7 ms; recovery 5.97–6.05 s p50 |

Files: [`phase_05a_v2_iqa/tests/`](phase_05a_v2_iqa/tests/), [`tools/`](phase_05a_v2_iqa/tools/), [`evidence/`](phase_05a_v2_iqa/evidence/), [`run_iqa.sh`](phase_05a_v2_iqa/run_iqa.sh).

## 5. Remaining blockers and minimum remediation scope

Engineering (Codex; separately authored delta IQA required):
1. RT2-IQA-01 — trusted processing timestamp at append; reject validation when commit time ≥ `expires_at`; persist processing latency.
2. RT2-IQA-03 — bind API eligibility to committed audit or a journal-bound checkpoint digest; return 503 or `INVALIDATED` on mismatch.
3. RT2-IQA-02 — correct "clock drift" wording in the master log now. Before any native v2 use, add a clock-sync gate (bounded offset vs a reference, monotonic step detection).
4. RT2-IQA-07 — port the independent boundary, clock and read-time cases into the implementer suite.
5. RT2-IQA-04/05 — bounded recovery (snapshot/compaction) and a native completeness watermark specification. These are prerequisites only for a native v2 path.

Dependencies (not v2 code):
- 03BC remediation and re-freeze → re-run the v2 freeze check, this suite and the 76/162 matrix on the new baseline.
- Collector DC-IQA-01 and R51-IQA-01/02/03 → no current impact. Any collector→v2 bridge must prove monotone `received_at`, a per-minute completeness watermark and fault propagation of the 150 ms recovery deadline and of acknowledgment failures, then re-run this suite.

Operational (owner): native Windows/MT5 timing and clock-sync evidence, a written owner authorization gate in code before any non-synthetic v2 source, separate demo and pilot authorization. Rulebook §8 (backtest → demo → live 0.25%) still applies. No strategy is qualified.

Do not repeat: the 76/162 matrix, the v1 reproduction and the fail-closed matrix on an unchanged realtime tree. Re-run only on a changed `xauusd/realtime/**` or `xauusd/research/**`.

## 6. MASTER LOG UPDATE (proposed; canonical log not modified)

```
### 6 December 2026 — Independent Phase 05A realtime v2 QA
Source: Claude independent QA. QA branch claude/xauusd-phase-05a-realtime-qa-e48qp6, evidence commit d4fbf911dd5fbe2d237b2c96b7c50f295c08eedd (branch head records this SHA).
- Candidate 16fe479b3c2d280f906d64a4cee2e32996ab92f6 (codex/phase-05a-latency-v2; parent ab2088d ← 683fff5 ← 4d0b52b). Not on main; realtime tree byte-identical in 69b4506. Hosted run 47029345555 success (195 v2, 719 full); local 719 passed.
- Realtime v2 engineering PASS WITH LIMITATIONS (synthetic); synthetic latency PASS deterministic / indicative empirical; clock integrity PASS WITH LIMITATIONS synthetic, NOT VERIFIED native; fail-closed PASS WITH LIMITATIONS; integration ELIGIBLE WITH LIMITATIONS (synthetic dashboard only); native Windows/MT5 NOT VERIFIED; actionable signals BLOCKED. F-04 independence gap closed for 05A v2. HOLD lifted for synthetic engineering only.
- Evidence: 291 independent tests passed + 1 strict xfail; 76/162 reproduced cell-by-cell (162/162 + 18/18 diagonal); original 31 failures reproduced at 683fff5 and corrected at 16fe479; v1 24/24 latency rejection reproduced; mutation: independent 30/31 (1 equivalent), implementer v2 suite 17/31. Linux timings: append p99 ≤ 2 ms, API p99 ≤ 5.7 ms, recovery ≈ 6 s.
- Correction: "fail-closed drift handling" for v2 = entry PRICE drift; no clock offset/drift control exists.
- MEDIUM RT2-IQA-01 writer has no processing clock; RT2-IQA-02 no clock-sync control; RT2-IQA-03 API trusts mutable checkpoint. LOW RT2-IQA-04 recovery 6 s > 5 s window; RT2-IQA-05 synthetic-only watermark. INFO RT2-IQA-06 exact-price policy. LOW RT2-IQA-07 implementer v2 suite misses 13 critical mutants.
- Dependencies: 03BC re-freeze requires v2 freeze/matrix re-run; collector findings have no current v2 path, any bridge needs verification.
- Reports: PHASE_05A_REALTIME_V2_INDEPENDENT_QA.md, _LATENCY_EVIDENCE.md, _SAFETY_GATE_REVIEW.md, _IQA_HANDOFF.md; evidence reports/phase_05a_v2_iqa/.
- No implementation change, merge, pilot, demo, historical execution, signals or trading authorization.
```

Phase register row 05A → "Engineering PASS; v2 IQA PASS WITH LIMITATIONS (synthetic) | RT2-IQA-01/02/03, native timing/clock, real feed and actionable signal gates".

[Main report](PHASE_05A_REALTIME_V2_INDEPENDENT_QA.md) · [Latency evidence](PHASE_05A_REALTIME_V2_LATENCY_EVIDENCE.md) · [Safety gate review](PHASE_05A_REALTIME_V2_SAFETY_GATE_REVIEW.md)
