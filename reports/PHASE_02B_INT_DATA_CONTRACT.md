# Phase 02B-INT data contract

`phase02b-int/v1` is a JSON Lines integration projection of the existing historical data model. The manifest supplies provider, feed, original symbol, canonical `XAUUSD` identity, precision, tick size and source clock evidence for the bound files. The JSON Schemas describe record shape. Runtime checks enforce chronology, decimal validity, cross-field invariants and evidence binding.

| Output | Representation |
|---|---|
| `observations.jsonl`, ticks | UTC instant at millisecond precision, positive bid/ask, observed spread, optional provider quote sizes, SHA-256 file ID and zero-based ordinal |
| `observations.jsonl`, M1 | UTC opening stamp, bid OHLC, nullable ask OHLC, separate tick and trade volume, file ID and ordinal |
| `M1.jsonl`, `M5.jsonl`, `M15.jsonl` | UTC start, end and modeled available time, independent bid/ask OHLC, paired tick spread statistics where available, volume fields, completeness, and source file/ordinal constituents |

Prices use the baseline decimal128(20,8) convention, represented as exact decimal strings. Tick size is declared metadata. An offset-bearing UTC stamp or explicit receipt timezone is required. JForex takes UTC milliseconds. MT5 checks its redundant epoch columns and subtracts a documented per-file correction when supplied. HistData uses fixed EST. Local wall clocks use pinned timezone data and reject gaps and folds. Close-labeled M1 input shifts back one minute after validation. All bars use `[start,end)` on a UTC grid. The v1 model exposes closed bars at the bar end. Actual source latency requires separate verification.

The chronology key is UTC timestamp followed by source ordinal for explicitly ordered same-millisecond ticks. Otherwise exact canonical duplicates are counted and skipped and conflicts fail. Source ordinals refer to logical records in the original exporter file or selected archive member. Adjacent files must have disjoint record extents. A new immutable partition preserves output prefixes. Rewriting an input file changes its checksum and the resulting lineage.

Null indicates unavailable or unverifiable. Tick count counts quote records. Tick volume is a separately reported vendor value. Trade volume carries an available nonzero vendor trade-volume value on supported formats. MT5 and Sepaul zero placeholders remain unavailable. Quote sizes retain provider units. The bid-only inputs supply neither ask nor executable spread. Paired OHLC does not establish contemporaneous spreads. Tick spread statistics derive from paired tick observations. No feed supplies verified execution liquidity.

Expected M1 count is the UTC grid width, independent of sessions. Observed count is the number of distinct contributing minutes. Full grid coverage yields `grid_complete=true` and `is_complete=null` because source completeness is unverified. Missing minutes yield `is_complete=false`. Completely absent intervals have no rows and contribute to the missing-grid metric. Publication-edge fragments are omitted at that width.
