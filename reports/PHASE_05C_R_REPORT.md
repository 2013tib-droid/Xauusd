# Phase 05C-R market data reliability

Base commit `d6931bd0c1e76dccd4144f8946eb75631354a684`. The candidate is the tip
of `codex/phase-05c-r-market-data-reliability`. GitHub Actions records the tested
candidate SHA in its job summary. The commit cannot contain its own SHA.

## Audit and decision

The Phase 05C MT5 path polls `symbol_info_tick()`. An intermediate spike can
vanish entirely from sampled OHLC. Polling remains available as an explicit
diagnostic path. Phase 05C-R adds separate read-only batch capture and offline
replay. Its terminal guard checks the configured account mode, stable account
identity, exact instrument and external Python trading disabled. Its capture
database and closed candles have no route to the execution processor.

`copy_ticks_from` provides a requested count and supports bounded responses.
The collector paginates by splitting whole-second windows. An exhausted or
ambiguous terminal page stops cursor advancement. `copy_ticks_range` is an
alternative for a narrow cross-check, but its Python interface supplies no
count limit. Neither method exposes a provider sequence or a completeness
certificate for an interval.

## Verdicts

| Area | Verdict |
| --- | --- |
| TICK INGESTION ENGINEERING | Implemented and exercised against deterministic MT5 SDK stubs |
| TICK COMPLETENESS | Unverified. Batch coverage classifications reflect observed terminal history |
| CANDLE RECONCILIATION | Bid-only comparison exercised with stubs. Live agreement and ask validation unverified |
| NO-LOOKAHEAD SAFETY | Stub regression covers prefix invariance, recorded availability and immutable publication. No execution or signal integration |
| RECONNECT AND RECOVERY | Transactional cursor resume and recovery quarantine exercised with stubs. Broker backfill depth unverified |
| LIVE CONNECTIVITY | Unverified |
| PROVIDER QUALIFICATION | Pending capture rights, session, timestamp and independent coverage evidence |
| CLOUD DEPLOYMENT READINESS | Feasibility reviewed. No qualified, provisioned runtime |
| OWNER UAT | Pending and deferred |
| HISTORICAL VALIDATION | Blocked |
| LIVE TRADING | Disabled |
| PROFITABILITY | Unverified |

## Deployment feasibility without the owner's PC

| Option | Fit | Open requirements |
| --- | --- | --- |
| Broker-approved Windows VPS or Windows VM | Closest fit for the Windows MT5 terminal and supported Python IPC. Agent and durable volume can run independently | Confirm OS/terminal architecture, unattended terminal session and startup, broker geographic restrictions, data rights, storage and restart behavior. Typical hosting incurs cost |
| Existing organization-managed Windows host | Same terminal architecture and a no-new-purchase option if spare capacity already exists | Owner or administrator must confirm access, reboot policy, network reach and storage retention |
| Broker-hosted MetaTrader virtual hosting | Evaluate the deployment and process constraints for the exact offering | Verify external Python and terminal IPC support in writing. EA-only hosting does not run this collector |
| Managed Linux VM, container, or serverless | Suitable for private offline replay and analysis | Live MT5 Windows terminal IPC is outside this design. A bridge or different licensed provider needs separate qualification |
| GitHub Actions hosted runner | Suitable for fixtures, hardening checks and regression | Ephemeral jobs and CI logs are unsuitable for a continuous collector or private broker data |

No service was purchased, provisioned or tested against a broker. A remote
Windows qualification run requires an available authorized host, license
evidence and an owner-operated account or terminal session.

## Owner qualification checklist

- Confirm Phase 05B owner UAT separately. Record the exact application and candidate revision exercised.
- Obtain written permission to automate capture and to retain, process and back up ticks on the intended host. Verify permitted region, retention and redistribution terms.
- Record broker server and account mode, exact symbol, instrument metadata, chart price mode, SDK and terminal versions, OS and network location in the private evidence set.
- Verify UTC epoch fields alongside terminal display time and time synchronization. Capture session opens, maintenance, holidays and both relevant DST transitions against the broker schedule.
- Capture a representative demo interval covering active markets and session transitions. Exercise terminal restart, network loss, backlog, provider retention edges and pressure on page bounds. Retain raw evidence and fault records privately.
- Compare aligned closed BID OHLC with native bars and investigate mismatches. Qualify ask prices and timestamps with separate evidence. Establish independent coverage evidence or provider sequencing and account for repeated rows.
- Measure observation delay, SDK retrieval time, processing latency and freshness independently. Report clock uncertainty, distributions, outage age and missing-sample policies. Confirm disk and retention controls.
- Keep qualification, historical validation and execution approval as separately authorized decisions.
