# XAUUSD QuantLab — engineering release gate matrix after coordinated delta IQA (Track E)

> **Ringkasan (ID).** Kandidat terintegrasi `98950e3` setara byte demi byte dengan komponen riset dan realtime. Engine terlindungi tidak berubah, paritas JS↔Python dan registry tereproduksi, karantina dataset lulus, dashboard sintetis *fail-closed*, dan CI hosted hijau pada SHA persisnya. Namun kesiapan merge **NO-GO** karena alasan tata kelola, bukan kode: main tidak diproteksi, tidak ada *required check*, workflow provenance belum ada di main, dan PR #11 hanya hijau di *head*-nya. Basis PR #11 tertinggal 14 commit, dan parent merge hosted-nya tertinggal 7 commit dari main saat ini. Semua gerbang operasional tetap tertutup.

## 1. Integrated candidate `98950e3d194cbbfce5953ae4b4951ae242cf2d30`

| Check | Method | Result |
|---|---|---|
| Ancestry | `merge-base --is-ancestor 12db284 98950e3` | Descends from the previous integration pin. It is not a descendant of the component pins (cherry-picked). |
| Research equivalence | Tree hash per path vs `7888e6d` | `xauusd/research`, `configs/phase_03c.v2.json`, `reports/phase04_refreeze` and `tests/test_phase_03bc_completion.py` are identical |
| Realtime equivalence | Tree hash vs `625e4f0` | `xauusd/realtime`, `tests/realtime` and `tests/independent/phase05a_v2` are identical |
| Collector | Tree vs `a417d0c` | Only `market_data/v2_handoff.py` is present (identical). The 05C collector is **not** in the integrated pin. |
| Protected engine paths | `git diff 0875b37 -- xauusd/engine.py web/tests web/js/engine.js`; engine vs approved `355673b9` | Unchanged, equal to the approved engine |
| Python/JS parity | `node web/tests/parity.mjs` | 9 cases, 420 trades, 30,000 bars, plus 48 manual, 14 invalid-config, 2 annualization and 4 precision cases |
| Registry reproducibility | Three processes, `PYTHONHASHSEED` 0/4242/99 | Byte-identical, `5dadd602…6b3173`. `sha256sum -c` OK for all 3 artifacts. |
| Dataset quarantine | `scripts/check_dataset_commit.py` | Pass |
| Research/realtime compatibility | Full integrated `tests/` | **1,187 passed, 3 xfailed** (local and hosted) |
| Synthetic dashboard fail-closed | Local rerun of the hosted dashboard job: v2 mock replay of 23,826 events, real `create_v2_app`, Chromium `signal_browser` | 13/13 frontend tests and Chromium signal-state and snapshot checks pass. The API without a writer session withholds observed eligibility. |
| Hosted CI on exact SHA | [47660089303](https://github.com/2013tib-droid/Xauusd/actions/runs/47660089303), `head_sha=98950e3…` | `synthetic` success (1,187 passed, 3 xfailed, parity, registry, `SHA256SUMS`, tree equivalence) and `dashboard` success |
| Inherited strict xfails | `tests/phase02b_int_iqa` | 3 strict xfails: INT IQA-F01 (`reconcile` TypeError on JSONL), IQA-F02 (XM real_volume `0` vs `0.0`) and IQA-F03 (empty BI5 → EOFError). They are unchanged, belong to the INT path (not INT-CAL F01) and are owned by PR #11/INT. **Disposition: carried, not regressed, not closed by this delta.** |

Component hosted runs (exact head SHA, conclusion success): research [47659647402](https://github.com/2013tib-droid/Xauusd/actions/runs/47659647402), realtime [47659881966](https://github.com/2013tib-droid/Xauusd/actions/runs/47659881966), collector [47657538542](https://github.com/2013tib-droid/Xauusd/actions/runs/47657538542). Job logs were read via the API, and their counts match the completion report.

## 2. PR #11 (read-only inspection, 2026-12-06)

| Property | Observed |
|---|---|
| State | open, not draft, `mergeable=true`, `mergeable_state=clean` |
| Head | `55aff7269b8895f12ce781e0f8b614556e4d9c2f` (`codex/phase-02b-int-cal`) |
| API base | `e59fa052c303df62700f0585364a6100dc168bb9`, **14 commits behind** current main |
| Current main | `cde6a1bc785d5fabb6607f8dabf58505774ed855` (v1.8 log) |
| Hosted merge ref | `c60129efb8e586ab9f45e1f81b2a4eaed192c510`, parents `a3d19acd…` (first) and `55aff72…`. The first parent is **7 commits behind** main and differs from both the API base and main. |
| Current-base textual merge | `git merge-tree --write-tree origin/main 55aff72` is clean (tree `b7bfcbe6…`). `a3d19ac..main` touches only `XAUUSD_MASTER_PROJECT_LOG.md` and `web/progres.html`. |
| Head checks | `uji` success (47642120486), `INT-CAL provenance` success (47642120432), `regression` success (47642115623). `build`/`deploy` skipped. |
| Checks on merge commit | 0 check runs on `c60129e`. No hosted verification exists against the current main. |

**Distinction:** the green head checks verify the PR head (and the merge ref as of 11:07 UTC). They do **not** verify the merge result on the current main. The remaining main delta is documentation and the progress page. That makes a conflict or test change unlikely, but it is unverified, and `pages.yml` builds the site.

## 3. Branch protection and provenance enforcement

| Item | Observed via API | Status |
|---|---|---|
| `main` protection | `protected=false`. `GET …/branches/main/protection` gives 404 "Branch not protected". | **OPEN** (owner gate) |
| Rulesets | `GET …/rulesets` → `[]`. `GET …/rules/branches/main` → `[]`. | **OPEN** |
| Required checks | none | **OPEN** |
| Provenance workflow | `phase02b-int-cal.yml` exists only on the PR #11 head, not on main. Main's `pages.yml` installs only `requirements-data.txt` (RC-IQA-01 fix still in drafts #13/#14). | **OPEN** (CAL-IQA-R-01, RC-IQA-01 main adoption) |

No PR, workflow or setting was modified by this audit.

## 4. Engineering release gate matrix

| Gate | Verdict | Basis / limitation |
|---|---|---|
| Research engineering | **PASS WITH LIMITATIONS** | 13/13 archived failures accepted. Original stop cases fixed. DQA-R-01 sibling stop paths and the tick late-breach limitation remain open (MEDIUM, Phase 04 blocking). |
| Synthetic research eligibility | **ELIGIBLE WITH LIMITATIONS** | Quarantine and provenance enforced. The generator has no late or missing opening quotes. Software-correctness evidence only. |
| Realtime writer safety | **PASS WITH LIMITATIONS** | Actual SQLite writer and API verified under 36 adversarial cases. RT-DQA-01 whole-file rollback (LOW). Synthetic clocks. |
| Synthetic integration eligibility | **ELIGIBLE WITH LIMITATIONS** | `98950e3` equivalence, parity, registry, dashboard and hosted CI all verified. The collector is not integrated. |
| Collector safety | **PASS WITH LIMITATIONS** | R51-IQA-01/02/03 closed. 150 ms fail-closed stop preserved. |
| Collector availability | **OPEN** | DC-IQA-01: no target-host evidence. See the collector report §4. |
| Engineering merge readiness | **NO-GO** (governance) | Code-level candidate ready for *reviewed* integration. Blocked by: no protection or required checks, provenance and CI fix not on main, PR #11 current-base verification missing. |
| Phase 04 historical readiness | **NO-GO** | DQA-R-01 and the tick stop path, qualified data loader, historical calendar and news, 10-member DSR/PBO on market replay, protocol approval and explicit authorization |
| Native operational readiness | **NO-GO** | No native collector→writer bridge, OS clock and cross-process trusted clock unqualified, Windows/MT5 timing unmeasured, recovery capped not incremental |
| Actionable signal readiness | **BLOCKED** | All of the above, plus separate authorization. Engineering approval is not operational authorization. |

## 5. Remaining blockers (ordered)

1. Owner: apply `main` protection with required checks. Bootstrap the provenance workflow on an unrelated PR before requiring it. Adopt the RC-IQA-01 CI fix on main.
2. Refresh PR #11 onto the current main, or have GitHub recompute the merge ref, and obtain hosted checks on the current-base merge commit before any merge decision.
3. Engineering: fix DQA-R-01 and the tick late-breach path. Add regression from the independent strict xfails.
4. Engineering: external high-watermark and writer-liveness for RT-DQA-01. Design incremental observed recovery.
5. Target host: measure recovery latency (p50/p99/max) during an authorized demo session to settle DC-IQA-01. Define the quiet-minute semantics of the native bridge.
6. Separately authorized: data qualification, then the Phase 04 protocol approval.
