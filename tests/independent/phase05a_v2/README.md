# Independent realtime v2 regression provenance

The two test modules originate from independent audit commit
`0f7d2cc548ce4ecc4fd751f5523ee3504c303f70`, directory
`reports/phase_05a_v2_iqa/tests`. The original archive stays pinned there.
The coordinated synthetic workflow collects this directory through `pytest tests/`.

The RT2-IQA-03 marker was removed from the in-tree copy after the archived
assertion failed at the audited baseline and passed on the integration
candidate. The test body is unchanged. Its strict historical reproduction
remains in the independent source.
