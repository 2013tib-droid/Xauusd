# XAUUSD QuantLab Google Drive OAuth test report

Candidate `9764fb857adeb21c1c323bf265278d3fae4729ab` from baseline `00f5b015f7d9eee7529f46463f2db29b8bf3524a`. Evidence is implementer-authored and restricted to synthetic OAuth, mocked Drive and local Windows DPAPI. Native verification is **NOT_EXECUTED**. The candidate SHA identifies the code and workflow exercised in hosted CI. The subsequent reports commit records the results.

## Dependencies and platforms

- OAuth requirements pin `google-auth-oauthlib==1.2.2` and Windows-only `pywin32==311`. Observed core hosted OAuth resolver versions include `google-auth==2.63.3`, `requests-oauthlib==2.0.0`, `oauthlib==4.0.1` and `requests==2.34.2`. Transitive versions resolve at install time.
- Regression dependencies are `numpy==2.3.5`, `pandas==2.2.3`, `pytest==8.4.2`, `pyarrow==21.0.0`, `duckdb==1.4.3`, `PyYAML==6.0.3` and `tzdata==2026.6`.
- Hosted matrix uses Python 3.12, Java 21, Windows and Ubuntu. Local engineering runs used Linux and Python 3.12.14.

## Exercised checks

| Area | Checks |
|---|---|
| OAuth | Loopback-only callback, wrong/duplicate state, wrong path and host-shaped target, partial-request deadline, timeout, denial, S256 challenge/verifier consistency, code exchange and exact scope. Expiry, concurrent refresh, omitted unchanged refresh scope, invalid_grant and preservation of previously persisted state on atomic failure. |
| Windows | Fixed local NTFS, owner-only ACL, current-user DPAPI round trip, corrupt blob and missing state or marker refusal, excessive ACL refusal, atomic replacement failure and distinct installation/archive locks. Protected end-to-end transfer uses mocked OAuth and Drive. |
| Bindings | Wrong email or stable permission ID, changed client, wrong returned folder ID, shared folder, extra permissions, inaccessible previously verified object, readback corruption during reauthorization and duplicate archive key. |
| Diagnostics | Offline preflight, read-only mutation refusal, explicit write grants, local/cloud reserve refusals, interrupted upload and resumed offset, Drive 401 followed by refresh and resume, same-ID recovery, full SHA-256 mismatch and redacted CLI failure/scanner output. |
| Regression | Low-storage archive, replay and cache, HDR2 and WinPrep, Java synthetic exporter, existing storage/exporter/Drive/replay regression and five inherited fault sweeps. |

## Results

Hosted candidate workflow completed successfully with **7 of 7 jobs passed**.

| Run | Result |
|---|---|
| Local Linux, focused plus inherited core | 158 passed, 5 Windows-only skips. |
| Hosted Ubuntu core | 135 inherited core passed, 23 OAuth passed with 5 Windows-only skips, 136 adopted regression passed, and Java synthetic exporter probe passed. |
| Hosted Windows core | 28 OAuth and diagnostic tests passed, including 5 native Windows DPAPI and protected-store tests. Inherited core: 134 passed, 1 deselected. Adopted regression: 132 passed, 4 platform skips, 5 deselected for the Ubuntu sweep jobs. |
| Five hosted Ubuntu recovery sweeps | 5 passed across crash-before-request, crash-after-request, lost response, timeout and local durable-write faults. |

[Candidate workflow and job logs](https://github.com/2013tib-droid/Xauusd/actions/runs/47787394217) · [Ubuntu core](https://github.com/2013tib-droid/Xauusd/actions/runs/47787394217/job/146520888946) · [Windows core](https://github.com/2013tib-droid/Xauusd/actions/runs/47787394217/job/146520889017)

The Windows legacy replay-prefix scenario remains deselected as in the baseline due to the reference writer's native path separators. The hosted Ubuntu job runs it. The local adopted regression ran 29 cases with 107 skips and 5 deselections because a JDK compiler and privileged mount fixtures were unavailable on the local executor. Hosted jobs supply the JDK and run Linux-only filesystem checks on Ubuntu.

The predecessor candidate `81fde6ff7127bb13fc64e1e1db4a994ae5b09e01` passed all seven jobs before the callback, storage and reauthorization changes. [Predecessor workflow](https://github.com/2013tib-droid/Xauusd/actions/runs/47767079695)

Earlier hosted Windows runs exposed an unsupported context-manager call on a pywin32 handle and a setup command that retained extra ACL entries. The implementation closes the handle explicitly, and the fixture runs the runbook's exact ACL setup block in PowerShell 7. The installation also uses a separate byte-range lock so the audited archive writer can acquire its own lock. The hosted Windows fixture uses the signed-in user's SID as the default owner for fixture files and restores the original setting afterward. The protected-transfer test exercises both locks and encrypted restart state. [Initial handle failure](https://github.com/2013tib-droid/Xauusd/actions/runs/47765612017) · [ACL setup failure](https://github.com/2013tib-droid/Xauusd/actions/runs/47766629527)

No Google account authorization, project setup or native Drive request occurred. Hosted Windows evidence covers DPAPI and the diagnostic with mocks. Owner configuration, provider interoperability, a real owner-machine run and independent restore remain open.
