# Phase 03B/03C independent QA — evidence

All files were generated from the pinned SHAs below, on Linux with Python 3.13 and Node 22. They are synthetic and in-memory only. Scratch paths are redacted to `<scratch>`.

| File | Content |
|---|---|
| `reproduction_and_integration.txt` | Pins, ancestry, merge parents, name-status of RC vs `main`, protected trees, 03B/03C component identity, config digests, registry regeneration (`6baa1d4c…`, `969d244c…`), archived checksums, parity, branch tips at audit time |
| `independent_suite_e30c5b85.txt` | Independent suite at the 03B pin |
| `independent_suite_dfd230c5.txt` | Independent suite at the 03C pin |
| `independent_suite_d8bccd57.txt` | Independent suite at the integration pin |
| `implementer_baseline_d8bccd57.txt` | Implementer 03B/03C suites at the RC (baseline only, not used as oracle) |
| `censor_flip.txt` | IQA-03BC-02 sweep: training compositions whose fold winner changes when only the final position is left open |
| `mutation_initial.json` / `.log` | First mutation pass, independent vs implementer suites (exposed independent survivors M02, M05, M17) |
| `mutation_final.json` / `.log` | Final independent suite against all 30 mutants |
| `SHA256SUMS` | Checksums of this directory |

Reproduce: `bash scripts/phase03bc_iqa/run_iqa.sh <workdir>` from the repository root. Probes: `scripts/phase03bc_iqa/probes/`.
