# Phase 02B-HDR acquisition

On 2026-12-03 UTC HistData returned 16 valid ZIP containers totaling 306,650,691 bytes. Six were bid M1 archives and ten were bid/ask tick archives. They cover the five requested pilot months and fixed-EST boundary partitions, with November partial. Historical M1 is distributed in annual ZIPs, and the prior-year archive is required to check the January 1 UTC edge. Bytes in an annual ZIP outside the scan windows do not establish monthly coverage. Sepaul returned the 48,425,825-byte pinned ZIP and matched its published SHA-256. Acquisition cost was USD 0. [Acquisition manifest](phase_02b_hdr/acquisition_manifest.json) · [Monthly coverage](phase_02b_hdr/monthly_coverage.json)

| UTC month | First to last observed M1 open (UTC) | Diagnostic M1 / tick-derived M1 |
|---|---|---:|
| 2020-01 | Jan 1 23:00 to Jan 31 21:59 | 30,104 / 30,104 |
| 2020-03 | Mar 1 23:00 to Mar 31 23:59 | 30,324 / 30,324 |
| 2023-03 | Mar 1 00:00 to Mar 31 21:59 | 22,908 / 22,908 |
| 2025-03 | Mar 2 23:00 to Mar 31 23:59 | 28,972 / 28,972 |
| 2026-11 | Nov 1 23:00 to Nov 13 21:58 published M1 and 21:59 tick-derived | 13,051 / 13,800 |

Observed extents and counts describe the audited inputs and give no estimate of expected active minutes.

| Other route | Actual result |
|---|---|
| Dukascopy legacy hourly | Two initial spot probes returned proxy 503. Ten later hour probes across all five research windows returned 429 with a pointer to the official data export docs. Zero market payloads. |
| Dukascopy Jetta | November 30 tick probe returned HTTP 202 and a WAF challenge. Zero market payloads. |
| Dukascopy official landing page | HTTP 200 HTML. Prior ALT recorded an unavailable export widget. JForex requires a logged-in client, and S3 is Requester Pays. |
| OANDA practice | Unauthenticated XAU_USD bid/ask M1 request for March 2020 returned 401. |
| EV Trading Labs | The previously public 2023 M5 URL returned 403. The gated M1 URL was not attempted. |
| Market Data Lab | Publisher HEAD still matches the ALT2 pin. Re-downloading the same tree would not recover November or establish permissions. |
| Sepaul | Publisher HEAD still matches ALT2-Q. Reacquired the ZIP for the cross-source comparison. |
| XM | Windows XM terminal and authorized session were unavailable. |

## Reproduce the pilot

Use the pinned Python environment in the HDR checkout. The raw store validates response length and ZIP name, shape and CRC, bounds attempts and timeouts, rate-limits calls, stores URLs and SHA-256, and uses locked atomic publication. Restarting resumes at archive boundaries. Verified local archives are reused. The pinned reference downloader also supports within-response resume with the expected strong ETag and a valid range.

```bash
private=$(mktemp -d /tmp/xauusd-hdr.XXXXXXXX)
python -m scripts.qualify_phase_02b_hdr acquire "$private"
python -m scripts.qualify_phase_02b_hdr audit "$private"
python -m scripts.qualify_phase_02b_hdr prefix-audit "$private"
python -m scripts.qualify_phase_02b_hdr reference-acquire "$private"
python -m scripts.qualify_phase_02b_hdr reference-audit "$private"
find "$private/manifests/raw" -name '*.json' -print
```

The audit writes to `$private/hdr`. Pass one or more `--month` arguments to bound the replay, or `--kind m1` for an M1 run. A separate `--kind tick` run uses the corresponding completed M1 audit. When the publisher changes a ZIP, use a new private root and record the new hash as a different snapshot. The repository contains diagnostic statistics and hashes. Raw and normalized data are private.

Replay the failed HTTP controls using the original URLs in the manifest and honor any challenge or denial. Record the status, effective URL, headers and body fingerprint. Response hashes for landing pages and failures refer to HTTP bodies.

```bash
curl -sS --location --max-time 15 --max-filesize 4000000 \
  --dump-header "$private/response.headers" -o "$private/response.body" \
  --write-out '%{http_code} %{content_type} %{url_effective}\n' "$url"
sha256sum "$private/response.body"
```

Full acquisition did not start. The November endpoint and archive integrity checks failed, and the needed rights and calendar remain unresolved. Obtain a corrected source version, feed schedule and written terms first. Once the initial gates are satisfied, enumerate the full end-exclusive UTC range with the existing ingestion CLI and an authorized provider configuration. Preserve each partition manifest and repeat validation. For JForex or XM, use the existing broker runbooks to verify identity and clock before attempting full history. [Pipeline](../docs/DATA_PIPELINE_RUNBOOK.md) · [JForex](../docs/JFOREX_LOCAL_DATA_PROBE_RUNBOOK.md) · [XM](PHASE_02B_HDR_INDEPENDENT_QA_HANDOFF.md)
