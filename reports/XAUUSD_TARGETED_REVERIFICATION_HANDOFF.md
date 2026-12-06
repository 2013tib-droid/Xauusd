# Request for targeted independent re-verification

Review only the changed stop execution, observed publication and CI/governance paths on the pinned candidates listed in the remediation report. Use the independent coordinated QA originals at `b8dac936830c005d0804c2db41643f8bb2b672de` and evidence at `fe2625a5594961993d64a9492b071ec2c047335a` as the comparison.

1. Reproduce the five failures on the research baseline. Check the same five passing with ordinary marker handling at the corrected pin. Inspect bid/ask symmetry, gaps, ambiguous ordering, incomplete bars and availability ordering. Verify the late-stop label and that delayed favorable data cannot fill a target.
2. Review anchor provenance and each commit boundary. Inject loss of either durable store, including the window after successful CAS and before SQLite commit. Check the same-checkpoint close fence, stale process and old API receipt. Verify that a missing provider cannot open an observed journal. Report synthetic results and native assumptions separately.
3. Confirm the promoted suites, the 18 research and 21 realtime mutation results, original archived 292 assertions, dense fixtures and exact component hashes. Check the protected engine, registry and frozen owner directive.
4. Verify the refreshed PR #11 merge parents and hosted checks against the current base. Inspect the workflow-only bootstrap, Pages implications and owner-controlled protection. Repeat only topology checks that moved.
5. Carry R51-IQA-01/02/03 as independently closed. Keep DC-IQA-01 open for target Windows/MT5 evidence with the 150 ms fail-closed stop. Carry 03BC-06 as partial/deferred and preserve the existing historical, native and operational gates.
