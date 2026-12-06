# Phase 03B — Final Independent QA (strategy framework)

> **Ringkasan (ID).** Kerangka strategi 03B pada `e30c5b85` diaudit ulang secara independen dengan oracle dan fixture yang dibangun sendiri, bukan dengan tes implementer. Indikator, keselarasan H1, kausalitas, urutan event, sizing, validasi konfigurasi, dan perilaku fail-closed terbukti benar pada lingkup sintetis. Ditemukan satu cacat MEDIUM: setelah quote open terlambat, candle yang **jelas menembus SL** diabaikan dan posisi ditutup `DATA_GAP` di harga pasar — dalam reproduksi, trade yang seharusnya rugi USD 24,00 tercatat **untung USD 22,40**. Itu melanggar asumsi konservatif "SL yang kena". Verdict: **PASS WITH LIMITATIONS** untuk riset sintetis. Tidak ada klaim profitabilitas.

| Item | Value |
|---|---|
| Audited 03B implementation | `e30c5b858e33864d0147e0abd68bfdbbdf36a53d` (`codex/phase-03b-iqa`) |
| Superseded original | `cc58fcf5732d23196eb13f0b31852509fc5683ef` (not re-audited; FAIL per its own record) |
| Ancestry | `cc58fcf` → `e30c5b8` → `a7c1fc9` … `dfd230c` (03C) → merge `8cefe91` → `d8bccd5` (RC). Verified with `git merge-base --is-ancestor`. |
| Component equivalence | Every 03B path (`xauusd/research/*.py` excluding `phase03c/`, `configs/phase_03b.v1.json`, `schemas/phase_03b_signal.v1.schema.json`, 03B tests) is blob-identical at `e30c5b8`, `dfd230c` and `d8bccd5`. |
| Strategy config hash | `6779bd7d4fefd41ed345f353bce7e1ab512c00783c73e7515e2435714eac6ad2` (unchanged at all three pins) |
| Auditor | Separate Claude QA session. Not the implementer identity. The implementer suites were run only as a baseline and as a mutation comparator, never as the oracle. |
| Scope | Synthetic, in-memory only. No historical data, no broker, no optimisation, no holdout. |
| Evidence | Suite `scripts/phase03bc_iqa/`, evidence `reports/phase_03bc_iqa/` |

## 1. Method

1. Read every 03B module in full (`market`, `config`, `features`, `signals`, `strategies`, `risk`, `replay`, `calendar`, `synthetic*`).
2. Built an independent fixture generator (`iqa_gen.py`): a seeded one-minute path aggregated into M1/M5/M15 bid/ask bars, with open quotes. It does not use `xauusd.research.synthetic`.
3. Built independent oracles (`iqa_oracle.py`) written from the indicator definitions in array-at-once style: EMA, Wilder ATR/ADX, Bollinger, Donchian, contraction/expansion, H1 aggregation from complete hours, and a rational lot oracle using linear search.
4. Wrote adversarial tests (`test_iqa_03b_strategy.py`, 79 tests) and finding reproductions (`test_iqa_findings.py`).
5. Planted 30 material mutants across 03B/03C and compared the independent and implementer suites (see the research-validity review §5).

## 2. Results by assessment area

| Area | Independent evidence | Result |
|---|---|---|
| Signal generation | Every LTF indicator matches the oracle at every bar (worst abs error 1.4e-14) on two seeds × M5/M15. S01–S05 routing and arbitration reached through real signals on independent paths. | PASS |
| Indicator/feature calculations | As above. Bollinger uses population σ, Donchian uses strictly previous bars, contraction/expansion uses ATR strictly before the bar. | PASS |
| Warmup boundaries | `WARMUP_LTF` clears at exactly the bar where the oracle's slowest input becomes defined. A missing candle resets every window. | PASS |
| Closed-candle enforcement | Incomplete, published-before-close and >60 s stale candles yield `NO_TRADE` with reasons. A close published 30 s late is used for features but cannot enter (`ENTRY_BOUNDARY_MISSED`). | PASS (see INFO-03BC-09) |
| M5/M15 alignment | H1 values equal the complete-hour oracle at every bar. M5 and M15 engines on the same path give identical H1 EMA/ADX at each hour close. Mid-hour starts and mid-stream gaps never produce H1 from partial hours. | PASS |
| Timestamp and event ordering | Future-perturbation test (3 cuts × 2 timeframes, ±30 USD shocks after the cut): all signals and execution events up to the cut are byte-identical. Moving only the next open quote never changes the close decision. Duplicate, backward and off-grid events raise without mutating clock, signals, events or pending. | PASS |
| Late, stale, missing, duplicate quotes | Late entry quote → `STALE_ENTRY_QUOTE`, no fill. Duplicate/backward rejected. **Late open quote while a position is open → observed SL breach ignored (IQA-03BC-01).** | **FAIL → MEDIUM finding** |
| Pending-order lifecycle | Pending survives a rejected off-grid quote and an older quote published late at the signal instant, then fills on the next valid open. Late entry quote → `STALE_ENTRY_QUOTE`. | PASS |
| Entry/exit semantics, SL/TP | Ambiguous bar (touches both) exits at SL for long and short. Time stop at the exact 120-minute open. | PASS |
| Spread, slippage, costs | Known-answer P&L for STOP and TARGET with slippage {0, 0.05, 0.3} and commission {0, 3.5, 7}. STOP loss equals planned risk exactly. | PASS |
| Sizing, lot rounding, min lot | 3,000 random cases match the rational oracle. Planned loss never exceeds budget. Exact 0.02/0.01 boundary. §3.2: USD 1,000 at 0.25% with a USD 3 stop → `UNDERSIZED_OR_OVER_BUDGET` (no silent bump to 0.01). | PASS (see LOW IQA-03BC-06) |
| Invalid numeric input | NaN, ±inf, bool, zero/negative prices, ask < bid, inverted OHLC, non-finite ATR/equity → reject and reset. News `None`/`UNKNOWN` → `NEWS_UNAVAILABLE`; `BLOCKED` → `NEWS_BLACKOUT`. | PASS |
| Configuration validation | 24 single-field corruptions (types, NaN, ordering, lot multiples, priority, zone, session grid, delay, version) and unknown/missing keys all rejected. | PASS |
| Deterministic state transitions | Same stream gives identical trace after an unrelated replay. Signal snapshot is read-only. | PASS |

## 3. Findings

### IQA-03BC-01 — MEDIUM — Observed stop breach ignored after a late or missing open quote

| | |
|---|---|
| Affected SHA | `e30c5b85` (`xauusd/research/replay.py`, `Execution.on_quote`/`on_candle`). Same class in 03C M1 replay at `dfd230c5`/`d8bccd57`, reported in the 03C report. |
| Reproduction | `test_iqa_findings.py::test_03bc_01_legacy_observed_stop_breach_is_not_ignored` (strict xfail). Probe `scripts/phase03bc_iqa/probes/probe_03b_late_quote_stop.py`. |
| Scenario | Long at ask 2000.20, SL 1997.20, planned loss USD 24.00. The next open quote arrives 1 s late. The following M15 bar shows bid low 1990.00 (below SL) and closes 2003.00. |
| Expected | The bar proves the stop traded. The conservative rule in `CLAUDE.md` ("SL yang dianggap kena") requires a loss of at least the planned risk. |
| Observed | `on_candle` skips the bar because `last_open` does not match its open. The next on-time quote exits `DATA_GAP` at 2003.00. Balance 10,022.40 (profit USD 22.40) instead of ≤ 9,976.00. |
| Impact | Optimistic bias that grows exactly where real data is weakest (late or missing quotes, feed gaps). The frozen synthetic registries are unaffected because their fixtures have no late open quotes. Historical research would be biased upward. |
| Minimum remediation | When a carried position's uncovered interval has bar data that touches SL (or SL and TP), exit at SL minus slippage with a fallback flag. Otherwise exit at the worse of market and SL. Keep `DATA_GAP` only when no bar evidence exists. Add a known-answer test. Engine and JS parity are unaffected. |

### IQA-03BC-06 — LOW — Second sizing implementation diverges from `engine.size_position`

| | |
|---|---|
| Affected SHA | `e30c5b85` (`xauusd/research/risk.py`) versus `xauusd/engine.py:171` |
| Reproduction | `test_iqa_03b_strategy.py::test_research_sizing_diverges_from_engine_only_conservatively` |
| Expected | `CLAUDE.md`: "Satu sumber kebenaran untuk sizing. `engine.size_position` dipakai backtester dan briefing." |
| Observed | Research sizing uses exact rational floor. The engine uses `floor(x/step + 1e-9)`. At equity 799.9999998, 0.25%, USD 1 stop: research 0.01 lot, engine 0.02 lot with planned loss 2.00 > budget 1.9999999995. In 20,000 random cases every disagreement was the engine over budget, never research. |
| Impact | No research impact, because research is the conservative side. Governance only: two sizing rules can drift, and the rulebook-facing briefing uses the less strict one. |
| Minimum remediation | Record an owner-approved exception, or move the rational floor into `engine.size_position` (with fixture regeneration and JS parity) and call it from research. Do not loosen research sizing. |

### INFO-03BC-09 — INFO — Entry requires `available_at == closes_at` exactly

A close published even 1 s late cannot enter (`ENTRY_BOUNDARY_MISSED`), although `max_candle_delay_seconds = 60` keeps it valid for features. This is conservative and correct for synthetic data. A Phase 04 adapter must state how it assigns `available_at` to historical bars, otherwise either all signals are blocked or availability is fabricated.

## 4. Previous 03B remediation claims (IQA-01 … IQA-06)

| Claim at `e30c5b8` | Independent verification | Status |
|---|---|---|
| IQA-01 calendar-aware warmup | Not the focus (opt-in calendar). The missing-candle reset was verified independently. The calendar path is covered by implementer tests and was not contradicted. | Accepted, implementer evidence |
| IQA-02 immutable snapshot | `test_snapshot_is_read_only`. Mutant M27 killed. | Verified |
| IQA-03 ordering before mutation | Off-grid/duplicate/backward tests with full state snapshot | Verified |
| IQA-04 late quotes | Late entry quote not filled (verified). Late quote while in a position exposes IQA-03BC-01, which the original remediation did not consider. | Partially verified, new finding |
| IQA-05 decimal spread and rational lot | 3,000-case oracle plus exact boundary | Verified |
| IQA-06 numeric fail-closed | NaN/inf/bool/overflow tests | Verified |

## 5. Verdict

| Decision | Verdict |
|---|---|
| **Phase 03B engineering** (`e30c5b85`) | **PASS WITH LIMITATIONS.** Causality, alignment, ordering, sizing and validation pass independent oracles. IQA-03BC-01 (MEDIUM) must be fixed before any non-synthetic use. IQA-03BC-06 (LOW) needs a governance decision. |
| Historical strategy validation | BLOCKED |
| Profitability | NOT VERIFIED. No synthetic number in this audit is evidence of edge. |

Companion reports: [03C](PHASE_03C_FINAL_INDEPENDENT_QA.md) · [Research validity](PHASE_03BC_RESEARCH_VALIDITY_REVIEW.md) · [Handoff](PHASE_03BC_INDEPENDENT_QA_HANDOFF.md)
