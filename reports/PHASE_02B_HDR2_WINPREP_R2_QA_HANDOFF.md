# Phase 02B HDR2 WINPREP R2 independent QA handoff

Independent QA is pending for implementation candidate `65ab0920492d1e26d9021d6920da52a74124e404`. Pin this commit for verification. Use only synthetic fixtures and mocked providers. Keep broker software disconnected and use no real credentials. Use a detached worktree for the candidate and disposable worktrees for baseline reproduction and mutation testing.

## Re-audit

The four hosted jobs passed on the exact implementation candidate. Verify the `headSha` from the run metadata. [Run 47528159500](https://github.com/2013tib-droid/Xauusd/actions/runs/47528159500)

1. Fetch the three named refs. Confirm that the R1 implementation is `7ec01c10eb0942fb15b32d4912367aefd66f3ee8`, that the independent QA ref is `93d3c7ae56feb10cc61c013bfb568a3549fb2530`, and that both descend as recorded in the [remediation report](PHASE_02B_HDR2_WINPREP_R2_REMEDIATION.md). Check out the specified candidate and confirm the working tree is clean. A later report-only branch tip may have its own workflow run. Inspect the imported source diff against the independent QA commit. The independent report remains available at the pinned QA SHA.
2. Create a baseline worktree and extract the original independent QA sources with `git archive 93d3c7ae scripts/winprep_r1_iqa | tar -x -C "$baseline"`. For the Java inventory Python characterization, pass `window=None` to the Full fixture and mock the 250 GiB disk prerequisite. Without this fixture correction the original JForex xfail exits before exercising tail verification. Run the four characterizations with `--runxfail` and check why each fails. Run the original Java independent probe and check O8 and C3. Compare the baseline runbook's policy, ACL and clock steps with R2.
3. Install `requirements-data.txt` using Python 3.12. Download the official [JForex API 2.13.99](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar) to scratch storage. Check SHA-256 `bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2`. Run with JDK 21 and the official JAR. The probe runner also has a stub mode for unit-only checks.

~~~bash
python -m pytest -q tests scripts
python -m pytest -q scripts/winprep_r1_iqa/test_independent_r1.py scripts/winprep_r2
bash scripts/test_phase_02b_sq.sh
node web/tests/parity.mjs
bash scripts/winprep_r1_iqa/run_java_probes.sh "$PWD" "$jar"
python scripts/winprep_r2/java_faults.py "$jar" "$PWD"
legacy=$(mktemp -d)
javac --release 8 -cp "$jar" -d "$legacy" scripts/JForexHistoryProbe.java
javac --release 11 -cp "$jar:$legacy" -d "$legacy" scripts/winprep_r2/LegacyDesktopRefusal.java
java -cp "$jar:$legacy" LegacyDesktopRefusal 0
paths=$(mktemp -d)
javac --release 11 -cp "$jar" -d "$paths" scripts/JForexHistoryExport.java \
  scripts/winprep_r1_iqa/IndependentDesktopProbe.java scripts/winprep_r2/ArchivePathProbe.java
java -cp "$jar:$paths" ArchivePathProbe "$paths/output"
~~~

4. Run both mutation runners. Check that each mutation compiles or loads, executes the indicated programs and is killed by at least one relevant expectation. The distinct Python suites overlap with the full regression run. The runners' per-suite output identifies protections that are validated by a different suite. M12 and M14 also require a paired check. In a disposable tree, apply the original mutation and remove only the call to `verify_retained(root, plan)` inside `verify_chain`. Require `test_middle_receipt_removed_is_refused_everywhere` to fail for M12 and `test_chain_anchor_removed_or_extra_receipt_is_refused` to fail for M14.

~~~bash
scratch=$(mktemp -d)
git worktree add --detach "$scratch/python" HEAD
python scripts/winprep_r1_iqa/mutation_python.py "$scratch/python" "$(command -v python)"
python scripts/winprep_r1_iqa/mutation_java.py "$jar" "$scratch" "$PWD"
~~~

5. Re-audit the commitment by deleting one committed tail, multiple tails, the entire Pilot receipt set, and the retained store separately. Repeat on completed fixtures and with the previous commitment generation copied over the current one. Modify receipt payloads, regenerate the local checksums and remove a snapshot. Substitute a chain head. Confirm failure in inventory, replay, launcher review and resume, before any mocked send to a history API. Verify both clean initialization and recovery after each intent, artifact and final commitment boundary. With a pending publication present, delete previously committed evidence and verify the writer refuses without changing the surviving history.
6. Check archive races and collisions with synthetic bytes. Include a symlinked archive, symlinked ancestor, occupied path, traversal attempt and Windows junction where the platform and access permit. Inspect staged bytes and the attempted destination before and after. Run `scripts/winprep_iqa/windows_smoke.ps1` in Windows PowerShell 5.1 and PowerShell 7 with `HDR2_SMOKE_JAR` pointing to the verified JAR. Compare hosted status to the exact candidate `head_sha`. Record desktop and actual power-loss testing separately.
7. Run the dataset and read-only guards and inspect the candidate patch for private material. Verify protected paths and archives as below.

~~~bash
base=7ec01c10eb0942fb15b32d4912367aefd66f3ee8
git diff --check "$base" HEAD
git diff --exit-code "$base" HEAD -- xauusd web tests configs data requirements.txt requirements-data.txt ':(glob)**/*05[bBcC]*' ':(glob)reports/phase_*/**'
git diff --exit-code 355673b9dcbcc536d1f6853faa1a42bc56bd0f4b HEAD -- xauusd ':(exclude)xauusd/data_pipeline' web
python scripts/check_dataset_commit.py
python -m pytest -q scripts/windows/test_winprep.py -k read_only_broker_calls
for evidence in phase_02b_alt2q phase_02b_ev_r2 phase_02b_hdr phase_02b_hdr2; do
  (cd "reports/$evidence" && sha256sum -c SHA256SUMS) || exit 1
done
archive=$(mktemp -d)
git archive 726a239400f540392a91b4b5b07ccae6987df2db | tar -x -C "$archive"
(cd "$archive" && sha256sum -c reports/phase_02b_hdr2_r1/SHA256SUMS)
~~~

## Authorization matrix

| Gate | Status |
|---|---|
| Independent QA | PENDING |
| Owner desktop integration | NOT VERIFIED |
| Broker connectivity | NOT VERIFIED |
| Historical UTC | NOT VERIFIED |
| Real historical coverage | NOT VERIFIED |
| Bounded Pilot | NO-GO |
| Full acquisition | NOT AUTHORIZED |
| Provider qualification | NOT QUALIFIED |
| Phase 04 | NOT AUTHORIZED |
