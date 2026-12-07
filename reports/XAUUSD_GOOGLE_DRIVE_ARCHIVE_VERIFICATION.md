# XAUUSD Google Drive archive verification

Verification uses a deterministic in-process protocol double. The adapter accepts an injected credential callback and HTTP exchange, and has no eager network behavior. The optional HTTPS transport blocks redirects and bounds response sizes. No OAuth setup, live API calls, uploads or paid provisioning occurred.

| Scenario | Required outcome |
| --- | --- |
| Interrupted upload | Retain the generated file ID and private session. Query server-confirmed offset and resume at that byte. Reconcile final metadata before retrying expired sessions. |
| Interrupted download | Retain the flushed partial for the pinned ID/version. Resume the requested byte range, reject malformed ranges, and hash the entire file before promotion. |
| Corrupted readback or local checksum | Refuse verification and keep original custody. Compare exact byte count, available server SHA-256 and an independent full content SHA-256. |
| Duplicate objects | Check the logical key and pinned Drive ID. Reject ambiguous names, inconsistent IDs or metadata. Reserve immutable Drive IDs remotely and reconcile them by direct ID, including after journal loss. |
| Publication restart | Upload the manifest after verified data objects. Read back the manifest itself, then publish the local verified catalog. Restart after the remote write adopts the verified set without creating duplicates. |
| Authorization, API and quota failures | Refuse expired authorization and hard quota exhaustion. Bound retries of interrupted or throttled requests. Unknown quota and projected pooled free space below 50 GB refuse new writes. |
| Independent backup refusal | A failed or incorrect restore never grants backup verification. Require authenticated evidence of a full primary-disabled restore from the independently qualified destination. Source deletion is disabled even after successful verification. |

Use one dedicated owner-only My Drive folder and one cooperating writer with persistent state. The folder and each object are checked for owner-only permissions. File IDs, session URLs and private manifests belong outside GitHub. Google Drive has no application-level uniqueness constraint for logical keys. Use the original remote reservation pin and exclusive writer custody. Loss of the pin requires reconciliation. Native verification must confirm permission visibility under `drive.file`, behavior of pooled quota, resumable session status/ranges, and ability to restore with the primary account unavailable.

[Implementation](XAUUSD_LOW_STORAGE_IMPLEMENTATION.md) · [Independent QA handoff](XAUUSD_LOW_STORAGE_IQA_HANDOFF.md)

[Targeted remediation and current archive contract](XAUUSD_LOW_STORAGE_TARGETED_REMEDIATION.md)
