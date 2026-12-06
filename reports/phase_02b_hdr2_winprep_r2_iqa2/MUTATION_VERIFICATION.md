# Mutation verification: HDR2 WINPREP R2, second independent QA pass

Candidate `65ab0920492d1e26d9021d6920da52a74124e404`. Every mutant is a single exact-string edit, or a set of them, applied in a disposable detached worktree of the candidate. Each edit must match exactly once, otherwise the runner aborts. The edit is reverted after each mutant, and each run ends with `restored clean: True`. A suite **KILLS** a mutant when at least one of its tests fails.

* Runner: `scripts/winprep_r2_iqa2/mutation_iqa2.py`. The exact old→new patterns are in its `MUTANTS` list.
* Raw output:
  * `evidence/07b_mutation_iqa2.txt`: full run, test files at QA commit `8386a47`.
  * `evidence/07c_mutation_targeted_rerun.txt`: targeted rerun with the final test files; it supersedes 07b for M14, M14+R, M14+A, P-recovery and P-intent, and adds P-intent+V.
  * `mutation_results.json`: the same data, machine-readable.
* Before mutating, every run checked that all suites pass unmutated (`baseline … all survived`).

Suites:
* **dev:** `scripts/winprep_iqa/test_adversarial.py`, `scripts/windows/test_winprep.py`, `scripts/test_phase_02b_hdr2.py`, `scripts/test_phase_02b_hdr2_r1.py`, `scripts/winprep_r2/test_r2.py`.
* **R1 IQA:** the imported `scripts/winprep_r1_iqa/test_independent_r1.py`. Note that it differs from `93d3c7a` in 16 lines.
* **named:** the two tests the R2 handoff names for the M12/M14 pairs.
* **mt5 / jf:** this pass's suites.

## 1. R2-specific and paired mutants

| ID | Protection removed | dev | R1 IQA | named | this pass (mt5 / jf) | First independent kill | Run |
|---|---|---|---|---|---|---|---|
| M12 | local earlier-gap check (verify_chain) | survived | survived | survived | **KILLED** | `test_new06_variant_forged_pending_for_unattempted_later_window` | 07b |
| M14 | local anchor set and value check (verify_chain) | survived | survived | survived | **KILLED** | `test_orphan_anchor_for_uncommitted_window_is_refused` | 07c |
| R | verify_retained call inside verify_chain | **KILLED** | **KILLED** | survived | **KILLED** | `test_committed_tail_deletion_is_refused[1]` | 07b |
| M12+R | M12 and the verify_retained call (handoff pair) | **KILLED** | **KILLED** | **KILLED** | **KILLED** | `test_committed_tail_deletion_is_refused[1]` | 07b |
| M14+R | M14 and the verify_retained call (handoff pair) | **KILLED** | **KILLED** | **KILLED** | **KILLED** | `test_committed_tail_deletion_is_refused[1]` | 07c |
| M12+S | M12 and only the retained committed/present set comparison | **KILLED** | **KILLED** | **KILLED** | **KILLED** | `test_new06_variant_forged_pending_for_unattempted_later_window` | 07b |
| M14+A | M14 and only the retained anchor comparison | survived | **KILLED** | **KILLED** | **KILLED** | `test_partial_tail_deletion_is_refused[anchor]` | 07c |
| S | retained committed/present set comparison | **KILLED** | **KILLED** | **KILLED** | survived | `test_middle_receipt_removed_is_refused_everywhere` | 07b |
| A | retained anchor comparison | survived | survived | survived | survived | `—` | 07b |
| P-create | ledger opened create-on-missing | **KILLED** | survived | survived | **KILLED** | `test_damaged_or_missing_ledger_is_refused_and_never_recreated[deleted]` | 07b |
| P-init | initialization refuses a ledger with history or intent | survived | survived | survived | **KILLED** | `test_deleted_export_folder_with_retained_ledger_never_reacquires` | 07b |
| P-scope | ledger scope binding | survived | survived | survived | **KILLED** | `test_ledger_scope_bound_to_destination` | 07b |
| P-heads | ledger generation and head chain | survived | survived | survived | **KILLED** | `test_substituted_head_is_refused` | 07b |
| P-receipt | receipt equals latest committed generation | survived | survived | survived | survived | `—` | 07b |
| P-recovery | recovery re-verifies committed evidence before completing an intent | **KILLED** | survived | survived | **KILLED** | `test_pending_present_while_committed_evidence_missing_is_refused[True-snapshot-only]` | 07c |
| P-intent | commit_attempt intent conflict | survived | survived | survived | survived | `—` | 07c |
| I-journal | JForex reader treats a request stage as requiring the store | survived | survived | n/a | **KILLED** | `test_store_damage_is_refused[store-deleted]` | 07b |
| I-record | JForex reader committed record equality | **KILLED** | survived | n/a | **KILLED** | `test_store_damage_is_refused[head-substituted]` | 07b |
| I-extra | JForex reader unexpected retained records | survived | survived | n/a | **KILLED** | `test_store_damage_is_refused[foreign-record]` | 07b |
| J-store | Java: store required once request.txt exists | survived | n/a | n/a | **KILLED** | `test_store_damage_is_refused[store-deleted]` | 07b |
| J-extra | Java: unexpected retained records | survived | n/a | n/a | **KILLED** | `test_store_damage_is_refused[foreign-record]` | 07b |
| J-present | Java: committed hour must keep receipt, seal and CSV | survived | n/a | n/a | survived | `—` | 07b |
| J-precheck | Java: up-front plain 'interrupted' check (NEW-03) | survived | n/a | n/a | survived | `—` | 07b |
| J-archive-all | Java: every archive containment layer (NEW-03 fully reverted) | survived | n/a | n/a | **KILLED** | `test_symlinked_interruption_archive_is_refused_before_moving_staging` | 07b |
| P-intent+V | commit_attempt intent conflict and the recovery pending-digest check (verify_retained) | survived | survived | survived | **KILLED** | `test_pending_rewritten_after_its_intent_was_registered_is_refused` | 07c |

## 2. Conclusions

1. **M12 is not redundant.** All three non-QA suites miss it. This pass kills it by committing a forged, unregistered TIMEOUT pending for the never-attempted window 4, behind a partially acquired window 1. `m12_consequence.py` (`evidence/10_m12_consequence.txt`) shows the effect:
   * **Candidate:** both resumes are refused, with 0 calls. `verify_chain` refuses.
   * **M12 mutant:** `verify_chain` **accepts** the chain containing the forged window, and each resume makes 2 provider calls and ends `CAPTURE_FAILED`.

   The retained ledger cannot catch this, because recovery itself committed the forged pending into the ledger (NEW-06). The handoff's "equivalent/redundant" classification is therefore wrong (IQA2-01).
2. **M14 is sole-guard for one strictness property:** an orphan `.chain` anchor for a window with no receipt and no commitment. `verify_retained` iterates receipts only. No evidence is lost when M14 is absent. The next commit of that window overwrites the anchor.
3. **Removing both enforcement layers is always detected.** M12+R, M14+R, M12+S and M14+A are killed by independent tests: R1 IQA, named, and this pass. The developer suite misses M14+A.
4. **Redundant survivors:**
   * **P-receipt:** covered by the marker and anchor value checks.
   * **P-intent:** covered by the `verify_retained` pending-digest check. The pair P-intent+V is killed.
   * **A:** 2-of-3 with M14 and the receipt checks.
   * **J-present:** a deleted artifact is still refused with 0 calls, through a later generic read.
   * **J-precheck:** `SecureDirectoryStream` and `checkDirectory` still refuse on Linux. On Windows there is no `SecureDirectoryStream`. The candidate's hosted junction job is green, but this pass did not isolate which Java layer refused there (**NOT VERIFIED** per layer).

   J-archive-all is killed.
5. **Gaps in the developer suites:** P-init, P-scope, P-heads, I-journal, I-extra, J-store, J-extra and J-archive-all are killed **only** by this pass's suites. J-archive-all is also caught by the candidate's separate `ArchivePathProbe` Java run in CI. A regression in any of the others would pass the developer suites.

## 3. R1 runner (M01–M21) re-run on R2

`scripts/winprep_r1_iqa/mutation_python.py` from the R1 IQA, run against R2. "independent" means the imported R1 IQA suite.

```
M01 IQA-01 mt5_history_export.py        dev=KILLED   independent=KILLED
M02 IQA-01 mt5_history_export.py        dev=survived independent=KILLED
M03 IQA-01 mt5_history_export.py        dev=KILLED   independent=KILLED
M04 IQA-01 mt5_history_export.py        dev=KILLED   independent=KILLED
M05 IQA-01 winprep.py                   dev=KILLED   independent=KILLED
M06 IQA-02 winprep.py                   dev=KILLED   independent=survived
M07 IQA-02 winprep.py                   dev=survived independent=KILLED
M08 IQA-02 winprep.py                   dev=KILLED   independent=survived
M09 IQA-02 winprep.py                   dev=survived independent=KILLED
M10 IQA-03 winprep.py                   dev=survived independent=KILLED
M11 IQA-04 mt5_history_export.py        dev=KILLED   independent=KILLED
M12 IQA-04 mt5_history_export.py        dev=survived independent=survived
M13 IQA-04 mt5_history_export.py        dev=KILLED   independent=KILLED
M14 IQA-04 mt5_history_export.py        dev=survived independent=survived
M15 IQA-04 validate_broker_history.py   dev=KILLED   independent=KILLED
M16 IQA-05 mt5_history_export.py        dev=KILLED   independent=KILLED
M17 IQA-05 mt5_history_export.py        dev=KILLED   independent=KILLED
M18 IQA-05 mt5_history_export.py        dev=KILLED   independent=KILLED
M19 IQA-06 hdr2_evidence.py             dev=KILLED   independent=KILLED
M20 IQA-06 hdr2_evidence.py             dev=survived independent=KILLED
M21 IQA-06 mt5_history_export.py        dev=survived independent=KILLED
```

The result matches the developer's report. M12 and M14 are the only mutants that survive both suites; section 2 resolves them.
