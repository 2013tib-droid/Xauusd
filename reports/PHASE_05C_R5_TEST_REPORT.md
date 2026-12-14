# Phase 05C-R5 test report

Run from the candidate checkout with the pinned workflow dependencies and a
built dashboard.

```sh
PYTHONTZPATH='' PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/ scripts/test_phase_02b_alt2.py
PYTHONPATH=. python scripts/qualify_phase_05c_r5.py blocked
PYTHONPATH=. python scripts/qualify_phase_05c_r5.py deterministic
PYTHONPATH=. python scripts/qualify_phase_05c_r5.py latency
```

The hosted workflow checks all 873 pinned R4 identities and runs the five
historical tests separately on pinned R3 with the unchanged independent
test source. The candidate delta adds 14 cases. Five of these tests run
with identical assertions on pinned R4 and R5. R4 fails the expected
checks for bounded blocked recovery, poll validation, existing-handle
attestation, missing latency breakdown and false clock latching. The
intermittent R4 latency finding remains an observed deadline miss from
independent QA. The R4 regression verifies missing attribution rather than
requiring that intermittent miss to recur.

The workflow also exercises partial, malformed and oversized IPC frames,
IPC deadline pressure, blocked foreground and recovery, slow reads,
clock steps, restart exhaustion and rolling cooldown, storage pressure and
`SQLITE_FULL`, replay and API isolation. The dashboard checks include the
13 unit tests, parity, and three Chromium flows. All checks use a synthetic
read-only SDK or fixture data.

The artifact `phase-05c-r5-<candidate-sha>` includes
`phase-05c-r5-head.txt` and `phase-05c-r5-junit.sha256`, which names and hashes
`phase-05c-r5-regression.xml`, `phase-05c-r3-characterizations.xml` and
`phase-05c-r4-delta.xml`. The first XML is the candidate regression, the
second is the five passing historical cases and the third is the five
intentionally failing pinned-R4 comparisons. Collection lists and workload
JSON Lines are uploaded with the XMLs. Use the artifact from the push run
whose `head_sha` and embedded head file equal the candidate SHA.
