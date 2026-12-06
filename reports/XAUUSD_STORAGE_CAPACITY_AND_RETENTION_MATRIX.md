# XAUUSD storage capacity and retention matrix

**2026-12-06 · Planning estimates in decimal GB (1 GB = 10⁹ bytes).** The owner reports 50–100 GB free on Windows and an existing 400 GB Google One allocation with 9.81 GB used. Available cloud space is approximately 390.19 GB. Reserve at least 50 GB for personal use, leaving **340.19 GB** for project use before other growth. Reserve at least 20 GB on the Windows system volume, leaving **30–80 GB** of gross staging headroom if the reported free space is on that volume. Confirm actual volume placement, bytes available and pooled cloud quota before any future write. External SSD availability is unconfirmed. Additional storage cost target is zero.

| Unverified archive sensitivity | Drive free after one copy | Project headroom after one copy and 50 GB reserve | Local headroom after a hypothetical full copy at 50 GB / 100 GB free | Two copies within same quota, illustrative only |
| --- | ---: | ---: | ---: | --- |
| 21.6 GB | 368.59 GB | 318.59 GB | 8.4 / 58.4 GB | 43.2 GB total, 296.99 GB project headroom |
| 62.5 GB | 327.69 GB | 277.69 GB | −32.5 / 17.5 GB | 125.0 GB total, 215.19 GB project headroom |
| 180.6 GB | 209.59 GB | 159.59 GB | −150.6 / −100.6 GB | 361.2 GB total, 21.01 GB above the project ceiling |

Each row models a nominal copy with the indicated footprint. The estimates lack a verified breakdown between exact raw bytes, Parquet and evidence. If a number represents only one layer, add the other layers before using it in an admission decision. Even the smallest whole-history copy leaves limited local room on the low-free endpoint. Use bounded staging in every scenario. Same-quota copies share account, access and deletion risks. An independent backup needs its own capacity equal to the verified retained footprint plus restore and growth headroom.

## Admission budgets

| Scope | Charge against available capacity | Admit only if |
| --- | --- | --- |
| Windows system volume | JForex cache and sandbox, temp and app state, raw artifacts and custody files on that volume, in-flight writes, outputs and recovery scratch. | Current free bytes minus reserved future growth and contingency still leave at least 20 GB. |
| Other local volumes | Outputs, WAL or journal, cache, partials, readback/replay files, retained windows, optional backup or restore scratch placed there. | Each physical volume can cover its simultaneous write peak and configured reserve. Resolve mount points, junctions and aliases before totaling shared capacity. |
| Drive pooled quota | Existing charged objects credited via current free-space telemetry, plus projected new raw, Parquet, evidence, duplicate/retry objects, retained versions and trash as applicable. | Verified quota after pending reservations and planned writes stays at or above 50 GB free. Rate and API limits are checked independently. |
| Independent backup | Raw and custody sets, manifest/catalog and derived artifacts needed for the approved recovery objective, plus overhead and restore space. | A rights-compliant separate destination is available and a restore can be verified. |

Use physical-volume identities and live free bytes rather than a single workspace-path check. Count existing bytes through the free-space measurement and charge only remaining growth in reservations. Include the largest indivisible JForex hourly call, simultaneous raw and Parquet writes, conversion spill, retained quarantine, packaging if enabled, and the maximum unarchived backlog. During a separately authorized sizing exercise, record cache growth including delayed writes, peak bytes per phase and volume, row density, raw-to-Parquet ratio, transfer and readback throughput, interruptions and retry amplification. Use a conservative upper bound for each live phase and a buffer for unrelated OS/cloud growth. Reduce window size or pause if measurements cannot sustain the reserve. The legacy 250 GiB gate remains active in the audited code until a separately reviewed implementation changes it.

## What to retain

| Artifact | Primary retention | Local release condition |
| --- | --- | --- |
| Exact hourly raw export and receipts, seals, commitment store and scope evidence | Private immutable-by-policy objects in Drive, with a verified independent copy. Preserve whole sealed window custody for recovery. | Both destinations verified and checkpointed, with no active or unresolved run dependency. |
| Daily lossless Parquet and private catalog | Private Drive with content digests and schema/decoder pin. Include in backup when required by the restore objective. Regeneration is acceptable only with retained exact inputs and a verified restoration procedure. | Backed by the verified restore path and outside active conversion or replay. |
| Upload/download partials and disposable caches | Bounded local storage; retry evidence retained according to recovery policy. | Clear only after journal reconciliation. Never evict active, quarantined or sole-copy evidence. |
| Public reports | GitHub Markdown only. | Keep provider artifacts, personal data, datasets and credentials in private custody. |

An existing offline SSD with verified capacity and restore evidence could satisfy the zero-cost constraint if available and licensed. Without independent storage, keep sole-copy staging and stop admitting windows before the reserve is threatened. Provider terms or written permission determine the retention and deletion schedule for each copy. Drive trash, revisions and access controls can aid recovery within the primary service. An account-loss restore depends on the independent copy.

[Acquisition plan](XAUUSD_LOW_STORAGE_ACQUISITION_PLAN.md) · [Engineering handoff](XAUUSD_INCREMENTAL_ACQUISITION_HANDOFF.md) · [Drive About storage quota](https://developers.google.com/workspace/drive/api/reference/rest/v3/about)
