# Phase 02B-HDR2 independent QA handoff

**Independent QA pending.** Review the dedicated branch against base `7760a1c0cb155641b3e9a9c0a2d8b46e581ed6f8`. Resolve the candidate via the branch head and confirm the exact GitHub Actions `head_sha`. The previous HDR dependency remains provisional. [Candidate history](https://github.com/2013tib-droid/Xauusd/commits/codex/phase-02b-hdr2-direct-broker/) · [Hosted runs](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-02b-hdr2.yml?query=branch%3Acodex%2Fphase-02b-hdr2-direct-broker)

```bash
git fetch origin
base=7760a1c0cb155641b3e9a9c0a2d8b46e581ed6f8
candidate=$(git rev-parse origin/codex/phase-02b-hdr2-direct-broker)
git show -s --format='%H %P' "$candidate"
git merge-base --is-ancestor "$base" "$candidate"
git diff --check "$base" "$candidate"
git diff --name-status "$base" "$candidate"
git diff --exit-code 6410c619bb7219bf0172dfec108078dfc139a9c1 "$candidate" -- xauusd web tests configs requirements.txt requirements-data.txt
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
python -m pytest -q scripts/test_phase_02b_alt2.py scripts/test_phase_02b_ev_r2.py scripts/test_phase_02b_hdr.py scripts/test_phase_02b_hdr2.py
(cd reports/phase_02b_hdr2 && sha256sum -c SHA256SUMS)
```

1. Recheck base ancestry, protected ref set, clean status, diff scope, hosted compile and exact candidate CI. Include R5.1 and all recorded QA refs in the protection check.
2. Inspect the read-only MT5 SDK surface and JForex strategy. Run the owner procedures on explicitly authorized clients. Record missing and error statuses separately from closures and independently confirm identity, epoch semantics, ordering and ties.
3. Reproduce representative private raw hashes and normalized/derived fingerprints. Audit UTC minute-boundary ownership, interruption/resume, counts on both sides of cutoffs, repeated millisecond quotes and order within ties. Compare full-run closed M1/M5/M15 with prefix runs.
4. Compare native chart bid bars with tick-derived bid bars, and cross-check a separately sourced broker window against matching timestamps and price side. Establish actual independence. Document data rights, effective-dated sessions and holidays, gaps and significant differences.
5. Require full-period G01–G10 evidence and existing accepted-export preflight before signing historical acceptance or authorizing Phase 04. Record the verdict independently. [Gate matrix](PHASE_02B_HDR2_QUALIFICATION_REPORT.md) · [Owner runbook](PHASE_02B_HDR2_OWNER_RUNBOOK.md) · [Protected refs](phase_02b_hdr2/repository_state.json)
