# DC-IQA-01 controlled same-host comparison — predeclared protocol

Written and committed to the scratch evidence before the first trial ran.

- Arms: **B** = R5.1 collector baseline `69b45062ebb8b615b46f200c28a078e71b4e503c` (the tree that produced
  the prior independent 3/7,642 observation). **C** = collector contract candidate
  `a417d0cb0945ba11b04ba76b96ef78ad89a9e318` (collector implementation byte-identical to
  `6e2608d3606c370e38e149f414faf08a1bebf0f1`).
- Workload (identical for both arms): `trial_case.py` in this directory, a verbatim copy of the
  candidate's `scripts/collector_timing_case.py` (itself the former
  `test_in_deadline_recovery_latency_must_not_exhaust_worker_restarts`): 400-interval recovery
  backlog, 130 ms synthetic SDK recovery read, 30 ms per RECOVERY commit, 25 s session cap,
  real spawned SDK worker under `SupervisedBatchAdapter`, fixed 150 ms recovery deadline.
- Host: one Linux container, 4 vCPU, no cgroup CPU quota file; same Python 3.13 venv with the
  pinned requirements; same tmpfs-backed pytest temp directory. Both arms share the host
  concurrently with identical exposure because trials alternate.
- Design: paired trials. Each pair runs B and C back-to-back in an order drawn from
  `random.Random(20261206)`. Conditions:
  - **L** (loaded): 20 pairs while the independent mutation harness runs concurrently
    (2 parallel jobs of pytest; CPU + SQLite I/O), the same class of load that produced the first
    archived miss.
  - **I** (idle): 20 pairs after the harness has finished.
- Primary metrics per arm and condition: failed sessions (collector returned False or recorded
  `SDK_TIMEOUT`), recovery calls, deadline misses (`sdk_deadline` log records with recovery=True),
  successful recovery-call total latency p50/p99/max and worst margin to 150 ms, from the runtime's own
  DEBUG `sdk_latency`/`sdk_deadline` records.
- Decision rule (fixed in advance): the comparison can show only whether the candidate changes the
  Linux synthetic tail. **DC-IQA-01 stays OPEN regardless of outcome** unless target-host
  (Windows/MT5) recovery-latency evidence exists, which this audit cannot produce. Report as
  IMPROVED if C has fewer misses and a lower p99 in both conditions, REGRESSED if C has more misses
  or a higher p99 in both, otherwise NO CONCLUSIVE DIFFERENCE. No trial is excluded or re-run.
  The 150 ms deadline and single-timeout fail-closed session stop are not modified.
