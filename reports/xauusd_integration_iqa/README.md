# Integration IQA evidence (2026-12-06)

Probes and raw outputs for the four integration IQA reports. Everything here is synthetic, generated in temporary directories, and never connects to a broker, MT5 terminal, time service or live feed. Scratch paths are redacted to `<scratch>`.

| Track | Candidate | Report |
|---|---|---|
| A | `d8bccd5702aea044fcc5bcbcf3179bb07ddd8bfe` | [../XAUUSD_INTEGRATION_RC_IQA.md](../XAUUSD_INTEGRATION_RC_IQA.md) |
| B | `e601b10d99e463a6db4b1bab211d193d9c86b60a` | [../XAUUSD_INT_CAL_REMEDIATION_IQA.md](../XAUUSD_INT_CAL_REMEDIATION_IQA.md) |
| C | `69b45062ebb8b615b46f200c28a078e71b4e503c` | [../XAUUSD_DASHBOARD_COLLECTOR_INTEGRATION_IQA.md](../XAUUSD_DASHBOARD_COLLECTOR_INTEGRATION_IQA.md) |
| D | — | [../XAUUSD_INTEGRATION_RELEASE_GATE_MATRIX.md](../XAUUSD_INTEGRATION_RELEASE_GATE_MATRIX.md) |

## Probes

| File | Purpose | Run against |
|---|---|---|
| `probes/probe_a_research_gates.py` | Source, holdout and fold gates; label-only provenance | `python -I probes/probe_a_research_gates.py <rc-checkout>` (needs `jsonschema` venv) |
| `probes/probe_b_provenance_gate.sh` | Tampered descendants versus a pinned `check_candidate.py` | `bash probes/probe_b_provenance_gate.sh <disposable-full-clone> e601b10d…` |
| `probes/probe_b_malformed_rows.py` | `ordered_m1` exception classes for 13 malformed rows | `python -I probes/probe_b_malformed_rows.py <int-cal-checkout>` |
| `probes/probe_c_dashboard_browser.py` | P1–P4: diagnostic 503, off-route held response, bundle 503, non-actionable surface | Serve the candidate's workflow fixtures on :3000, then `python probes/probe_c_dashboard_browser.py --chromium <chrome>` |
| `probes/probe_c_sdk_timeout.sh` | Repeated runs of the inherited recovery-deadline test under controlled load, with runtime DEBUG timing | `bash probes/probe_c_sdk_timeout.sh <dash-checkout> <python> <outdir> <label> <trials> <busy-procs> [nice]` |

## Environment

- Linux 4 vCPU, CPython 3.12.3, Node 22.23.5, Chromium 158.0.8127.88.
- Gate-replica venv: `requirements-data.txt` only.
- Dedicated venv: `requirements-data.txt` plus `jsonschema==4.26.0`.
- Dashboard venv: the dedicated venv plus `requirements-realtime.txt`, `httpx==0.28.1` and `playwright==1.62.0`.

The archived INT-CAL IQA suite and mutation harness were taken unchanged from `cfa845d:qa/phase02b_int_cal_iqa`. The R5.1 IQA suite was taken unchanged from `3239619:qa/phase_05c_r5_1_iqa`.
