# Phase 02B HDR2 WINPREP R1 independent QA handoff

Review the exact published commit reported by the remote ref below. This handoff is in the published branch history. The [remediation report](PHASE_02B_HDR2_WINPREP_R1_REMEDIATION.md) tracks all seven findings, references their implementation and tests, and records the baseline reproductions and residual limits.

## Resolve the candidate and hosted gates

~~~bash
branch=codex/phase-02b-hdr2-r1-winprep-r1
base=726a239400f540392a91b4b5b07ccae6987df2db
git fetch origin "$branch"
candidate=$(git rev-parse FETCH_HEAD)
git ls-remote --heads origin "refs/heads/$branch"
git merge-base --is-ancestor "$base" "$candidate"
first=$(git rev-list --first-parent --reverse "$base..$candidate" | sed -n '1p')
test "$(git rev-parse "$first^")" = "$base"
git switch --detach "$candidate"
git status --short
gh run list --repo 2013tib-droid/Xauusd --commit "$candidate" --event push --json databaseId,headSha,status,conclusion,url
~~~

Use **gh run view RUN_ID --repo 2013tib-droid/Xauusd --json headSha,status,conclusion,url,jobs** for the detailed hosted evidence. Match the full head SHA and require **regression**, **jforex-compile**, **Windows launcher 5.1**, and **Windows launcher 7** to complete successfully. Missing Windows or hosted results are **NOT VERIFIED**. The branch Actions listing records exact run IDs and SHA results. [Hosted workflow runs](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-02b-hdr2-winprep.yml?query=branch%3Acodex%2Fphase-02b-hdr2-r1-winprep-r1)

## Reproduce baseline behavior and test the candidate

Use Python 3.12, Node 22 and Java 21. Test in local temporary directories with only synthetic rows and mocked provider calls. The original harness is a characterization suite. Its passing assertions reproduce the baseline defects. Use a separate worktree and retrieve only its test files.

~~~bash
scratch=$(mktemp -d)
git worktree add --detach "$scratch/base" "$base"
audit=27e7fe5988bdbcf57b51ea343002a607ca6132f1
git archive "$audit" scripts/winprep_iqa | tar -x -C "$scratch/base"
python -m pip install -r requirements-data.txt
(cd "$scratch/base" && python -m pytest -q scripts/winprep_iqa/test_adversarial.py)
python -m pytest -q tests scripts
python -m pytest -q scripts/test_phase_02b_hdr2.py scripts/test_phase_02b_hdr2_r1.py scripts/windows/test_winprep.py scripts/winprep_iqa/test_adversarial.py
bash scripts/test_phase_02b_sq.sh
~~~

To confirm the corrected Python probes detect the original defects, copy the candidate suite into the baseline worktree under a distinct name. The selection below produced five baseline failures and three passes. Run those same selectors against the candidate suite and require all eight to pass.

~~~bash
git show "$candidate:scripts/winprep_iqa/test_adversarial.py" > "$scratch/base/scripts/winprep_iqa/test_regression_r1.py"
selectors='direct_mt5_full_refused or resume_and_provenance_refuse or missing_modified_or_reordered or interrupted_first_plan_resumes or duplicate_evidence_ids_are_refused'
(cd "$scratch/base" && python -m pytest -q scripts/winprep_iqa/test_regression_r1.py -k "$selectors")
python -m pytest -q scripts/winprep_iqa/test_adversarial.py -k "$selectors"
~~~

For the synthetic Java probes, put the official API JAR in the scratch folder. The pinned SHA-256 is **bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2**. The original **DesktopProbe** should demonstrate baseline behavior. The revised **DesktopProbe** and existing synthetic **JForexHistoryProbe** must pass on the candidate. Compile the legacy desktop strategy separately because it shares a class name with the synthetic probe. [Pinned vendor API](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar)

~~~bash
set -e
jar="$scratch/jforex-api.jar"
test "$(sha256sum "$jar" | cut -d ' ' -f1)" = bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2
mkdir "$scratch/base-classes" "$scratch/classes" "$scratch/base-output" "$scratch/desktop" "$scratch/probe" "$scratch/legacy"
javac --release 11 -cp "$jar" -d "$scratch/base-classes" \
  "$scratch/base/scripts/JForexHistoryExport.java" "$scratch/base/scripts/winprep_iqa/DesktopProbe.java"
java -cp "$jar:$scratch/base-classes" DesktopProbe "$scratch/base-output"
javac --release 8 -cp "$jar" -d "$scratch/classes" \
  scripts/JForexHistoryExport.java scripts/hdr2_r1_qa/JForexHistoryProbe.java
javac --release 11 -cp "$jar:$scratch/classes" -d "$scratch/classes" scripts/winprep_iqa/DesktopProbe.java
javac --release 8 -cp "$jar" -d "$scratch/legacy" scripts/JForexHistoryProbe.java
java -cp "$jar:$scratch/classes" JForexHistoryProbe "$scratch/probe"
java -cp "$jar:$scratch/classes" DesktopProbe "$scratch/desktop"
~~~

Run **scripts/winprep_iqa/windows_smoke.ps1** from Windows PowerShell 5.1 and separately from PowerShell 7. The hosted workflow also checks native launcher parsing, argument and exit handling, Unicode and space-containing roots, working-directory restoration, approval refusal and absence of raw artifacts. These tests require no broker software.

## Protection and status checks

~~~bash
git diff --check "$base" HEAD
git diff --exit-code "$base" HEAD -- xauusd web tests configs data requirements.txt requirements-data.txt
git diff --exit-code 355673b9dcbcc536d1f6853faa1a42bc56bd0f4b HEAD -- xauusd ':(exclude)xauusd/data_pipeline' web
git diff --exit-code "$base" HEAD -- ':(glob)**/*05[bBcC]*'
python scripts/check_dataset_commit.py
python -m pytest -q scripts/windows/test_winprep.py -k read_only_broker_calls
for evidence in phase_02b_alt2q phase_02b_ev_r2 phase_02b_hdr phase_02b_hdr2; do
  (cd "reports/$evidence" && sha256sum -c SHA256SUMS) || exit 1
done
git diff --exit-code "$base" HEAD -- reports/phase_02b_hdr2_r1
(cd "$scratch/base" && sha256sum -c reports/phase_02b_hdr2_r1/SHA256SUMS)
~~~

The regression workflow checks the candidate patch for private-key, GitHub token and AWS access-key signatures. Review the full patch for private payloads, datasets and provider API calls. Keep raw-file corruption probes in synthetic private storage. Test history denial before any SDK call and inject failures before and after initialization, staging, snapshot publication and receipt persistence. Compare the complete snapshot inventory before and after recovery. Check that invalid approval and receipt tampering fail both resume and package generation. Never use a live or demo connection for independent engineering checks.

Owner desktop, broker connectivity, acquisition, licensing, historical UTC, real coverage and provider qualification remain unverified. Bounded historical pilot **NO-GO**. Full acquisition **NOT AUTHORIZED**. Provider qualification **NOT QUALIFIED**. Phase 04 **NOT AUTHORIZED**. Use the [Windows owner runbook](PHASE_02B_HDR2_OWNER_RUNBOOK.md) after independent review and separate owner authorization.
