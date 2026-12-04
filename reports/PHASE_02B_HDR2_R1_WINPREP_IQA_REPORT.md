# Independent engineering and owner readiness audit

| Gate | Decision |
|---|---|
| Engineering integrity | **FAIL** |
| Windows launcher readiness | **PARTIAL** |
| Owner connectivity probe | **CONDITIONAL GO** for XM demo symbol discovery without historical requests and Dukascopy demo UI checks. |
| Owner bounded pilot | **NO-GO** for both providers, including the five-minute historical capture probe. |
| Full historical acquisition | **NOT AUTHORIZED** |
| XM connectivity | **NOT VERIFIED** |
| Dukascopy connectivity | **NOT VERIFIED** |
| Provider qualification | **NO QUALIFIED PROVIDER** |
| Phase 04 empirical validation | **NOT AUTHORIZED** |

Four HIGH and three MEDIUM findings remain open. The XM connectivity decision applies only after the owner meets the checkout, host, demo and privacy prerequisites in the [Indonesian checklist](PHASE_02B_HDR2_R1_WINPREP_IQA_OWNER_CHECKLIST.md). Omit `-Symbol` and `-Run` from XM discovery. No real provider session or historical acquisition took place in this audit.

## Revision and scope

The pinned candidate is `726a239400f540392a91b4b5b07ccae6987df2db`. Its immediate parent is `f2f807d1546cfaa751a2402d1b79c43360af9003`. The ancestry continues through `bbcbac2` to the approved baseline `435023090abda275938d0d1e59dbe5491943dcb4`, whose immediate parent is original HDR2 `6580f4f3ad62387a3e374de90dff59af8e34e5e7`. The implementation ref resolved to the pinned candidate. The audit branch `codex/phase-02b-hdr2-r1-winprep-iqa` was created from that candidate in a dedicated checkout.

Reviewed every addition in `git diff --name-status 435023090abda275938d0d1e59dbe5491943dcb4 726a239400f540392a91b4b5b07ccae6987df2db`.

| Paths | Additions |
|---|---|
| `.github/workflows/` | `phase-02b-hdr2-winprep.yml` |
| `reports/` | `PHASE_02B_HDR2_R1_WINPREP_IMPLEMENTATION_REPORT.md`, `PHASE_02B_HDR2_R1_WINPREP_OWNER_GUIDE.md`, `PHASE_02B_HDR2_R1_WINPREP_QA_HANDOFF.md`, `phase_02b_hdr2_r1_winprep/readiness.json` |
| `scripts/windows/` | `00_preflight.ps1`, `01_xm_probe.ps1`, `02_xm_acquire.ps1`, `03_jforex_prepare.ps1`, `04_validate_exports.ps1`, `05_package_evidence.ps1`, `common.ps1`, `inventory.py`, `test_winprep.py`, `winprep.py` |

All other paths have identical Git content between the baseline and candidate. This includes the backtesting engine, strategy and signal code, runtime and journal, prior qualification artifacts, shared evidence and replay code, and both provider exporters. Reviewed added content and synthetic literals for credentials or raw datasets. None identified in the candidate additions. The dataset commit guard passed. The audit publishing scope is one new branch. Run `git ls-remote --heads origin` before and after publishing to verify remote refs.

## Executions and hosted CI

- Local Linux, pinned candidate production files, Python 3.12.14 and pinned requirements. SQ passed 161 tests and its selected suites passed 12, 6 and 14. The dedicated Python regression set passed 102, including 13 WINPREP tests. The counts include repeated tests across suites. JS parity, byte-identical golden regeneration, static Pages build, dataset guard, baseline diff whitespace and all five archived checksum sets passed.
- Local independent Python probes passed 23 assertions as pytest cases. Some intentionally assert observed defects so that the failures are reproducible. A green test run does not establish acceptance of the candidate. The two Java harnesses ran locally with Java 21 and Eclipse ECJ. The downloaded vendor API JAR matched the pinned SHA-256. The independent Java harness limited its full-range test to one mocked history request.
- GitHub Actions API matched run `47353343041` to exact head `726a239400f540392a91b4b5b07ccae6987df2db` and reported success for regression `145111263899`, Windows launchers `145111264515`, and JForex compile `145111264624`. The candidate Windows job uses `shell: powershell`, parses every launcher and exercises selected negative cases using a space/Unicode root. Job logs identify runner 2.338.2 on Windows Server 2025, image `windows-2025-vs2026` version `20261123.321.1`. The end-user Windows build remains unverified. The Java job compiles against the pinned JAR and runs a synthetic harness. [Candidate run](https://github.com/2013tib-droid/Xauusd/actions/runs/47353343041)
- The audit-only workflow adds independent Linux regression and Java probes and Windows smoke checks under both Windows PowerShell and PowerShell 7. Its first run reached the Windows runner and exposed an audit script defect: Python discovery supplied multiple paths to a scalar parameter. The audit script now selects one executable and returns success only after its expected negative checks. The production launchers were untouched. [Audit branch runs](https://github.com/2013tib-droid/Xauusd/actions?query=branch%3Acodex%2Fphase-02b-hdr2-r1-winprep-iqa)

## Independent probe ledger

For Python rows run `python -m pytest -q scripts/winprep_iqa/test_adversarial.py -k <selector>` after installing `requirements-data.txt`. Full reproduction and source references for open findings are in the [machine-readable register](PHASE_02B_HDR2_R1_WINPREP_IQA_FINDINGS.json).

| ID / selector | Scenario and expected behavior | Actual evidence and acceptance result |
|---|---|---|
| AUTH-1 / `launcher_stage_gate` | Missing and incorrect tokens, resume, token on Pilot, Full with Window must be rejected. | Five refusals. Exact token on Full selects the fixed target (existing suite). PASS. |
| AUTH-2 / `parser_refuses_modified` | Attempts to turn Probe or preflight into Full, inject JForex date args or pass an invalid calendar date must fail. | Four parser exits with code 2. PASS. |
| IQA-01 / `legacy_xm_full_range`, Java JF-FULL | Direct exporters should enforce the full gate before history. | MT5 reached mocked capture, and Java called mocked history for the first hour. HIGH, FAIL. |
| IQA-02 / `jforex_resume_trusts` | Reject edited desktop settings and provenance on Pilot resume. | Full target accepted and emitted under Pilot. HIGH, FAIL. |
| SDK-1 / `sdk_preflight_without` | Stop before history on disconnection, authentication failure or wrong instrument and require explicit symbol when ambiguous. | Three refusals and a two-candidate list. Mock has no trading or history methods. Login and error text stayed out of projected response. PASS. |
| SDK-2 / `retry_exhaustion` | Two disconnect attempts must end in capture failure with attempt history. | Two calls and two stored attempts. PASS. |
| IQA-04 / `missing_prior_snapshot` | Preserve or detect loss of partial snapshots. | Two different raw hashes, four minutes without observations and unverified clock. Active tamper and deletion failed verification. Earlier deletion was silent. HIGH, FAIL. |
| OBS-1 / `observation_anomalies` | Flag duplicate, conflicting, regressing and off-window timestamps without changing input. | Counters matched all four cases and raw bytes were identical. PASS. |
| IQA-05 / `interrupted_first_plan` | Stop between initialization writes and recover safely. | Raw untouched, but identical resume refused partial initialization. MEDIUM, FAIL. |
| IQA-03 / `desktop_orphan`, Java JF-ORPHAN | Orphan must survive restart. Existing folder collision must be rejected. | Prepare with Resume refuses without changing bytes and refuses fresh name reuse. Direct editor restart overwrites orphan. HIGH, FAIL. |
| JF-REJECT / Java | Wrong instrument and non-minute bounds must avoid history and output. Null vendor response must be failure. | Zero calls and no folders for invalid settings. One null call recorded `HISTORY_API_ERROR`. PASS. |
| PKG-1 / `package_checksums` | ZIP checksums must match and exclude configuration, personal files, staging and raw prices. | Exact member set verified against the checksum list, flat paths, archive CRC/outer hash and excluded payloads. PASS. |
| IQA-06 / `duplicate_evidence` | Reject duplicate artifact identifiers. | Later duplicate hid a missing file. MEDIUM, FAIL. |
| WIN-1 / `argument_values` | A flag inside a value must stay a value, run names reject shell punctuation, inaccessible storage must fail. | Python parser and synthetic ACL denial passed. Native quoting and Windows ACL enforcement require Windows testing. |
| IQA-07 / launcher and guide inspection | Owner can pin checkout and pass valid options. | Ambiguous `-Evidence` instruction, no exact checkout step and one shared exit-code display for two preflights. MEDIUM, FAIL. |

### Local Java reproduction

Use JDK 21 and download the API JAR to a temporary directory. Check its SHA-256 against `bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2` before compiling. [Vendor API JAR](https://www.dukascopy.com/client/jforexlib/publicrepo/com/dukascopy/api/JForex-API/2.13.99/JForex-API-2.13.99.jar)

```bash
scratch=$(mktemp -d)
mkdir "$scratch/classes" "$scratch/desktop" "$scratch/regression"
javac --release 11 -cp "$jar" -d "$scratch/classes" scripts/JForexHistoryExport.java scripts/winprep_iqa/DesktopProbe.java scripts/hdr2_r1_qa/JForexHistoryProbe.java
java -cp "$scratch/classes:$jar" DesktopProbe "$scratch/desktop"
java -cp "$scratch/classes:$jar" JForexHistoryProbe "$scratch/regression"
```

Here `jar` is the absolute path to the verified JAR. Cloud had Java 21 without `javac`. The local equivalent used ECJ 3.38.0 with `-proc:none -source 11 -target 11` and the same classpath and sources. Hosted candidate compilation used Java 21 targeting 8.

## Engineering conclusions and residual gates

- Trading. Reviewed the scripts and both SDK call surfaces. MT5 initializes the terminal and only reads session, symbol, tick or rate information before shutdown. JForex checks subscriptions and calls `getTicks` and its own lifecycle stop. Neither uses a trading API. JForex demo designation is owner-attested. Keep terminal protections enabled and verify the official executable and session on the owner laptop.
- Windows. Launchers construct argument arrays using `--name=value`, invoke an application directly without shell evaluation, anchor module execution at the script checkout and restore the working directory. Root write probe and disk reserve checks exist. Python rejects unsupported Windows architecture or interpreter. Executable discovery checks the application and WindowsApps alias, then Python enforces version and architecture. The dedicated candidate CI covers selected Windows failures. True Windows ACL denial, successful Unicode capture, Ctrl+C timing and exit 130, real low disk, execution policy, incompatible installations and lock interoperability with JForex remain unverified on the owner setup. Explicitly pass the official Python executable and absolute paths.
- Evidence integrity and privacy. Active SHA-256 checks passed tamper cases. Partial-stage files are omitted from the metadata package. Package creation writes locally and has no transfer call. Allowlisted fields reduce exposure, and operator review remains necessary for projected server, symbol and version values. Files with valid hashes still require trusted provenance. Preserve original storage whenever a receipt fails or an operation stops.
- Coverage. Requested windows, observed rows, empty or unattempted chunks and unverified MT5 clock are distinguishable. The workflow leaves missing ratio and provider-confirmed limitations unset without independent evidence. A dated closure is evidence-driven. JForex `OBSERVED` means a response with owned observations, and its coverage summary records zero independently evidenced chunks. JForex filters out-of-window payloads before raw publication and keeps exclusion counts. XM stores returned rows separately from ownership counts. Diagnostic replay derives bars without changing raw files. Fixture and SDK results establish no broker availability, market closure, full completeness, UTC mapping or provider qualification.
- Owner usability. The guide covers official desktop references, installation, demo setup, disk and time checks, retention, exit semantics and transfer. Verify downloads and wheel installation on the actual owner host. The UI must expose compatible API metadata, strategy import/compile, local strategy files and Stop. If version reporting is unavailable, the guide already instructs the owner to stop. The checklist adds precise checkout and stage boundaries and the safe procedure for an interrupted or orphaned run. [Checklist](PHASE_02B_HDR2_R1_WINPREP_IQA_OWNER_CHECKLIST.md)

## Pilot release criteria

Close all HIGH findings and any MEDIUM finding affecting acquisition integrity or recovery. Re-run the adversarial probes and the published Windows gates. On the owner laptop, record build, PowerShell version, Python architecture and package versions, writable private root and available disk. Verify the official demo terminals, the exact non-expiring XM symbol and the Dukascopy XAU/USD subscription and API build. With real authorized demo access, demonstrate one bounded acquisition per provider, stop and resume safely, revalidate original hashes and inspect the metadata ZIP locally. Any assertion about historical UTC or broker availability requires independent dated evidence. [Remediation handoff](PHASE_02B_HDR2_R1_WINPREP_IQA_REMEDIATION.md)
