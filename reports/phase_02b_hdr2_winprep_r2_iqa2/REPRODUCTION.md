# Reproduction: HDR2 WINPREP R2, second independent QA pass

Everything here is synthetic: a mocked MT5 runner, a reflection-proxy JForex `IContext`, and generated ticks and bars. **Nothing here contacts a broker, terminal, JForex client, account or network data source.** Do not adapt these commands for real acquisition.

## 1. Prerequisites
* Python 3.12 with `requirements-data.txt` from the candidate (pytest, pandas, tzdata …).
* JDK 17 or newer (`javac`, `java`), for the JForex suite.
* Optional: the official `JForex-API-2.13.99.jar`, SHA-256 `bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2`. Without it, the suite compiles a QA-written interface stub of the few API types it touches. Results are then marked stub-only. The hosted QA workflow downloads the official JAR and verifies its hash.

## 2. Checkouts
```bash
git fetch origin codex/phase-02b-hdr2-r1-winprep-r2 claude/phase-02b-hdr2-winprep-r2-iqa
git worktree add --detach ../cand 65ab0920492d1e26d9021d6920da52a74124e404   # the audited SHA, not the branch tip
git worktree add --detach ../r1   7ec01c10eb0942fb15b32d4912367aefd66f3ee8   # R1 baseline
git worktree add ../qa claude/phase-02b-hdr2-winprep-r2-iqa
```

## 3. One command
```bash
bash ../qa/scripts/winprep_r2_iqa2/run_iqa2.sh ../cand [path/to/JForex-API-2.13.99.jar]
```
The script checks the candidate SHA and the JAR hash, then copies `scripts/winprep_r2_iqa2/` into the candidate as untracked files. It runs:
1. the developer suite (expected **410 passed**);
2. this pass's suites (expected **52 passed + 1 xfailed** MT5, **51 passed** JForex; the `IQA2-SWEEP` line shows the 153-event sweep);
3. `m12_consequence.py`.

## 4. Individual steps

| Evidence file | Command (from the candidate root unless noted) |
|---|---|
| `01_ancestry_scope.txt` | `git merge-base --is-ancestor 7ec01c1 65ab092`, `git diff --stat 7ec01c1 65ab092`, `git diff --check`, `git diff 355673b 65ab092 -- xauusd web` |
| `02_protected_guards.txt`, `08_sq_and_parity.txt` | the candidate's archive/dataset guard scripts, the SQ script, `node web/tests/parity.mjs` |
| `03_regression_candidate.txt` | `python -m pytest -q tests scripts` |
| `04a/04b` | in `../r1` with the R1 IQA suite copied in: `python -m pytest -q -rx scripts/winprep_r1_iqa/test_independent_r1.py`, then the same with `--runxfail` |
| `05a/05b/05c` | `bash scripts/winprep_r1_iqa/run_java_probes.sh` (stub API), on candidate and R1; plus the developer Java checks |
| `06a` | `python -m pytest -q -rxs scripts/winprep_r2_iqa2` |
| `06b/06c` | the same command in `../r1` with `scripts/winprep_r2_iqa2` copied in, earlier test set (69 failed, 29 passed) |
| `06d` | the same with the final test set: `IQA2_BASELINE=1 python -m pytest -q -rfxs scripts/winprep_r2_iqa2` (73 failed, 30 passed, 1 xfailed) |
| `07a` | `python scripts/winprep_r1_iqa/mutation_python.py` (R1 runner) in a disposable worktree of 65ab092 |
| `07b` | `python scripts/winprep_r2_iqa2/mutation_iqa2.py <disposable worktree> $(command -v python)` |
| `07c` | `… mutation_iqa2.py <disposable worktree> $(command -v python) P-recovery,P-intent,P-intent+V,M14,M14+R,M14+A` |
| `09` | `python -m pytest -q scripts/winprep_r2_iqa` (first-pass suite from `8ca4245`) |
| `10_m12_consequence.txt` | `python scripts/winprep_r2_iqa2/m12_consequence.py` |
| `11_final_counts.txt` | final suite counts at the QA head |
| `ci_candidate_47528159500/` | `gh api repos/2013tib-droid/Xauusd/actions/runs/47528159500` (+ `/jobs`, `/actions/jobs/<id>/logs`) |
| `ci_qa_47598429811/` | the same for the QA workflow run |

The mutation runner needs a **disposable** worktree. It refuses to start if tracked files are modified, and it restores every file after each mutant.

## 5. Windows (junction, NEW-07)
On any Windows host with Python 3.12 (no administrator rights needed), run from the candidate root after copying `scripts/winprep_r2_iqa2` in:
```powershell
python -m scripts.winprep_r2_iqa2.junction_probe junction_probe.json
```
`"escaped": true` with `"refused": false` reproduces NEW-07. The hosted workflow `.github/workflows/qa-phase-02b-hdr2-winprep-r2-iqa2.yml` runs it under both `powershell` (5.1) and `pwsh` (7), then the MT5 suite, on every push to the QA branch.

## 6. Interpreting results
* The single **strict xfail** is NEW-06. It turns into a failure (XPASS strict) once NEW-06 is fixed. That is the intended signal for an R3 re-audit.
* `test_new06_observed_impact_*` and `test_new06_variant_*` assert today's behaviour. A correct R3 fix is expected to fail them, and they should then be updated.
* `test_observation_*` tests document out-of-model behaviour. Their passing is not a defect.
* JForex results without the official JAR are stub-only. The hosted job is the vendor-JAR evidence.

## 7. Integrity
`evidence/SHA256SUMS` covers every file under `evidence/`. Verify with `cd evidence && sha256sum -c SHA256SUMS`. Local paths in the evidence are replaced by `$SCRATCH` / `$TMP`, and JVM proxy option lines are removed. Nothing else was edited.
