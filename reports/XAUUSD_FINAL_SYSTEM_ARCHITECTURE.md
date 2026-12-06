# Intended XAUUSD QuantLab architecture

```mermaid
flowchart LR
  A["Qualified historical data · pending"] --> B["Dataset validation and fingerprints · synthetic integration"]
  B --> C["Calendar compatibility · synthetic quarantine"]
  C --> D["02A execution engine · approved code"]
  D --> E["03A–03C strategy research · synthetic"]
  E --> F["04 historical validation · blocked"]
  F --> G["Qualified strategy · pending"]
  G --> H["Authorized realtime market-data path · pending"]
  Z["05C diagnostic collector · synthetic verification"] -. future reviewed feed contract .-> H
  H --> I["05A signal engine · synthetic"]
  I --> J["Risk and eligibility controls · synthetic"]
  J --> K["05B dashboard · synthetic data"]
  Z -. diagnostic display only .-> K
```

The arrow from qualified strategy to realtime represents a deployment gate. Realtime observations are independent artifacts and can be collected in a separately approved diagnostic pilot. Data source binding, eligibility flags, UTC, symbol, calendar and configuration hashes travel with each approved handoff. The dashboard presents decisions and status and has separate diagnostic visibility. A signal input contract and risk approval are required before collector records could inform any actionable output.

**Real environments observed in existing evidence.** Legacy web Pages deployed from main. Owner dashboard UAT used Windows with synthetic replay and reported UAT-01. HDR2 Windows runner evidence is hosted fixture testing. Historical diagnostics have examined comparator data and limited vendor evidence, with no verified production calendar or accepted dataset. R5.1 has Linux synthetic journal/process and hosted evidence. Native collector, target Windows and MT5 are unverified. See the [baseline matrix](XAUUSD_COMPONENT_BASELINE_MATRIX.md) and [integration boundaries](XAUUSD_INTEGRATION_DEPENDENCY_MAP.md).
