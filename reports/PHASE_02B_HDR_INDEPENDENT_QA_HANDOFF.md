# Phase 02B-HDR independent QA handoff

The candidate is the branch commit containing this handoff, the evidence directory and the dedicated workflow. Identify it with `git log -1 --format='%H %P' -- reports/PHASE_02B_HDR_INDEPENDENT_QA_HANDOFF.md` on the recovery branch. Compare the exact commit to base `36eb0d48bc1be9531a24475f4443a76b638bd055`, with base parent `41931c4adb58baa4f4113821d7865f4b6c14b573` and main ancestor `d12e5e8bf9efb8ba19cb4dfa8991473a31000eae`. The starting checkout was clean. No standalone roadmap file was found in the Phase 02B or SQ-R tree, and GitHub issue search returned no roadmap match. Phase boundaries and acceptance criteria were taken from the versioned runbooks and handoffs. Base selection followed the latest Phase 02B EV-R2 and ALT2-Q qualification evidence. The existing regression script pins runtime baseline `6410c619bb7219bf0172dfec108078dfc139a9c1`.

Diff scope comprises `scripts/qualify_phase_02b_hdr.py`, `scripts/test_phase_02b_hdr.py`, the existing tick diagnostic's missing-archive count and EV R2 shared-date alignment fix, `.github/workflows/phase-02b-hdr.yml`, the five HDR reports and `reports/phase_02b_hdr/`. Obtain the exact list with `git diff --name-status 36eb0d48bc1be9531a24475f4443a76b638bd055 HEAD`. The separate SQ-R branch diverges from this evidence base at ALT. Its M1 conflict correction was tested in a detached worktree at `c4a91cc7a00cdb2ddd37e1dc0f47eb2e8e52e59d` using the same November archive, with its three regression tests passing. The branch was inspected after baseline selection. HDR leaves its candidate and runtime baseline intact. No protected branch was checked out or targeted by a write. Verify `codex/phase-05c-r3-operational-reliability` independently at `0bcc8e0b2422cce642563644fcc24df8ac2c3e3c`.

## Engineering reproduction

Linux, Python 3.12.14, Node 24.22.3, dependencies from the unchanged `requirements-data.txt`. CI specifies Python 3.12 and Node 22. The base regression run reported 161 passing Python tests, successful JS/Python parity across 9 cases and 487 fills, byte-identical fixture rebuild and successful static Pages build. Focused pipeline slices passed 12, 6 and 14 tests, with overlap in the total. The ALT2, EV R2 and HDR suites passed 56 tests combined, including six new tests. Existing warnings concern Pandas deprecations.

```bash
git switch codex/phase-02b-historical-data-recovery
python -m venv /tmp/hdr-qa-venv
source /tmp/hdr-qa-venv/bin/activate
python -m pip install -r requirements-data.txt
bash scripts/test_phase_02b_sq.sh
python -m pytest -q scripts/test_phase_02b_alt2.py scripts/test_phase_02b_ev_r2.py scripts/test_phase_02b_hdr.py
(cd reports/phase_02b_hdr && sha256sum -c SHA256SUMS)
git diff --check 36eb0d48bc1be9531a24475f4443a76b638bd055 HEAD
git status --porcelain
git ls-remote origin refs/heads/codex/phase-05c-r3-operational-reliability
```

Reproduce private datasets using the [acquisition commands](PHASE_02B_HDR_ACQUISITION_REPORT.md). Treat a changed publisher ZIP as a new source snapshot. Preserve both sets of hashes. Record the CI run and conclusion against the exact candidate SHA using GitHub Actions. The workflow runs on pushes to the HDR branch. Independent review is pending. [Workflow](https://github.com/2013tib-droid/Xauusd/actions/workflows/phase-02b-hdr.yml)

The separate SQ-R comparator may be repeated using a detached worktree and a separate private root containing copies of the raw archives and raw manifests.

```bash
git fetch origin refs/heads/codex/phase-02b-sq-r
git worktree add --detach /tmp/hdr-sq-r c4a91cc7a00cdb2ddd37e1dc0f47eb2e8e52e59d
sq_data=$(mktemp -d /tmp/hdr-sq-data.XXXXXXXX)
mkdir "$sq_data/manifests"
cp -a "$private/raw" "$sq_data/"
cp -a "$private/manifests/raw" "$sq_data/manifests/"
(
  cd /tmp/hdr-sq-r
  python -m pytest -q tests/data_pipeline/test_sq_r.py
  python -m scripts.qualify_histdata_pilots --data-root "$sq_data" --output "$sq_data/evidence" --month 2026-11 --kind m1
)
```

## Independent verification

1. Recheck base ancestry, protected ref, exact candidate diff, clean status and the raw-data commit guard.
2. Reacquire or use a licensed private copy of each pinned snapshot. Verify byte sizes and SHA-256 values, repeat the UTC audits, compare logical hashes and explain changed inputs or outputs.
3. Verify the November extent, the raw-versus-normalized conflict count, source sequence and potential carry-forward cases, M5/M15 closed-bucket availability, and rejection of accepted exports.
4. Repeat the cross-publication overlap and discrepancies. Verify an independent broker/feed's identity and exact quote timestamp against any material price disagreement before closing G07.
5. Require dated session/maintenance/holiday evidence and rights documents before setting any missing ratios or promoting a dataset. Recheck all inherited gates before any Phase 04 approval.

## XM owner action

Use an existing authorized XM MT5 demo account for the first probe. A broker-authorized account on the intended execution server and product is needed for execution validation. Run Windows 64-bit MT5 logged in locally with automated trading disabled. In Market Watch → Symbols → Specification, record the exact XAU/USD spot gold CFD symbol and suffix, entity, server, account type, tick size, price basis and Quote/Trade schedules. Record terminal build and Max bars in chart. [Existing Windows runbook](../docs/MT5_LOCAL_DATA_PROBE_RUNBOOK.md)

```powershell
py -3.12 -m venv "$env:LOCALAPPDATA\XauusdHdrVenv"
$probePython = "$env:LOCALAPPDATA\XauusdHdrVenv\Scripts\python.exe"
& $probePython -m pip install MetaTrader5==5.0.6231
$private = "$env:LOCALAPPDATA\XauusdHdrPrivate"
New-Item -ItemType Directory -Force $private | Out-Null
icacls $private
$terminal = Read-Host "XM terminal64.exe path"
$server = Read-Host "Exact XM server"
$symbol = Read-Host "Exact spot gold CFD symbol"
$product = Read-Host "Account-type label"
& $probePython scripts/probe_mt5_history.py --terminal "$terminal" --server "$server" --symbol "$symbol" --account-type "$product" --output "$private\standard"
& $probePython scripts/probe_mt5_history.py --terminal "$terminal" --server "$server" --symbol "$symbol" --account-type "$product" --output "$private\jan2020" --start 2020-01-02T14:00:00Z --end 2020-01-02T15:00:00Z
Get-ChildItem $private -File -Recurse | Get-FileHash -Algorithm SHA256
```

Expect API-order CSVs and an acquisition manifest with status, counts, observed extents and hashes. The built-in windows cover March 2020, 2023, 2025 and November 30, 2026. Use additional private outputs with `--start` and exclusive `--end` for weekend boundaries, holidays and both sides of DST. Keep account numbers, credentials, terminal cache and raw files private. Obtain the broker's applicable dataset rights and effective-dated schedule. Compare raw epochs against an independent UTC event and DST anchors, then reconcile simultaneously exported M1 and ticks. After determining clock semantics and source basis, use the existing MT5 offline import and validation runbook with a matching feed identity. [Data pipeline runbook](../docs/DATA_PIPELINE_RUNBOOK.md)
