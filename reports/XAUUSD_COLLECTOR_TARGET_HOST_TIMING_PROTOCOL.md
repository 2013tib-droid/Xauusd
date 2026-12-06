# DC-IQA-01 target-host timing protocol

Preparation only. Reserve the owner’s Windows pilot host for this comparison after scope approval. Reuse Claude’s independent integrity and cloud timing evidence when available. This campaign answers whether the actual deployment host can sustain the approved deadline under representative load.

| Role | Immutable SHA |
|---|---|
| Baseline (independent DC-IQA-01 reproduction) | `69b45062ebb8b615b46f200c28a078e71b4e503c` |
| Timed candidate (collector contract pin) | `a417d0cb0945ba11b04ba76b96ef78ad89a9e318` |
| Timing remediation implementation comparator | `6e2608d3606c370e38e149f414faf08a1bebf0f1` |
| Historical characterization only | `9023a40e7ade3d7e21275eb884609c2fd724f1b2` |

The remediation-to-contract diff adds the handoff module, its test and CI; the timed collector/worker path carries over. The baseline had 3/80 failed sessions and 3/7,642 call misses on 4 vCPU Linux; earlier candidate characterization had 58/2,606 misses across 80 trials under a 2 vCPU cloud limit. These are contextual figures. [Baseline IQA](https://github.com/2013tib-droid/Xauusd/blob/7428e8467bc20074aa76d17fb9c7afaa684e6bdf/reports/XAUUSD_DASHBOARD_COLLECTOR_INTEGRATION_IQA.md) · [Timing remediation](https://github.com/2013tib-droid/Xauusd/blob/d9eb9f62e283f27d42312305cae68b0e4481f1e1/reports/XAUUSD_COLLECTOR_TIMING_REMEDIATION.md)

## Target-host schedule and reproducibility

- Pin identical Windows build, physical host, power plan, Python x64 interpreter and wheel set, environment variables, NTFS drive, available memory, time policy and log verbosity. Use one run at a time, host plugged in, consistent affinity and effective CPU quota. Use the same four logical processors if available, no dynamic quota, and verify the runner/worker/stressor affinities. If fewer cores, predeclare the actual fixed mask and label the strata accordingly. Record CPU model, logical cores, topology, CPU frequency/thermal and background load. A materially changed host invalidates the affected matched pair, retained as such.
- Use 80 matched pairs, 160 fresh sessions: 15 idle, 20 with two normal-priority spin workers, 20 with four, and 25 mixed with two spin workers and one synchronous SQLite writer on the journal volume using its own database. Fix the pair schedule and alternating AB/BA order with seed 150; randomize the stratum order from the exact multiset above, run a 10-second stress warmup and leave 10 seconds between sessions. Document actual background load, by stratum. Use a fresh journal and process for each trial; retain original failures. Recreate the shared workload once from the candidate’s `scripts/collector_timing_case.py`; hash it and use identical bytes for both refs. The script seeds 400 one-second intervals, uses 130 ms synthetic SDK reads and adds 30 ms after RECOVERY append on a 25 s timer. Do not swap in the Linux shell campaign or an MT5 feed.
- A target-host mixed-load driver can use this exact Python snippet in its own working directory on the tested volume, with a fresh file per trial. Launch each spin worker with `python -c "while True: pass"`. Apply the same Windows affinity mask and Normal priority to the harness process and stressors, confirm spawned worker affinity, then terminate only the recorded stressor PIDs at each trial end.

~~~python
import sqlite3
db = sqlite3.connect("timing-load.sqlite")
db.execute("PRAGMA journal_mode=DELETE")
db.execute("PRAGMA synchronous=FULL")
db.execute("CREATE TABLE IF NOT EXISTS load (id INTEGER PRIMARY KEY, payload BLOB)")
while True:
    with db:
        db.execute("INSERT OR REPLACE INTO load VALUES (1, zeroblob(4096))")
~~~

From the respective clean pinned worktree, with $case the absolute shared test file and $trial a new private trial directory on the measured volume:

~~~powershell
$env:PYTHONPATH = (Get-Location).Path
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = '1'
$env:PYTHONTZPATH = ''
git rev-parse HEAD
powercfg /GETACTIVESCHEME
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
& $py -m pip freeze
Get-FileHash -Algorithm SHA256 $case
& $py -m pytest -q $case -p no:cacheprovider --basetemp (Join-Path $trial 'tmp') --log-file (Join-Path $trial 'timing.log') --log-file-level=DEBUG *> (Join-Path $trial 'pytest.txt')
$code = $LASTEXITCODE
Set-Content -LiteralPath (Join-Path $trial 'exit.txt') -Value $code
~~~

Retain environment and sampler sidecars, journal/guard evidence, stderr, logs and exact command. A pass without usable per-call logs is invalid for acceptance. Verify the first paired session on each pin yields parseable results before committing the time for all pairs; retain both as the first registered pair if the setup is unchanged. Confirm no network access or MT5 client involvement. Allow ~2–3 hours bench time and 1–2 hours setup/analysis, assuming 25 seconds active plus process startup, warmup and cooldown; reserve 5 GiB of private SSD workspace and remeasure retained log/journal size after the first pair.

## Metrics and predeclared gates

Record by pin and stratum: session starts, completions and failed/inconclusive counts, recovery calls attempted/accepted, misses, effective deadline (including shorter remaining capture budget), first failure and retry/restart count. Count one miss per original request, linked by session, generation and request ID or log sequence; reconcile `sdk_latency`, `sdk_deadline`, RECOVERY and FAULT rows. Classify worker, serialization, observation/wakeup and publication components. Publish successful call p50/p95/p99/max, threshold margin and ECDF per stratum, plus timeout-censored counts and elapsed times at observation separately. Include paired session difference and exact binomial 95% intervals by session; call rates are descriptive because calls cluster in sessions and stops truncate exposure.

- **Hard integrity:** reject late/equality or stale response, retain 150 ms hard ceiling, stop generation once with SDK_TIMEOUT → RECOVERY_SESSION_LOST, leave pages/cursor/seal untouched from that failed read and refuse unsafe replay. Use Claude’s verified deterministic timeout/fencing and R51 evidence on unchanged paths. An unexplained integrity violation blocks release even if timing looked good.
- **Proposed availability gate for owner approval before sampling:** all 80 candidate sessions valid, zero deadline misses and zero timing-triggered stops in all strata; successful candidate p99 ≤145 ms per stratum and no accepted result at or past its effective deadline. Flag workload underdelivery, zero-call sessions, missing records or analyzer discrepancies as inconclusive. Require baseline/candidate denominator accounting and publish any candidate tail regression. Zero of 80 still gives a one-sided 95% upper session-failure bound around 3.68%; it cannot justify a 1% session failure promise. If both arms pass, report host readiness evidence without claiming a measured remediation effect.
- **Native recovery evidence** is a separate, short read-only demo scope on the approved feed, after review. Collect real recovery reads through the same supervised path with an approved bounded instrumentation procedure. Capture representative window sizes, active session, raw sizes, attempts and same timing splits. Proposed screening target is ≥100 attempted real recovery calls across ≥3 preapproved representative windows, zero misses or failed sessions, p99 ≤145 ms; obtain the approved native harness and authorizations before measuring. An empty response/partial window does not establish complete feed coverage. The synthetic campaign cannot close native availability. A stop makes any subsequent pilot window inconclusive and is carried into review; keep the deadline and stop policy.

No timing trials were run for this preparation.
