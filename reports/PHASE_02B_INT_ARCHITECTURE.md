# Phase 02B-INT architecture

## Repository verification

Repository is `2013tib-droid/Xauusd`. The working branch `codex/phase-02b-int-readiness` starts from `435023090abda275938d0d1e59dbe5491943dcb4`. Each reference resolved locally to a commit and matched the GitHub repository. Each merge base with the implementation baseline was the reference itself.

| Reference | Commit | Baseline ahead |
|---|---|---:|
| Approved engine | `355673b9dcbcc536d1f6853faa1a42bc56bd0f4b` | 19 |
| ALT | `133ed6bd81b0cd3b5fabdf02aef5acf4ea172d50` | 8 |
| ALT2 | `620f63a08ea554b792a1bfc385974dab0cccd05c` | 7 |
| ALT2 independent QA | `41931c4adb58baa4f4113821d7865f4b6c14b573` | 4 |

The engine reference and baseline have identical `xauusd/` outside `data_pipeline`, `web/`, and the approved engine test files. The baseline already supports raw and normalized Arrow storage, HistData and BI5 decoding, pinned timezone conversion, decimal and UTC validation, single-source OHLC aggregation, diagnostic/accepted CSV, and broker replay. ALT2 and subsequent phases already contain source audits and diagnostic comparisons. The integration layer reuses the archive decoders, timezone conversion, decimal validation, OHLC and spread calculations, and canonical JSON serialization. HDR2 capture and replay remain read-only.

## Data flow

1. Provide checksum-bound receipts for one provider, feed, symbol, resolution, and format. The adapter parses the exact bytes it hashes, validates ordering and quote invariants, and records each source row ordinal.
2. Aggregate observations into M1, M5 and M15 UTC windows as of a supplied cutoff. Attach constituent counts, availability and raw-file/ordinal links. Reconciliation takes two separate streams.
3. Stage normalized observations, three bar outputs and the manifest on the same filesystem. Sync the files and staging directory, rename to the content-addressed version, then sync the publication directory. The namespace lock serializes cooperative publishers and lets the next writer remove abandoned staging directories. Retry verifies an existing version and returns it.
4. The engine bridge verifies the manifest and rechecks the exact canonical input bytes. It exports bid-only OHLC with empty volume on a dense UTC M15 window and optionally M1 for the same window. Python uses `load_csv(path, source_tz="UTC")` and JavaScript uses `parseCsv(text, 0)`.

## Reproduction

Use a clean checkout of the manifest's code commit, Python 3.12 and the recorded Python and tzdata versions. Install `requirements-data.txt` and supply private checksum-matched files at the paths in a receipt list. The existing exporter CSVs lack intrinsic row identity. Prepare receipts from trusted broker capture records, with a clock evidence reference and an explicit MT5 correction where applicable. The tooling never opens a network source.

```bash
python -m tools.phase02b_int tests/phase02b_int/fixtures/jforex.receipts.json \
  /tmp/phase02b-int-example --start 2024-01-01T00:00:00Z --as-of 2024-01-01T00:15:00Z
```

For qualification review, obtain the canonical JSON SHA-256 of the quarantined manifest's `dataset` object with `xauusd.data_pipeline.storage.digest`. A trusted reviewer approves that exact object and issues the external evidence described in `qualification.schema.json`. Supply the evidence file as `--evidence` and provision its canonical digest independently as `--trusted-sha256` through the publishing operator. Pin the published version by digest when passing it to consumers. A checksum validates consistency. Trusted configuration supplies the authority. The mock approval tests run entirely in temporary directories.

## Future pipeline handoff

A qualified release will need a reviewed receipt generator from broker capture manifests, deduplicated nonoverlapping input partitions, and independently provisioned approval evidence. Production availability, clock semantics, licensing, instrument properties, feed identity, and expected market sessions require evidence. For unlabeled exports, the verified receipt and original capture records establish which feed contributed each file. The row parser can detect mixed labels when labels exist.

A future isolated orchestration patch can join a verified provider calendar to the existing accepted CSV gap handling before handing a multi-session release to both engines. The current bridge refuses gaps and cutoff fragments. The fixed-spread execution model continues to apply even when canonical paired quotes exist. Storage is local POSIX with cooperating writers and trusted directory permissions. Processing and reconciliation are in-memory and require partitioned execution and scale testing before full-volume rollout.
