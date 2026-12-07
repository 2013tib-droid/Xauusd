# XAUUSD Phase 02B low-storage implementation

The isolated candidate branches directly from audited HDR2 R3 at `3eb7bd9a3f6eb6c228287c0b916f04819af2755b`. It applies the three approved reports and the gates in canonical master log v1.11. Historical Pilot remains **NO-GO**, provider qualification **BLOCKED**, full acquisition and Phase 04 **NOT AUTHORIZED**. [Architecture publication](https://github.com/2013tib-droid/Xauusd/commit/81c4550fa7ec84e815691f0a61d4e8c43c6e3f22) · [Canonical checkpoint](https://github.com/2013tib-droid/Xauusd/blob/05190ccd3472a1d9cfa6938ea03a016e6b23cd18/XAUUSD_MASTER_PROJECT_LOG.md)

| Stage | Entry point | Boundary |
| --- | --- | --- |
| Prepare a bounded day | `python -m scripts.low_storage.prepare --help` | One explicitly scoped full UTC day under full-stage written authorization plus the day acknowledgement. Validates the exact client and vendor API JAR locally. Emits approval-bound settings. |
| Desktop export | `scripts/JForexHistoryExport.java`, stage `Bounded` | Uses the same hourly paired-tick API call, raw row order and receipt lifecycle. The additional checks cover Windows reserve, configured raw/cache paths, hourly output and custody peaks. |
| Convert a sealed day | `python -m scripts.low_storage.convert_day --help` | Verifies the operation, approval, receipt/seal and commitment chain. Preserves exact source artifacts and produces one validated UTC day plus a content-hashed private manifest. |
| Publish primary archive | `Archive.publish` with a configured `Drive` | Explicit dependency injection, pinned remote reservation and an exclusive local journal. Keeps primary verification and independent restore evidence in the private catalog. |
| Replay | `python -m scripts.replay_historical_pilot --help` | Partition diagnostic mode preserves legacy invocation behavior and checks catalog and partition hashes. |

The old Windows launcher remains byte-identical and still checks 250 GiB for full JForex. The bounded path uses per-volume checks with a decimal 20 GB Windows reserve and configurable staging and cache budgets. Windows preflight uses the volume GUID. The Java desktop check groups resolved Linux device numbers or Windows NTFS volume serials and requires owner verification of mount and cache behavior. Cloud availability uses pooled quota and places a 50 GB free-space floor under each new object write. Native use requires a dedicated private workspace, an enforceable vendor cache boundary, and measurement of the largest indivisible getTicks call and delayed writes. The Java wrapper can check before and after a call, while the vendor owns writes inside the call.

| Synthetic free bytes | Configured stage + cache growth | Windows reserve | Remaining headroom on one volume |
| --- | ---: | ---: | ---: |
| 50 GB | 9 + 3 GB | 20 GB | 18 GB |
| 75 GB | 9 + 3 GB | 20 GB | 43 GB |
| 100 GB | 9 + 3 GB | 20 GB | 68 GB |

These are fixture inputs and results. Storage uncertainty, insufficient space, linked custody and conversion overrun refuse promotion. Interrupted conversion replaces only its uncommitted generated temporary file and verifies any existing final partition before publishing its manifest. HDR2 recovery retains original receipts and restarts with identical parameters. The primary archive never deletes source data. Windows cache placement, cloud telemetry and actual stage peaks remain open.

[Archive verification](XAUUSD_GOOGLE_DRIVE_ARCHIVE_VERIFICATION.md) · [Replay verification](XAUUSD_PARTITION_REPLAY_VERIFICATION.md) · [Independent QA handoff](XAUUSD_LOW_STORAGE_IQA_HANDOFF.md)

[Targeted LS-IQA-01–05 remediation and current native criteria](XAUUSD_LOW_STORAGE_TARGETED_REMEDIATION.md)
