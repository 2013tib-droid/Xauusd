# Phase 03C-IQA-R1 — Targeted walk-forward integration

- Engineering baseline `529cbda3bad1b8c01f9c6e1821684097de294d2c`
- Evidence baseline `274c7a6dc573d0dc2be1fce636ab2c19298c397b`
- Engineering candidate `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120`
- Branch `codex/phase-03c-iqa`

## Findings

The engineering-baseline probe reproduced both freeze blockers using synthetic observations. The training callback selected the unregistered ID `external` and reduced a shared replay balance. Test observed 9,900 USD in the first invocation and 9,800 USD in the second identical invocation. [Reproduction log](phase_03c_iqa_r1/baseline-reproduction.log)

The integrated runner creates one standalone replay for every training candidate and a further replay for the winner's test. Candidate configuration is frozen before reading market inputs. The training evaluator receives training partitions only. It ranks finite net USD expectancy over closed trades and breaks ties by ascending candidate ID. The test evaluator receives only the selected candidate. Test warmup updates causal features without invoking signal decisions or execution.

The registry records fold identity, boundaries, candidate and configuration identity, input hashes, selection reason, attempt status and account initialization. The generated evidence contains eight folds and 80 training attempts, including undefined scores. The runner declines selection when training has no finite score and records incomplete positions as unsuccessful. [Synthetic registry](phase_03c_iqa_r1/walk-forward-registry.json)

## Verdict

| Area | Verdict |
|---|---|
| ACCOUNT STATE ISOLATION | PASS |
| CANDIDATE REGISTRY INTEGRITY | PASS |
| WALK-FORWARD ENGINEERING | PASS |
| RESEARCH INFRASTRUCTURE FREEZE | READY |
| HISTORICAL VALIDATION | BLOCKED |
| STRATEGY QUALIFICATION | NO QUALIFIED STRATEGY |
| PROFITABILITY | NOT VERIFIED |

READY covers the integrated synthetic engineering path described in the [validation protocol](../docs/PHASE_03C_VALIDATION_PROTOCOL.md). [GitHub Actions](https://github.com/2013tib-droid/Xauusd/actions/runs/47018705876)

[Detailed resolution and remaining limitations](PHASE_03C_IQA_R1_RESOLUTION_REPORT.md) · [Test report](PHASE_03C_IQA_R1_TEST_REPORT.md) · [Exact engineering diff](phase_03c_iqa_r1/engineering.diff)
