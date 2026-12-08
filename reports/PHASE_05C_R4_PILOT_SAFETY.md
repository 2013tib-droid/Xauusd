# Phase 05C-R4 diagnostic pilot safety

The batch entry point accepts demo account mode only. The account guard checks
the terminal's Python trading block and account identity. Worker operations
are connection, bounded data reads, reconciliation and close. The dashboard
and execution eligibility are outside the batch path.

## UTC and operator recovery

The observation is an HTTP Date from Google's `www.google.com/generate_204`
endpoint, obtained with a direct HTTPS request using platform trust roots,
hostname verification and a fresh random query value. A qualifying response
has status 204, a single parseable UTC Date and no Age header. TLS session
integrity and a fresh request are part of the replay protection. The journal
also rejects reused observation challenges. Local code, trust roots,
unintercepted TLS, Google infrastructure and the workstation monotonic clock
are inside the trust boundary. HTTP Date is server response metadata with
one-second granularity. Its suitability as a time reference is an explicit
operator qualification requirement.

Acquisition includes DNS, TLS and request time up to 500 ms measured by the
supervisor. The sample centers the Date second and associates it with the
monotonic midpoint. The agreement allowance includes ±500 ms quantization,
half the elapsed acquisition time and a provisional ±250 ms for provider
error. Monotonic freshness expires 15 s after receipt, including SDK
startup, journal open and launch-side processing before acceptance. The
supervisor acquires the sample after interpreter startup, eliminating a
caller-to-process timestamp handoff. Lack of usable evidence stops the
collector. This startup contract does not continuously measure UTC and
cannot detect equal drift in the independent reference and host at startup.

Across the session, wall time must stay within +2 s and −250 ms of the
monotonic expectation from both the initial and adjacent samples, with
monotonic and wall regressions rejected. Small legitimate slews may accrue
within this envelope. Larger accumulated adjustments interrupt capture and
require inspection and a fresh launch. A poisoned accepted timestamp may
prevent reuse until independently verified time reaches it. Keep the journal.
Follow the Windows deployment procedure before any separately authorized test.

## Process and storage limits

A rolling 60-second window counts transport, protocol and fatal connection
failures. Backoff rises as 1, 2, 4 and 8 seconds within the four-failure
window. Once four failures are recorded, the supervisor waits until both the
oldest failure ages out and the current backoff expires. A spawn does not
restore the failure budget. A successful read indicates current service,
and a full healthy window restores the allowance. A manual supervisor
restart starts a new window and requires UTC evidence again. Avoid external
automatic relaunch loops. The recovery cursor and interval eligibility remain
on disk. The actual SDK timeout counts as provider work when its recovery
failure is committed. Shutdown cancellation and budget deferral do not.

Capture checks minimum disk availability and total DB/WAL/SHM usage before
admission and before data publication. A 128 MiB working reserve is held
against each threshold. The replay CLI checks free space for two source
journal footprints and that reserve before building a temporary artifact.
These checks are estimates on a dedicated single-writer pilot volume.
SQLite errors fail closed if another writer or process takes space. No
destructive retention is implemented. Production payload reduction,
retention policy and capacity planning remain separate.

## Readiness boundary

Native Windows readiness and Job Object behavior, actual MT5 connectivity,
actual tick completeness, UTC source and market-data provider qualification,
historical validation, Owner UAT, production readiness, power-loss durability
and profitability remain **NOT VERIFIED**. Neither an independent approval
nor a pilot launch is part of this candidate.
