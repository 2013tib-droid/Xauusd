# Phase 05A Realtime v2 — Latency Evidence (Independent QA)

> **Ringkasan (ID).** Dokumen ini memisahkan dua jenis bukti. **Bukti deterministik** (logika batas waktu, dihitung dari timestamp event sintetis) lolos: matriks 76/162 direproduksi oleh oracle independen, diagonal deadline diuji sampai 1 µs, dan API tidak pernah menampilkan `ELIGIBLE` pada atau sesudah deadline. **Bukti empiris** (waktu proses di mesin ini) hanya berlaku untuk kontainer Linux: append jurnal ~0,6–0,7 ms p50 dan ≤2 ms p99, tetapi pemulihan restart ~6 detik — lebih lama dari jendela entry 5 detik. Tidak ada pengukuran Windows/MT5. Angka empiris di sini bukan jaminan latensi produksi.

Audited candidate: `16fe479b3c2d280f906d64a4cee2e32996ab92f6` (`codex/phase-05a-latency-v2`). Synthetic fixtures only. No broker, no MT5 terminal, no historical execution.

## 1. What "latency" means in v2 (source-verified)

| Quantity | Clock used | Where | Enforced how |
|---|---|---|---|
| Candle close | UTC grid (`grid_floor`) | `candles.py`, `execution_v2._publish` | Half-open `[opens_at, closes_at)` |
| Publication delay | `available_at − closes_at`, both from adapter-stamped `received_at` of the sealing heartbeat | `execution_v2.py:216-220` | `> 5 s` → `CANDLE_PUBLICATION_DELAY`; `now ≥ close+5 s` → `ENTRY_DEADLINE_ELAPSED` |
| Entry deadline | `closes_at + 5 s`, exclusive, on `received_at` | `execution_v2.py:215,142` | `_check_entry_clocks` runs before every event |
| Transport delay | `received_at − market_at` | `execution_v2.py:283` | `> 5 s` → fault (inclusive at exactly 5 s) |
| Actionability | **API server wall clock** at read time | `api_v2.eligibility` lines 117-124 | `now ≥ expires_at` → `EXPIRED`; `now < published_at` → `OBSERVATION_CLOCK_BEHIND` |
| Processing / commit time | **not observed** | — | No wall-clock or monotonic input exists in the writer (finding RT2-IQA-01) |

Consequence: every deadline in the writer is an *event-time* deadline. Whether an entry is shown as actionable is decided at *read time* against the server wall clock. The independent suite verifies both halves. Neither half measures how long the writer took.

## 2. Deterministic timing results (safety)

All results below are exact and reproducible; they do not depend on host speed.

### 2.1 Reported matrix (Track A)

Independent oracle (`oracle()` in `tests/test_iqa_realtime_v2.py`), derived from the spec text rather than from the implementer's tests:

```
eligible ⇔ pub < 5 s  ∧  pub + transport < 5 s  ∧  transport ≤ 5 s
```

| Check | Result |
|---|---|
| Oracle count on the implementer's 9×9 delay grid × {BUY M5, SELL M15} | **76/162**, equal to the reported figure |
| Implementation vs oracle, every one of the 162 cells, reason code and plan presence | **162/162 agree** |
| 9 extra diagonal cells absent from the reported grid (e.g. 2.5 s + 2.499999 s, 3 µs + 4.999996 s) × 2 setups | **18/18 agree** |
| Entry deadline = `candle_closed_at + 5 000 000 µs` for every published row | holds |

The 76/162 figure is arithmetically correct, but it is only a property of the grid chosen. By itself it does not show correctness. What does is the cell-by-cell agreement on reason codes, plus the extra diagonal cells.

### 2.2 Boundary cases (exact, immediately before, immediately after)

| Boundary | −1 µs | exact | +1 µs |
|---|---|---|---|
| Quote `received_at` vs entry deadline | ELIGIBLE (API `remaining_entry_window_us = 1`) | `ENTRY_QUOTE_MISSING` | `ENTRY_QUOTE_MISSING` |
| Event `received_at` vs `expires_at` (after validation) | still valid | `ENTRY_WINDOW_EXPIRED` | — |
| API observation clock vs `expires_at` | `ELIGIBLE` | `EXPIRED` | `EXPIRED` (also +1 h) |
| API observation clock vs `published_at` | `INVALIDATED / OBSERVATION_CLOCK_BEHIND` | not behind | — |
| Transport delay 5 s | — | accepted (inclusive) | `QUOTE_TRANSPORT_DELAY` fault |
| Arrival clock (equal vs earlier) | `ARRIVAL_CLOCK_REGRESSION` fault | accepted | — |
| Market time vs receipt (`market_at > received_at`) | accepted at equality | — | `ValueError` at construction |

### 2.3 "Computation began before the deadline" (Track C)

`test_api_observation_clock_decides_actionability` commits a quote whose `received_at` is `deadline − 1 µs`. The writer validates it: the journal records `ENTRY_VALIDATED` and a candidate plan. The API then reports:

- at `deadline − 1 µs`: `ELIGIBLE`, 1 µs remaining.
- at `deadline`, `deadline + 1 µs`, `deadline + 1 h`: `EXPIRED`, no executable reference, 0 remaining.

`test_concurrent_readers_never_see_actionable_after_deadline` runs 4 reader threads × 25 requests with the observation clock at the deadline, while a writer appends 40 post-publication quotes. Results: 0 errors, 0 `ELIGIBLE`/`PENDING`.

**Verdict:** an entry cannot be *displayed* as actionable after the deadline, however late the writer committed it. The writer itself, though, will still validate and record an entry whose processing finished after the deadline, provided the adapter stamped `received_at` before it. See RT2-IQA-01.

## 3. Empirical measurements (this host only)

Host: Linux 6.18 x86_64 container, 4 vCPU, Python 3.12.3, SQLite 3.45.1 (CI used Python 3.12.14). WAL with `synchronous=FULL`, single writer, local overlay disk. Warm state: about 23.75k/23.85k fixture events. Raw data: [`phase_05a_v2_iqa/evidence/latency-measurements.json`](phase_05a_v2_iqa/evidence/latency-measurements.json).

| Operation (ms) | Case | n | p50 | p95 | p99 | max |
|---|---|---:|---:|---:|---:|---:|
| `ProcessorV2.apply` publication heartbeat (in-memory) | BUY M5 | 40 | 0.775 | 0.927 | 1.565 | 1.565 |
|  | SELL M15 | 40 | 1.235 | 1.832 | 1.903 | 1.903 |
| `ProcessorV2.apply` entry quote (in-memory) | BUY M5 | 40 | 0.421 | 0.514 | 0.519 | 0.519 |
|  | SELL M15 | 40 | 0.339 | 0.481 | 0.541 | 0.541 |
| `Journal.append` publication heartbeat (durable, single) | BUY M5 / SELL M15 | 1 / 1 | 3.006 / 8.977 | — | — | — |
| `Journal.append` quote (durable) | BUY M5 | 2000 | 0.656 | 1.111 | 1.992 | 24.403 |
|  | SELL M15 | 2000 | 0.579 | 0.808 | 1.058 | 23.179 |
| `GET /api/v2/signals/latest` (in-process TestClient) | BUY M5 | 300 | 3.220 | 4.221 | 5.039 | 56.126 |
|  | SELL M15 | 300 | 4.228 | 5.275 | 5.672 | 6.314 |
| Writer restart recovery (full replay, ~25.8k events) | BUY M5 | 3 | 5 973 | — | — | 5 974 |
|  | SELL M15 | 3 | 6 053 | — | — | 6 510 |

Interpretation:

- **Steady state.** Service time is 3–4 orders of magnitude below the 5 s window. A backlog of about 2 500 queued quotes at the observed p99 would be needed to use up 5 s. That backlog is not reachable with the mock feed rate (4 quotes/min).
- **Tail.** Single-sample spikes of 23–56 ms (fsync and GC) were observed. They do not threaten a 5 s window, but they show that p99 is not a bound.
- **Restart (RT2-IQA-04).** Recovery replays the whole journal under the writer lock. On this host that takes about 6 s for about 25.8k events, which is longer than the 5 s entry window, and the time grows linearly with journal length. A writer restart therefore always forfeits any in-flight entry, which is fail-closed. Under SQLite WAL semantics (not separately tested), readers keep serving the last committed checkpoint during recovery, and the read-time wall clock bounds how long it can stay actionable.
- **Not measured.** Native Windows scheduling, MT5 `symbol_info_tick` polling cadence and jitter, IPC between collector and writer (none exists for v2), NTP behaviour, antivirus or disk filter-driver latency, and a multi-hour run. CPU contention: the measurements ran while no other suite was active. The mutation run started only after they finished.

## 4. Reproduce

```sh
bash reports/phase_05a_v2_iqa/run_iqa.sh /tmp/iqa-work   # full run; timing step only:
cd <candidate checkout> && PYTHONTZPATH='' python <repo>/reports/phase_05a_v2_iqa/tools/measure_latency.py --out out.json
```

[Main report](PHASE_05A_REALTIME_V2_INDEPENDENT_QA.md) · [Safety gate review](PHASE_05A_REALTIME_V2_SAFETY_GATE_REVIEW.md) · [Handoff](PHASE_05A_REALTIME_V2_IQA_HANDOFF.md)
