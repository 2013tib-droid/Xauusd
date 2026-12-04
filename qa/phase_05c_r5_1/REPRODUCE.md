# Reproduce the R5.1 closure QA

Linux, Python 3.12 (this review used 3.12.3 with SQLite 3.45.1, 4 vCPU). Use disposable worktrees. Build the dashboard bundle (`npm ci --prefix web/quantlab && npm test --prefix web/quantlab`) before the full suite; four dashboard tests fail without `web/quantlab/dist`.
Raw SHA-256 values of every file in this package are in `SHA256SUMS`.

| Name | Commit |
| --- | --- |
| `R51` candidate | `5acf8ec6f47be7bd2522b0229818bbb1b7194871` |
| `R5` baseline | `4bd69794a792ead5ed370f341908aa7bd6c6b0c4` |
| Original independent QA | `8dcc632f193e0a1860423925f39240d58f3c0e3f` |
| `R4` (only for the unchanged original probes) | `1e0516822102aa7d7aa4e8b513e2d4110bfe97be` |

## 1. Hosted evidence

Download artifact `15804591352` of run `47256098926` with an authenticated session
(`gh api repos/2013tib-droid/Xauusd/actions/artifacts/15804591352/zip > artifact.zip`), then:

```sh
python -I qa/phase_05c_r5_1/verify_artifact.py artifact.zip
```

The script checks the ZIP digest against the provider value, the embedded head SHA,
the internal `phase-05c-r5-1-junit.sha256` list, the 890/5 regression counts, the five
skip identities, R5 identity retention and the expected comparison outcomes.

## 2. Environment

```sh
python3.12 -m venv venv && . venv/bin/activate
pip install -r "$R51/requirements-data.txt" -r "$R51/requirements-realtime.txt" jsonschema==4.26.0 httpx==0.28.1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONTZPATH=''
```

## 3. Unchanged original probes (defect reproduction and inversion)

Copy nothing into the candidate: it already contains `qa/phase_05c_r5` byte-identical to `8dcc632`.
For R5, use the files from the QA commit.

```sh
QA=$QA_WORKTREE/qa/phase_05c_r5
(cd "$R5"  && IQA_R4_CHECKOUT="$R4" PYTHONPATH=.:tests/realtime python -m pytest -q "$QA/test_independent.py")   # 19 passed
(cd "$R51" && IQA_R4_CHECKOUT="$R4" PYTHONPATH=.:tests/realtime python -m pytest -q "$QA/test_independent.py")   # 17 passed, 2 failed
```

The two R5.1 failures must be the two `test_publication_after_watchdog_expires`
characterizations, failing at the cursor/seal advancement assertion.

## 4. Independent closure probes

The QA branch is the candidate plus one commit adding `qa/phase_05c_r5_1/`. It changes no candidate file. Check it out as `$R51`, or copy that directory into a candidate worktree, then:

```sh
cd "$R51"
IQA_R5_CHECKOUT="$R5" PYTHONPATH=.:tests/realtime python -m pytest -q -rA qa/phase_05c_r5_1/test_closure.py
```

Expected: 33 passed. Two of them are characterizations of the remaining mixed-version gap
(`test_legacy_r5_replay_does_not_honor_quarantine`,
`test_legacy_r5_writer_publishes_without_deadline_on_migrated_journal`). They pass while the gap
exists. A later fix should make them fail.

Against R5 (copy `qa/phase_05c_r5` and `qa/phase_05c_r5_1` into an R5 worktree) all 33 fail.
These failures are mostly interface-level (no `deadline_ns`), so the defect reproduction relies on step 3.

## 5. Regression

```sh
cd "$R51"
python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
python scripts/check_phase_05c_r5_1_evidence.py identities /path/to/artifact-dir   # also: probes, skips
(cd "$R5" && python scripts/check_phase_05c_r5_freeze.py)
(cd "$R4" && python scripts/check_phase_05c_r4_freeze.py)
python scripts/check_dataset_commit.py
```

Wall-clock-sensitive tests can behave differently on a loaded host. Repeat the inherited
SDK-latency test with `evidence/latency_repeat.sh <worktree> <label> <runs> [cpu_spinners]`.
Repeat the H1 workloads with `PYTHONPATH=.:scripts:tests/realtime python scripts/qualify_phase_05c_r5.py blocked|deterministic|latency`.
