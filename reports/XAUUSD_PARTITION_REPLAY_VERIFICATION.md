# XAUUSD partition replay verification

The partition format stores epoch milliseconds as signed 64-bit integers, stable ordinal within each owned hour and all four price/volume values as exact numeric strings. The writer streams 4,096-row batches and compares decoded rows one-for-one with the original hourly CSV. Original CSVs, requests, approval provenance, receipts, seals and commitment records remain in custody. Day manifests carry hourly coverage states, fingerprints and a diagnostic-only qualification status.

The fixture contains eight paired ticks across two adjacent UTC days, including same-millisecond duplicates and ticks immediately before and at midnight. The partition path produced four bars per timeframe for M1, M5 and M15. Bid/ask OHLC, paired values, volume lexemes, time and multiplicity matched the expected source and the monolithic `aggregate_day` diagnostic result. With all minutes marked active by the fixture calendar, there were four observed minutes and 2,876 active missing minutes. Unclassified source hours remain unqualified.

Replay checks a supplied trusted digest for the catalog, each day manifest and each Parquet file. It refuses wrong hashes, day omissions and sequence regressions. The local cache is admitted against both the space reserve and the configured byte ceiling. The injected remote path can lease one verified content-addressed cache file at a time and release only the cache copy it acquired. The aggregation buffer is capped by row count per 15-minute interval and uses the existing bar and availability logic.

The command entry point accepts a private schema 1 catalog with `purpose: diagnostic-only`, a version, half-open UTC day bounds and an ordered `partitions` list containing the manifest paths and SHA-256 values emitted by conversion. Supply the catalog SHA-256, cache byte limit and system-volume path explicitly. The command emits aggregate counts and the gap summary. Use the iterator for diagnostic bar rows. Provider clock, qualified calendar and Phase 04 data gates remain separate.

[Implementation](XAUUSD_LOW_STORAGE_IMPLEMENTATION.md) · [Archive verification](XAUUSD_GOOGLE_DRIVE_ARCHIVE_VERIFICATION.md)
