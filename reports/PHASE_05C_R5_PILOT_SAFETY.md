# Phase 05C-R5 pilot safety

**Pilot readiness remains NO-GO.** The candidate is for Delta Independent QA.
There is no pilot or terminal execution in this change. Batch facts, candles,
corrections and recovery coverage remain diagnostic and unqualified.
Publication and replay preserve the batch-to-execution isolation boundary.

Independent QA should confirm the five finding dispositions and the exact
hosted artifact identity. A separately authorized pilot also requires native
Windows process lifecycle checks with a dedicated demo terminal, verification
of account and terminal trading guards, independent UTC qualification, and
representative SDK, storage, WAL, abrupt-restart and replay measurements on the
target host. Linux synthetic data and projected storage rates do not establish
any of those gates.

A lost terminal session, expired foreground capture window, breached backlog
threshold or unavailable storage headroom ends the collector with a failure
result. Record the failure and verify the journal before handoff. Allow only
a fresh attested publisher to resume a pilot journal. Operating the terminal,
restarting capture for a pilot, and permitting use of its outputs each require
the applicable owner authorization.
