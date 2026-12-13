# OSS-B1 international documentation handoff

Base is main `47928d126b9087c3d09d9e6e60a381a1edfa472a` (Master Log v1.50).
The candidate is the commit introducing this handoff on
`codex/oss-b1-international-docs`. No merge or governance decision is included.

- [English overview](../../README.md) and [Indonesian guide](../../README.id.md)
  use a synthetic example. The Indonesian edition retains strategy, local web,
  parity, briefing and execution guidance. Obsolete deployment instructions,
  fixed test totals and unrestricted historical examples were removed.
- [Architecture](../../docs/oss/ARCHITECTURE.md) maps source paths.
  [Limitations](../../docs/oss/LIMITATIONS.md) distinguishes the CLI screen,
  M15 plan §8 and Phase 03C v2. The CLI sample and expectancy checks differ
  from the plan. No implementation or threshold changed.
- Checked open PRs #81, #82, #84, #85 and #86 against the candidate paths.
  No overlap found. OSS-A `66650eb` remains separate.

Static validation covered relative links, Markdown fences, Git whitespace,
file scope, CLI flags, sizing, protocol gates and configuration values.
Reviewed [CLAUDE.md](../../CLAUDE.md), [Master Log](../../XAUUSD_MASTER_PROJECT_LOG.md)
§§2, 5, 6 and 9, [plan](../../docs/TRADING_PLAN.md), [Q23](../XAUUSD_Q23_READINESS_20261212.md)
and the [blocker matrix](../XAUUSD_OUTSTANDING_BLOCKER_MATRIX.md).
No runtime suite, historical run, pilot, private data operation or trading occurred.

OSS-D should recheck links and gate status against the integration revision,
reconcile OSS-A separately and handle governance updates. No license approval,
strategy qualification, profitability claim or operational approval is implied.
