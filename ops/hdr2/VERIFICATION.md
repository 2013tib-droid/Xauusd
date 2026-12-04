# Engineering verification

The launcher candidate is the exact `head_sha` of the dedicated branch's matching GitHub Actions run. Compare it with `git rev-parse HEAD` in the owner checkout. The dependency is `6580f4f3ad62387a3e374de90dff59af8e34e5e7`, with HDR2 independent QA pending. [Hosted Windows and regression results](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-02b-hdr2-ops.yml?query=branch%3Acodex%2Fphase-02b-hdr2-ops)

The hosted workflow runs the same synthetic launcher cases on PowerShell 5.1 and 7 on Windows x64. It also drives the actual menu through denied and granted install consent, the hashed wheel install, private workspace setup, status and evidence export. The Linux jobs carry forward the pre-existing baseline suite, dataset tracking guard, evidence hash checks and JForex compile. The candidate diff is restricted to the launcher directory and its dedicated workflow.

The launcher copies the three byte-verified HDR2 Python files to a transient private execution directory. Broker operations invoke the existing command line and inherit the pinned product, retry, lock, resume and validation semantics. The launcher exposes only the November 30 one-hour pilot and the 15 pre-existing one-hour probe windows. The terminal path must pass the Windows MetaQuotes Authenticode check. The owner checks Algo Trading is off and confirms access each time. The launcher calls only the existing read-only HDR2 operations.

The hosted smoke test uses no live terminal. Authenticode acceptance of an actual XM installation, live session setup, broker permissions, observed XM rows, the broker epoch and session calendar, data rights and feed independence require owner-side work and independent QA. The 2 GiB floor is a local preflight threshold. The private folder must be on local NTFS outside Git, shared folders and sync clients.

| Verdict | State |
| --- | --- |
| Launcher engineering | Verify exact candidate run above |
| Windows compatibility | Verify hosted PowerShell jobs above, then check the owner's workstation |
| Actual XM connectivity | NOT VERIFIED |
| Historical acquisition | NOT VERIFIED |
| Historical provider qualification | NO QUALIFIED PROVIDER |
| Phase 04 authorization | UNAUTHORIZED |
