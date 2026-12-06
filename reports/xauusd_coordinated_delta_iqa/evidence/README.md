# Coordinated delta IQA — evidence

Raw outputs captured on 2026-12-06 in a Linux container (4 vCPU, Python 3.13.18) from detached worktrees at these exact pins:

| Worktree | SHA |
|---|---|
| research | `7888e6d5b6339fe160e355217fcebaa0bbe29cef` |
| realtime | `625e4f02e018acdd02ac3a5a0973a6f9ac590e8b` |
| collector | `a417d0cb0945ba11b04ba76b96ef78ad89a9e318` |
| integ | `98950e3d194cbbfce5953ae4b4951ae242cf2d30` |
| collbase | `6e2608d3606c370e38e149f414faf08a1bebf0f1` |
| prevint | `12db284f8eba792929820ce413bb7644b0f440f8` |
| base03 | `0875b37609a9d770d619d1d0e9b838f47834e63d` (pre-remediation comparator) |
| collr51 | `69b45062ebb8b615b46f200c28a078e71b4e503c` (DC-IQA-01 arm B) |

| File | Content |
|---|---|
| `full_{research,realtime,integ}.txt` | Implementer full `tests/` on each pin |
| `arch03bc_{runxfail,strict}_{research,integ,prevint}.txt` | Untouched archived 03BC suite (`120ffc4:scripts/phase03bc_iqa`) |
| `arch_rt_{runxfail,strict}_{realtime,integ}.txt` | Untouched archived realtime v2 suite (`0f7d2cc`), 292 assertions |
| `r51_iqa_{collbase,collector}.txt` | Archived R5.1 collector IQA (`3239619:qa/phase_05c_r5_1_iqa`) |
| `dqa_realtime_writer_{realtime,integ}.txt` | Independent writer/API suite, 36 cases |
| `dqa_research_dense_integ.txt` | Independent research suite with `--dense` |
| `dense_{floor,tail,order,training_warmup}.json` | Dense walk-forward probes (selection floor, censored tail, order/test perturbation, training perturbation and warmup) |
| `stop_probe.txt` | Stop-loss probe on base03 / research / integ (+22.40 → −24.00; DQA-R-01 residuals) |
| `late_quote_census.txt` | Generator quote census: 160,326 quotes, 0 late |
| `scenario_trade_matrix.txt` | Per-scenario closed-trade matrix used to design the dense fixture |
| `registry_hash_seeds.sha256` | Walk-forward registry rebuilt under `PYTHONHASHSEED` 0/4242/99 |
| `dashboard_browser_integ.txt` | Chromium synthetic dashboard check |
| `mutation_research_initial.json` | First research mutation pass (before the independent suite was strengthened) |
| `mutation_research.json`, `mutation_research_dense.json`, `mutation_realtime.json`, `mutation_realtime_r05_r09.json` | Final mutation results (R05/R09 re-scored after two targeted tests) |
| `dc_protocol_predeclared.sha256` | Hash of `scripts/coordinated_delta_iqa/collector/PROTOCOL.md`, taken before the first trial |
| `dc/{L,I}/trials.jsonl`, `dc/{L,I}/latencies.jsonl`, `dc/summary.json`, `dc/deadline_misses.txt` | DC-IQA-01 paired trials (`collector/summarize.py`). Per-trial logs are omitted; every miss and stop line is kept. |

## Reproduction

```bash
# worktree per pin
git worktree add --detach wt/integ 98950e3d194cbbfce5953ae4b4951ae242cf2d30
export PYTHONTZPATH="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1

# independent research delta suite (add --dense for the slow fixtures)
IQA_CANDIDATE_ROOT=$PWD/wt/integ python -m pytest -q scripts/coordinated_delta_iqa/research [--dense]

# independent writer/API suite: run from the candidate checkout
(cd wt/integ && python -m pytest -q $OLDPWD/scripts/coordinated_delta_iqa/test_dqa_realtime_writer.py)

# handoff contract probes
IQA_CANDIDATE_ROOT=$PWD/wt/integ python -m pytest -q scripts/coordinated_delta_iqa/collector/test_dqa_handoff_contract.py

# probes
ROOT=$PWD/wt/integ python scripts/coordinated_delta_iqa/probes/stop_probe.py
ROOT=$PWD/wt/integ python scripts/coordinated_delta_iqa/probes/late_quote_census.py

# mutation (private copies; never touches the worktree)
python scripts/coordinated_delta_iqa/mutate_delta.py --candidate wt/integ --python $(which python) --group research --out mutation_research.json
python scripts/coordinated_delta_iqa/mutate_delta.py --candidate wt/integ --python $(which python) --group research --dense --only S07,S08,S15 --out mutation_research_dense.json
python scripts/coordinated_delta_iqa/mutate_delta.py --candidate wt/integ --python $(which python) --group realtime --out mutation_realtime.json

# DC-IQA-01 paired comparison: see scripts/coordinated_delta_iqa/collector/PROTOCOL.md
```

All data is synthetic and generated. No market data, holdout data or broker connection was used.
