# Phase 05C-R4 test report

The pinned environment used Linux, Python 3.12.14, the two repository
requirements files plus the workflow's JSON Schema, HTTPX and Playwright
pins, and the locked dashboard dependencies. `pip check` passed.

## Pinned baseline reproduction

At detached R3 `0bcc8e0b2422cce642563644fcc24df8ac2c3e3c`, the unchanged
independent test file from `99f2b6b86503b030a245a0f89fafa3db34a33ce2` was copied
into the test tree. With `--runxfail`, four selected tests failed in 20.68 s.

| Independent assertion | Actual failure |
| --- | --- |
| Recovery deadline | `[None, None, None, 'SDK_TIMEOUT']` repeated four times, then `SDK_RESTART_EXHAUSTED` with 3 replacements. |
| Shutdown cancellation | The observed attempt count was 1 and the expected count was 0. |
| Malformed reply | `ValueError: not enough values to unpack (expected 3, got 2)`. |
| Unknown reply status | Expected `AdapterError` did not occur. |

## Regression identity

The original suite has 809 candidate and 49 independent cases. On R4, 44
independent cases pass, including four ordinary passes for the former strict
xfails. Five baseline characterization cases assert accepted R3 defects or
the superseded R3 CLI. Their unchanged bodies pass on pinned R3 and carry
explicit historical skips on R4. R4 adds 15 checks. The hosted workflow
records the R4 suite, the five historical cases, the checked-out SHA and a
JUnit checksum manifest in an artifact scoped to the head SHA.

| Check | Local evidence |
| --- | --- |
| R4 freeze guard | QA ancestry and all independent test bodies verified |
| R3, R2, R and base freeze guards | Passed at each pinned revision |
| Dataset commit guard | Passed |
| Python–JavaScript parity | 9 cases, 420 trades, 30,000 bars |
| JavaScript engine regression | 48 execution, 14 invalid config, 2 annualization, and 4 precision cases |
| Fixture regeneration | No fixture diff |
| Dashboard build and units | Build successful, 13/13 unit tests |
| API smoke suites | 2/2 |
| Chromium | 3/3 with Debian Chromium 156, including four viewports |

Hosted run identity and artifact digests are reported alongside the candidate
SHA after remote verification. This is engineering evidence for Delta
Independent QA.
