# Phase 02B INT-CAL data contract

The [v1 evidence schema](../schemas/phase02b_int_cal/calendar.schema.json) defines the required fields. Runtime checks enforce interval ordering, exact hash matches, identity binding and agreement with timezone rules.

| Field | Meaning |
|---|---|
| `provider`, `feed`, `instrument` | Exact INT manifest identity. Instrument is XAUUSD. |
| `contract`, `version`, `status` | Contract identifier, source calendar version and evidence status. This candidate admits only `synthetic` in research. `verified` is reserved for an independently authorized evidence path. |
| `source.locator`, `source.sha256`, `source.available_at` | Provenance reference, SHA-256 over exact supplied source bytes, and declared UTC publication time. The externally pinned envelope attests which source and transform were reviewed. |
| `timezone.key`, `timezone.tzif_sha256` | IANA identifier and digest of the wheel-provided TZif bytes. Local wall-clock input is outside the contract. |
| `coverage`, `spans` | Effective range and complete ordered partition of half-open UTC minute spans. Open spans identify individual sessions. Closed reasons are `scheduled`, `weekend`, `holiday` and `early_close`. |
| `transitions` | Ordered UTC instants and offsets before and after each in-range change. A change at the inclusive start is included. |

The caller supplies the expected calendar SHA-256 and dataset version from outside the input files. JSON duplicate keys and unexpected evidence fields are rejected. Source hashes bind the inputs. The adapter does not derive provider schedules from unstructured source files or certify a source's authority.

| Observation | Result |
|---|---|
| Complete coverage by declared closure spans | Admitted as `synthetic_scheduled_closure` for the synthetic test domain. Verified production closure classification is unavailable under the current gates. |
| Missing open minute, including at window edges | `unexpected_missing_market_data` |
| Missing, incomplete, late or out-of-range calendar | `unknown_calendar_coverage` |
| Conflicting spans, timezone or identity mismatch, corrupt evidence, or observations during a closure | `ambiguous_calendar_evidence` |
| Invalid ordering or duplicate M1 | `invalid_timestamp_ordering` or `duplicate_timestamp` |
| Incomplete engine frame | Count and explicitly report open minutes omitted at the outer edges. Reject omissions between exported bars with `partial_session_boundary`. |

The audit records the requested window and cutoff, open and closed minute counts, closure reasons, omitted edge minutes and exported frame count. The identities are `observed_open_m1 == expected_open_m1` and `expected_open_m1 == exported_bars * frame + omitted_open_m1` for successful exports. The audit binds source, timezone, evidence, normalized M1 and exact CSV SHA-256 values plus the dataset version. Its own SHA-256 uses the INT canonical JSON encoding. Hashes over a longer requested window can change even when its closed candle prefix is identical.

The approved loader format uses UTC bar start labels and blank volume. Full candle availability is start plus frame width. The engine sees completed bars only. CLI stdout is a JSON envelope containing `csv`, `audit` and `audit_sha256`.

```bash
python -m tools.phase02b_int_cal "$INT_PUBLICATION" "$CALENDAR_JSON" "$CALENDAR_SOURCE" \
  --dataset-version "$DATASET_VERSION" --calendar-sha256 "$CALENDAR_SHA256" --frame 15
```
