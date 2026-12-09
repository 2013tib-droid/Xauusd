# Phase 05C-R5 architecture decision

Use a single MT5 SDK process with a bounded fail-stop policy for the diagnostic
collector. MetaQuotes describes its Python package as communicating with the
terminal over IPC. The collector initializes one terminal, selects a symbol,
and checks the terminal, account and external Python trading block. The
documentation provides no guarantee that two Python sessions can share a
terminal with independent shutdown, terminal selection, or failure domains.
A second effective data source would also need to prove identity, time, and
read equivalence. Linux synthetic workers cannot establish those properties.
[MetaQuotes Python integration](https://www.mql5.com/en/docs/python_metatrader5) · [Initialize](https://www.mql5.com/en/docs/python_metatrader5/mt5initialize_py)

Foreground runs first. A recoverable recovery error stays in recovery
accounting. A recovery error that destroys the shared terminal session records
the failed recovery and a durable collector fault, then stops before worker
restart, backoff or cooldown can delay another foreground read. A hung
foreground request is aborted and records incomplete coverage without cursor
or seal advancement. The foreground watchdog uses supervisor monotonic time
since the last committed batch with a separate initial grace period. SQLite
lock acquisition is bounded to 100 ms on the spawned collector path. System
suspension and stalled filesystem writes can postpone detection until control
returns. A completed transaction that overruns the deadline is recorded as an
operational breach and stops further publication.

At 1 Hz the maximum permitted gap between successful foreground commits is
2.0 s. One nominal period plus a full period for scheduling, SDK delivery and
publication gives a conservative stop threshold for the synthetic workload.
The operational threshold is max(2 s, 1.5 poll intervals) and the initial
grace is max(3 s, the operational threshold) after the terminal and journal
are ready. Startup allows the existing two-second capture horizon and
whole-second windows to yield a first request. The event-time cursor has its
own 10 s warning and 300 s stop. The latter accommodates bounded restart
catch-up and the aged independent test seed.

One supervisor owns journal publication. SQLite's immediate write transaction
serializes policy activation, checkpoint validation, epoch handoff, input
append and derived writes. A fresh verified challenge claims a monotonic
writer epoch. Other handles must attest to take ownership. Merely refreshing
a checkpoint cannot restore an old writer. A SQLite protocol trigger fences
connections running the old schema-facing code after enabling the policy.
Replay builds a separate staging journal and cannot impersonate a protected
publisher.
