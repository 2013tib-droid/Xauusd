# Phase 02B HDR2 operational readiness

**Ready for owner preparation. Historical execution remains gated.** The unchanged R2 independent JForex suite is integrated. Integration of both original R2 Python audit suites stopped after failures on R3. The exact R3 implementation still needs an independent delta audit and owner desktop verification.

## Pinned references

| Role | Reference |
| --- | --- |
| Readiness implementation baseline | `3eb7bd9a3f6eb6c228287c0b916f04819af2755b` on `codex/phase-02b-hdr2-r1-winprep-r3` |
| Independently audited R2 candidate | `65ab0920492d1e26d9021d6920da52a74124e404` |
| Requested R2 independent QA | `8ca42459d38c7d29bcd7e72f9e40be434828d6de` on `claude/phase-02b-hdr2-winprep-r2-iqa` |
| Final R2 independent QA | `8a35bafe902ab7cce5657a471cf1f820d9592880` on `claude/affectionate-tesla-4chd7n`. **PASS WITH LIMITATIONS** for NEW-01 through NEW-05. NEW-08 was still open against R2. |
| R3 independent QA | Handoff published on the candidate. No independent R3 verdict found in remote branches or report history at inspection. |
| Protected HDR2 snapshot | `726a239400f540392a91b4b5b07ccae6987df2db` |
| Approved engine and web baseline | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b` |
| Runtime parity gate baseline | `6410c619bb7219bf0172dfec108078dfc139a9c1` |

The checked remote had an R3 implementation and no existing readiness branch or requested readiness reports. The dedicated readiness branch starts directly from R3. [R2 final QA](https://github.com/2013tib-droid/Xauusd/blob/8a35bafe902ab7cce5657a471cf1f820d9592880/reports/PHASE_02B_HDR2_WINPREP_R2_INDEPENDENT_QA_FINAL.md) · [R3 implementation](https://github.com/2013tib-droid/Xauusd/commit/3eb7bd9a3f6eb6c228287c0b916f04819af2755b) · [R3 QA handoff](PHASE_02B_HDR2_WINPREP_R3_QA_HANDOFF.md)

## Regression and CI

| Independent R2 suite | R3 workflow at baseline | Readiness result |
| --- | --- | --- |
| `IndependentR2Probe.java` and `run_r2_probes.py` | Absent. Existing Java suites cover separate R1 and developer cases. | Imported byte-for-byte from the final R2 audit, where both files match the first-session originals. Integrated once in the Linux JForex job, reusing the hash-checked vendor JAR. Passed locally, with 128 scenarios, 193 Java checks and 150 Python inventory checks. |
| `test_independent_r2.py` | Absent. `scripts/winprep_r2` is the developer suite. | Ran all 26 original cases in a disposable R3 checkout. Three failures include the NEW-06 strict XPASS, its original impact assertion, and the unexpected result in the durable-boundary sweep. Integration stopped. |
| `test_continuation_r2.py` | Absent. | Ran all 18 original cases. Eight failures include four strict XPASS results for the documented R2 defects/limitation and four assertions that encode R2 behavior. Integration stopped. |
| `mutation_r2.py` | Absent. | Retained in the original audit history for targeted independent mutation analysis. It is outside ordinary CI. |

The two unchanged audit Python files total **44 unique cases** on R3, with **33 passed and 11 failed** (including **five strict XPASS**). R2's published expectation remains 39 passed and five strict xfails. The R3 run was performed without changing markers, assertions or implementation. In `test_every_durable_boundary_recovers_and_refuses_lost_evidence`, the loss path at cut 44 selects the first CSV returned by a glob. In a focused replay the selected file was the pending attempt’s published hard link. Its registered staging bytes still existed, so recovery restored the link and reached the mocked history callback. Deleting the exact committed receipt’s snapshot instead caused a fingerprint refusal before the callback. Both audit suites remain deferred. Independent QA should review this boundary and distinguish these two loss cases when updating the R3 audit. This is an engineering run of preserved audit sources and confers no independent verdict. [Findings register](PHASE_02B_HDR2_OUTSTANDING_FINDINGS.md)

The standard R3 suites ran **424 unique pytest cases** locally (161 under `tests/`, 263 under `scripts/`, all passed). The three focused SQ gate reruns cover previously counted cases. On Linux, the separate scripts step now collects only `scripts/` because the SQ gate already runs `tests/`. The existing Windows matrix covers OS-specific behavior in both PowerShell runtimes. The JForex job timeout is 10 minutes and the independent suite runs in one job.

Dependencies for the Linux regression gate are Python 3.12, `requirements-data.txt`, Bash and Node (22 in CI). The JForex job uses Python 3.12, a JDK 21 with `javac --release 11` support for the imported harness, and JForex API 2.13.99 with SHA-256 `bad5923eb37b07aaf3f8f257eec1cfec57d645c1f61ea68ec2b7e179d3736ac2`. Its Python driver uses current inventory code and standard library facilities. From a clean checkout run `python scripts/winprep_r2_iqa/run_r2_probes.py /absolute/path/to/JForex-API-2.13.99.jar .` after checking the JAR hash. The probe compiles a throwaway instrumented copy for publication cuts. The checked-out exporter stays intact.

## Verification evidence

| Scope | Result |
| --- | --- |
| Local Linux, R3 | SQ gate passed, including execution parity across 9 cases, 420 trades, 487 fills and 30,000 bars, byte-identical fixture regeneration, and the static build. Dataset commit guard passed. Engine/web and protected path comparisons passed. Archived SHA-256 manifests passed for ALT2Q, EV R2, HDR and HDR2. The HDR2 R1 archive manifest passed against its pinned tree. |
| Strategy framework | R3 protected strategy paths matched their baseline. Separate Phase 03B checkout `cc58fcf5732d23196eb13f0b31852509fc5683ef` ran its dedicated synthetic suite with 55 passed and one skipped. |
| Phase 05B dashboard | R3 protected web paths matched their baseline. Separate Phase 05B UAT R1 checkout `ecbbb8d2b6511677ed8ca47ff5ef4c850e93c7d3` built the dashboard and passed 13 Node tests. |
| Phase 05C infrastructure | R3 protected paths matched their baseline. Separate Phase 05C R5.1 checkout `5acf8ec6f47be7bd2522b0229818bbb1b7194871` passed eight publication tests using local test fixtures (requires `requirements-realtime.txt` and `httpx`). |
| Hosted R3 implementation | GitHub Actions returned one successful push run filtered on the exact R3 SHA, with all four jobs successful. The jobs were Linux regression, vendor-JAR JForex, and Windows PowerShell 5.1 and 7. These results predate the readiness CI changes. [Run 47602066402](https://github.com/2013tib-droid/Xauusd/actions/runs/47602066402) |
| Hosted readiness workflow | Use the workflow run with a head SHA matching the published readiness commit. The R3 run above is implementation evidence. |
| Owner desktop | **NOT VERIFIED.** Local Linux and hosted Windows evidence leave the owner's execution policy, NTFS/ACLs, time, installed clients and JForex sandbox to verify. |

The Phase 03B, 05B and 05C suite results apply to their separate pins. These later project implementations were outside the R3 tree. No merge of those phase branches is part of this change.

## Owner action and release state

Follow the [offline owner preflight checklist](PHASE_02B_HDR2_OWNER_PREFLIGHT_CHECKLIST.md) on the pinned R3 candidate. Record its outputs privately and stop at the end of local preparation. In parallel, send R3 and the original cut-44 result to independent QA. Obtain the R3 delta disposition and owner desktop sign-off before any historical authorization decision.

| Gate | Status |
| --- | --- |
| Regression integration | JForex integrated. Both R2 Python audit suites deferred following the recorded failures. |
| Documentation | Three readiness reports prepared. |
| Owner desktop | Not verified. |
| Independent QA | Final R2 PASS WITH LIMITATIONS for its remediation scope. R3 verdict pending. |
| Outstanding findings | NEW-06/07/08 have reported R3 remediation awaiting independent verification. The lost-evidence boundary result also requires review. |
| Broker connectivity | Not verified. |
| Historical UTC | Not verified. |
| Real historical coverage | Not verified. |
| Historical Probe and bounded Pilot | Not authorized. Pilot NO-GO. |
| Full acquisition | Not authorized. |
| Provider qualification | Not qualified. |
| Phase 04 | Not authorized. |
