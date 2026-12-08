# Independent QA handoff

Review the exact branch head against `435023090abda275938d0d1e59dbe5491943dcb4`. Record the commit, workflow head, each job conclusion, Windows runner version, owner Windows build, PowerShell, Python, terminal/SDK versions and JForex API. The actual owner sequence is in the [Indonesian guide](PHASE_02B_HDR2_R1_WINPREP_OWNER_GUIDE.md).

```bash
git diff --check 435023090abda275938d0d1e59dbe5491943dcb4 HEAD
git diff --name-status 435023090abda275938d0d1e59dbe5491943dcb4 HEAD
git diff --exit-code 435023090abda275938d0d1e59dbe5491943dcb4 HEAD -- xauusd web tests configs data journal requirements.txt requirements-data.txt scripts/mt5_history_export.py scripts/JForexHistoryExport.java scripts/hdr2_evidence.py scripts/validate_broker_history.py
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
python -m pytest -q scripts/test_phase_02b_alt2.py scripts/test_phase_02b_ev_r2.py scripts/test_phase_02b_hdr.py scripts/test_phase_02b_hdr2.py scripts/test_phase_02b_hdr2_r1.py scripts/windows/test_winprep.py
gh run list --repo 2013tib-droid/Xauusd --commit "$(git rev-parse HEAD)" --event push
```

- Run preflight from an actual Windows checkout using a private path with spaces and non-ASCII characters. Check missing runtime, SDK, invalid storage and explicit full authorization paths. Confirm no broker history request occurs during preflight or symbol discovery.
- Use authorized demo sessions. Verify XM server and exact non-expiring spot contract independently. Check confirmed historical UTC behavior and dated broker limitations before interpreting empty intervals or M1 continuity. Cross-check both DST regimes using the R1 runbook.
- Verify the desktop workflow with API 2.13.99 and Full access disabled. Confirm the observed instrument and the strategy-files directory. Stop and restart once in the same session. Reproduce the orphan receipt refusal using a private synthetic copy. Check timestamps, duplicate behavior and partial historic responses independently. Desktop identity and login continuity require owner attestation.
- Verify the ZIP checksum and each inner hash. Compare projected receipts against the private raw inventory and inspect the package for secrets or raw observations before transfer. Validate review artifacts for empty, partial, interrupted, disconnected and resumed captures. Investigate price-jump and gap diagnostics against independent evidence. The 5% jump check is a screening heuristic within chunks and R1 replay applies its own tests.
- Use fresh private folders after an identity, evidence revision or settings change. Preserve any mismatched raw bytes. The R1 JForex orphan and exclusion limitations are documented in the implementation report. Any patch to the shared exporter requires separate review.

Hosted Windows and synthetic tests establish launcher behavior only. Verify owner Windows desktop operation, XM connectivity and Dukascopy connectivity independently. Keep provider qualification and Phase 04 out of this handoff.
