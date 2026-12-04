# Reproduce the R5 delta QA

Run on Linux with Python 3.12. Use three disposable worktrees and the candidate's hosted workflow dependencies. The QA branch contains the independent assertions and this evidence package. The candidate and baseline pins are in the report and JSON.

1. Download artifact 15802531426 from run 47250575670 using an authenticated GitHub session. Verify the original archive bytes with `python /path/to/qa/qa/phase_05c_r5/verify_hosted.py /path/to/artifact.zip`. Check the packaged QA material with `sha256sum -c SHA256SUMS` from this directory.
2. Set `QA` to this directory, `R4` to the absolute R4 worktree and `R5` to the absolute R5 worktree. From `R5`, run:

   ```sh
   export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONTZPATH=''
   IQA_R4_CHECKOUT="$R4" PYTHONPATH=.:tests/realtime python -m pytest -q -s "$QA/test_independent.py"
   PYTHONPATH=. python -m pytest -q tests/realtime/test_phase_05c_r5_isolation.py
   PYTHONPATH=. python scripts/qualify_phase_05c_r5.py blocked
   PYTHONPATH=. python scripts/qualify_phase_05c_r5.py deterministic
   PYTHONPATH=. python scripts/qualify_phase_05c_r5.py latency
   ```

3. From `R4`, execute `PYTHONPATH=. python "$R5/scripts/qualify_phase_05c_r5.py" blocked` and repeat with `deterministic`. These R5 script modes reuse the pinned R4 measurement harness. Allow the full 91-second comparison to run. Wall-clock performance naturally varies. To recreate the R4 comparisons, copy the R5 isolation test module into the disposable R4 tests directory and use the `-k` filter from the candidate workflow. Expect five specific failures as verified by the archive checker.
4. Recreate the historical R3 characterization by extracting original test source from `99f2b6b86503b030a245a0f89fafa3db34a33ce2` into pinned R3 `0bcc8e0b2422cce642563644fcc24df8ac2c3e3c` and using the workflow's historical filter. Expect five passes. Locally collected R4/R5 identity lists use the hosted collection command on the untouched pins, before copying any comparison source.
5. To repeat the affected-path safety tests on R5, build the dashboard with `npm ci --prefix web/quantlab` and `npm test --prefix web/quantlab`. Then:

   ```sh
   PYTHONPATH=. python -m pytest -q \
     tests/realtime/test_phase_05c_market_data.py \
     tests/realtime/test_phase_05c_r2_integrity.py \
     tests/realtime/test_phase_05c_r4_hardening.py \
     tests/realtime/test_phase_05c_r_independent_qa.py \
     tests/realtime/test_phase_05c_r_tick_capture.py
   python scripts/check_phase_05c_r5_freeze.py /path/to/r4-identities.txt /path/to/r5-identities.txt
   python scripts/check_dataset_commit.py
   ```

`test_independent.py` reuses the inherited `Sim`, `SimStop`, `SupervisedSimFeed`, instrument binding and seed builder. Timed write-lock and IPC probes use real SQLite or a spawned SDK. The two publication probes deliberately characterize the present failure and pass when the late write becomes visible. A fixed candidate should invalidate those characterization assertions. The scheduler-age tests use synthetic rows to reach the exact limit without waiting 30 minutes. All referenced SHA-256 values are over raw file bytes. Signed temporary download URLs are excluded.
