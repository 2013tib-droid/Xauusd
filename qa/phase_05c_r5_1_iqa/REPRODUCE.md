# Reproducing the Phase 05C-R5.1 independent quality audit

All commands run from the repository root with the candidate checked out.
Journals are written to pytest temporary directories outside Git. Nothing connects to
a broker, MT5 terminal or time service.

```bash
git checkout 5acf8ec6f47be7bd2522b0229818bbb1b7194871      # or this audit branch
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements-data.txt -r requirements-realtime.txt jsonschema==4.26.0 httpx==0.28.1
npm ci --prefix web/quantlab && npm run build --prefix web/quantlab   # API tests need dist/

# 1. Full regression (expected: 895 collected, 890 passed, 5 skipped)
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py

# 2. Independent audit suite (expected: 69 passed on Linux)
python -m pytest -q qa/phase_05c_r5_1_iqa/

# 3. Original R5 probes (expected on R5.1: 17 passed, exactly the two
#    test_publication_after_watchdog_expires variants fail)
mkdir -p /tmp/r4 && git archive 1e0516822102aa7d7aa4e8b513e2d4110bfe97be | tar -x -C /tmp/r4
IQA_R4_CHECKOUT=/tmp/r4 PYTHONPATH=tests/realtime python -m pytest -q qa/phase_05c_r5/test_independent.py

# 4. Mutation check (expected: survivors=0)
bash qa/phase_05c_r5_1_iqa/run_mutations.sh "$(command -v python)" /tmp/iqa-mutants

# 5. Storage growth (expected about 13,900 bytes per poll at 4 synthetic ticks/s)
python qa/phase_05c_r5_1_iqa/measure_storage.py /tmp/iqa-growth.db 1800

node web/tests/parity.mjs
```

## Test map

| File | Covers |
| --- | --- |
| `test_iqa_publication.py` | Deadline boundary matrix (deadline − 1 ns, equal, + 1 ns) at all four journal check points; full-table rollback; post-commit quarantine of all four views; replay refusal; reader snapshot during the acknowledgement window; marker atomicity at the first statement after the payload COMMIT; acknowledgement lock contention (R51-IQA-01); restart behaviour; binding change; SIGKILL while the lock is held, after staging and before acknowledgement, with `integrity_check`; replay equivalence; R5 replay of a quarantined journal (R51-IQA-02) |
| `test_iqa_collector.py` | The same expiries driven through the operational collector loop after its own watchdog admitted the batch; one-nanosecond-early publication; 12-poll steady state with no false stop; `CAPTURE_COMMIT_OVERRUN`, `CAPTURE_ACK_OVERRUN`; acknowledgement failure escaping the collector; restart into quarantine; pre-connect storage stop; demo-only entry point |
| `test_iqa_worker.py` | Real spawned workers: blocked SDK call bounded and reaped; four replacements then `SDK_RESTART_EXHAUSTED` and window roll-over; stop during a blocked call; supervisor SIGKILL takes the worker down; Linux grandchildren survive (characterization) |
| `test_iqa_clock_isolation.py` | Wall/monotonic step envelope (+2 s, −250 ms, regression), cumulative drift against the anchor, UTC attestation bounds and malformed observations, static scan for trading APIs, read-only worker operation whitelist, no tick-capture import from signal or execution modules, account guard |

The scripted timer in `iqa_harness.Script` jumps to an exact nanosecond on a chosen
call. The journal calls it four times per guarded BATCH: before `BEGIN IMMEDIATE`, with
the write lock held, after staging and the marker, and after `COMMIT` returns.
