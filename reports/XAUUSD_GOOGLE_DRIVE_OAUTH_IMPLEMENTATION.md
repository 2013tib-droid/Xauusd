# XAUUSD QuantLab Google Drive OAuth implementation

**Engineering scope:** Windows Desktop OAuth and a bounded owner-operated diagnostic. **OWNER_CONFIGURATION_BLOCKED**, **NATIVE_VERIFICATION_NOT_EXECUTED**, **BACKUP_NOT_ESTABLISHED**, **HISTORICAL_PILOT_NO_GO**.

| Pin | SHA |
|---|---|
| Engineering candidate, including workflow and runbook | `81fde6ff7127bb13fc64e1e1db4a994ae5b09e01` |
| Low-storage remediation parent | `00f5b015f7d9eee7529f46463f2db29b8bf3524a` |
| Four OAuth readiness reports | `b2ed86ee857ec06d75381639fb314e9387e14037` |
| Canonical project log v1.15 source | `0515bd5d52366452fd3c7a2b7616e387e828df86` |

## Implemented behavior

- `oauth_windows.py` uses Google Auth Platform's Python OAuth library to produce the Desktop authorization URL with PKCE S256 and offline access. The system browser is used only for an explicit interactive command. The callback binds to an ephemeral IPv4 loopback port and validates host, path and random state. Token exchange goes to the pinned Google HTTPS endpoint without redirects. A new authorization requires an explicit exact `drive.file` grant. A refresh response may omit scope under RFC 6749 only when a saved exact grant exists. Token refresh is serialized, bounded by HTTP I/O timeouts and performed before expiry, with validated durable persistence before handing out the new access token.
- The CLI takes an installation lock across token use, refresh, reauthorization and archive writes. The Windows store requires an owner-only ACL and rejects links, reparse points and linked files. DPAPI uses the current-user context and forbids DPAPI UI prompts. An encrypted state file holds OAuth state, account/client/folder bindings, the reservation plan and resumable session URLs. Updates use the audited atomic write helper. A local marker makes a missing state file fail closed. The Google Desktop client JSON remains in the private directory under an owner-only ACL. The CLI gives coarse refusals without printing underlying provider responses or paths.
- Bootstrap verifies the expected email and pins the returned Drive user permission ID, client ID and, when separately provisioned, the exact generated folder ID and My Drive parent. The adapter checks the account and private folder before remote writes, validates permissions against the pinned owner and verifies the folder again after token refresh or reauthorization. Read-only modes refuse all Drive mutations, including generated ID allocation.
- The diagnostic reuses the existing `DriveConfig.token_provider`, HTTPS transport, `Archive.reserve` and `Archive.publish`. Three small archive hooks allow an encrypted journal and a durable reservation plan before its first write. Upload recovery uses the original reserved IDs, resumable status probe and full SHA-256 readback. Unexpected 401 stops the write and marks the saved access token expired. A later run refreshes and reconciles before any resumed write. The only supported payload is a deterministic fixture with empty, one-byte and 25 MiB objects. Local and Drive reserves remain 20 GB and 50 GB, in decimal bytes.
- Targeted Git ignore rules and a redacted changed-content scanner cover common OAuth credential forms, protected store filenames and Drive upload session URLs. The hosted workflow runs the scanner against the candidate diff. The local scanner also works on the staged diff.

## Boundaries and remaining risks

- This CLI owns one dedicated diagnostic root and one synthetic window. Importing a previously provisioned production archive or recovering ownership pins after total local custody loss requires a separately reviewed procedure. The audited production data paths have no diagnostic authorization entry point.
- DPAPI protects against other ordinary Windows users. Windows administrators, malware or cooperating code running under the owner account are outside this protection boundary. The directory must stay on an owner-controlled local volume. The checks and lock assume a cooperating writer and a stable path open sequence. Atomic replacement does not establish recovery under abrupt loss of the disk or OS.
- The loopback callback checks the HTTP Host and state. A hostile local process can still disrupt the listener. The HTTP transport uses socket timeouts. The browser authorization deadline does not constitute a hard real-time bound on a local socket blocked in request I/O.
- Google behavior for My Drive root metadata under `drive.file`, folder creation with generated IDs, Drive ACL field visibility, resumed session URL form, status probing and post-reauthorization object visibility still needs native validation. A folder list may lag. Recovery relies on direct IDs, version and content evidence. A previously verified object that is inaccessible causes refusal. Keep the original private pins and never switch clients as a recovery shortcut.
- The scanner is a secondary heuristic. The existing generic low-storage journal format remains for audited non-CLI callers. The diagnostic's session-bearing journal stays encrypted. Source retention and independent backup gates remain in force.

See the [test report](XAUUSD_GOOGLE_DRIVE_OAUTH_TEST_REPORT.md), [Indonesian owner runbook](XAUUSD_GOOGLE_DRIVE_OAUTH_OWNER_RUNBOOK.md) and [independent QA handoff](XAUUSD_GOOGLE_DRIVE_OAUTH_IQA_HANDOFF.md).
