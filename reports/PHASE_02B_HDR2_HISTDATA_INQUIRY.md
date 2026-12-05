# HistData publisher inquiry draft

**Subject** · XAU/USD November 2026 coverage, conflicting minute records and research usage

Hello HistData Support,

We are evaluating your XAU/USD historical data for internal quantitative research. Our November 2026 M1 and paired quote tick snapshots stop on November 13. Do you have a corrected archive through November 30, including a version or published checksum so we can identify the update?

Our November M1 audit found 749 UTC minute groups with different OHLC values for the same timestamp. Can you confirm whether multiple feed records, revisions, processing or timestamp conversion can produce these groups? Please let us know how to identify the authoritative record and whether you plan to publish a correction.

Could you also clarify the following details?

- The historical broker or feed for each XAU/USD product and whether the M1 bars and quote ticks originate from the same feed.
- The session calendar, scheduled breaks, holidays and known exceptions that applied to the feed from January 2020 through November 2026.
- The time convention for each file, including any fixed offset or DST treatment and whether an M1 timestamp marks the open or close.
- How the M1 and tick files are generated, including bid/ask or last basis, filters, corrections, carry-forward behavior and the ordering of quotes with identical timestamps.
- Whether full-period paired bid and ask quote ticks are available, including how to obtain the dated files and confirm coverage.
- The applicable terms for acquiring and storing the data privately and using it for internal quantitative research and strategy development. Please specify whether a separate license is required.

Thank you,

XAUUSD QuantLab
