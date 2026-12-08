# Phase 02B-HDR2-R1 independent QA handoff

Review the R1 branch against candidate `6580f4f3ad62387a3e374de90dff59af8e34e5e7`. The independent QA input is `7f3e05d529538ccf331685a2c2c7435a888bd737`. The latter contains the [QA report](https://github.com/2013tib-droid/Xauusd/blob/7f3e05d529538ccf331685a2c2c7435a888bd737/reports/PHASE_02B_HDR2_INDEPENDENT_QA_REPORT.md), findings and original probes. R1 adapts P1–P9 and the JForex fault scenarios into the committed tests. Clock offsets, quotes, inferred coverage and calendars in those tests are fixtures.

## Findings closure

| Finding | Engineering status | Independent evidence still needed |
|---|---|---|
| F-01 MT5 source/UTC ambiguity | FIXED | NOT VERIFIED for XM. Verify independently synchronized host UTC, request/response coordinate hypotheses, dated summer/winter anchors and exact transition bounds on the pinned broker/feed/build. Review unverified raw and pre-R1 refusal. |
| F-02 Unexpected drops | FIXED | Synthetic probes reject unexpected rows and preserve every returned row. Broker endpoint semantics remain NOT VERIFIED. |
| F-03 History synchronization and completeness | FIXED | NOT VERIFIED for XM. Matching count and content establish stability. Independent chunk extent and content evidence are required for `OBSERVED`. Use controlled partial and full windows, verify later reads with the same count but different content, and confirm receipts do not promote partial captures after resume. |
| F-04 JForex session manifest and resume | FIXED | Attested session UUID and manifest must match. Desktop metadata and account continuity are NOT VERIFIED. Changing desktop account while reusing identical attestation is an owner-control risk. |
| F-05 JForex error and exclusion accounting | FIXED | Vendor-API synthetic smoke exercised interruptions, accumulated errors, exclusion counters and tamper refusal. Desktop runtime behavior remains NOT VERIFIED. |
| F-06 Empty retries and calendar uncertainty | FIXED | Calendar classification requires a fully enclosing dated artifact. Actual affected sessions and history availability remain NOT VERIFIED. |
| F-07 MT5 instrument guard | FIXED | Actual XM spot/CFD identity remains NOT VERIFIED. Have the owner confirm the exact symbol, XAU/USD currencies, calculation mode and zero expiry/start. |
| F-08 Cross-JRE Java CSV bytes | OPEN | Java formatting remains runtime-dependent. R1 records the Java version. Reproduce raw bytes using the same runtime for the pilot. |
| F-09 Workflow pins and Node parity environment | OPEN | The workflow still uses tagged action references and Node 22. Local evidence uses Node 24. Verify each run's head SHA and tool versions. |
| F-10 Windows and desktop paths | NOT VERIFIED | Run the short Windows owner pilot. Record the native SDK, Windows lock and timeout behavior, terminal build, actual JForex desktop and reviewed session evidence. |

`FIXED` describes the corrective implementation and synthetic verification. G01–G10 for actual XM and JForex data remain **NOT VERIFIED**. Existing HistData qualification remains governed by prior decisions. Phase 04 authorization remains false.

## Reproduce

Run from the repository root on the exact R1 SHA. The GitHub workflow runs the same suites and compiles the JForex exporter and probe with the pinned vendor API.

```bash
git show -s --format='%H %P'
git diff --check 6580f4f3ad62387a3e374de90dff59af8e34e5e7 HEAD
git diff --exit-code 6580f4f3ad62387a3e374de90dff59af8e34e5e7 HEAD -- xauusd web tests configs data requirements.txt requirements-data.txt
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
python -m pytest -q scripts/test_phase_02b_alt2.py scripts/test_phase_02b_ev_r2.py scripts/test_phase_02b_hdr.py scripts/test_phase_02b_hdr2.py
python -m pytest -q scripts/test_phase_02b_hdr2_r1.py
for evidence in phase_02b_alt2q phase_02b_ev_r2 phase_02b_hdr phase_02b_hdr2; do
  (cd "reports/$evidence" && sha256sum -c SHA256SUMS) || exit 1
done
sha256sum -c reports/phase_02b_hdr2_r1/SHA256SUMS
```

With JDK 21 and a temporary directory for the vendor API jar and synthetic files:

```bash
repo="$PWD"
scratch="$(mktemp -d)"
(
  set -e
  cd "$scratch"
  curl -fsSL --max-time 45 -o jforex-api.jar 'https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar'
  echo 'bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2  jforex-api.jar' | sha256sum -c
  mkdir classes probe
  javac --release 8 -cp jforex-api.jar -d classes \
    "$repo/scripts/JForexHistoryExport.java" "$repo/scripts/hdr2_r1_qa/JForexHistoryProbe.java"
  java -cp jforex-api.jar:classes JForexHistoryProbe "$scratch/probe"
)
```

```bash
gh run list --repo 2013tib-droid/Xauusd --commit "$(git rev-parse HEAD)" --event push --json headSha,status,conclusion,url
gh run view 47267486432 --repo 2013tib-droid/Xauusd --json headSha,event,status,conclusion,url,jobs
```

Use the [Windows owner runbook](PHASE_02B_HDR2_OWNER_RUNBOOK.md) for a short, separately authorized capture. Review the pilot's immutable evidence revision, the source provenance of each artifact, both DST regimes, changed offsets adjacent to month boundaries, active quote freshness, instrument classification, closure exceptions, and extent against a channel independent of repeat reads. Re-run prefix and comparable bid/ask windows only after UTC provenance is established. Keep private artifacts and raw data local.
