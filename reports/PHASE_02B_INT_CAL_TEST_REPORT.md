# Phase 02B INT-CAL test report

Local verification used Python 3.12.14, Node 24.22.3 and the exact packages in `requirements-data.txt`. GitHub Actions uses Python 3.12 and Node 22. Test data was generated synthetically inside pytest temporary directories.

| Command | Local result |
|---|---|
| `python -m pytest tests/phase02b_int_cal -q -s` | 32 passed |
| `python -m pytest tests --ignore=tests/phase02b_int_cal -q` | 191 passed |
| `node web/tests/parity.mjs` | 9 cases, 420 trades, 30,000 bars. Includes 48 manual execution, 14 invalid configuration, 2 annualization and 4 precision boundary checks. |
| `python scripts/check_dataset_commit.py` | Passed on the staged candidate. |

Python emitted dependency deprecation warnings. Focused checks exercised continuous coverage, three types of explicit closures, both DST directions, late and expired evidence, conflicting and incomplete coverage, malformed candle and timestamp sequences, output determinism, synthetic quarantine, session-contained aggregation and the replay cases in the compatibility report.

To reproduce the standard weekend fixture hashes, run `python -m pytest tests/phase02b_int_cal/test_calendar.py::test_deterministic_cli_and_hashes -q -s`.

| Fixture component | SHA-256 |
|---|---|
| Raw M1 source | `32c70f49fd19b24484dcf4b772b84bf4267015270f0925a883493195870a3c1c` |
| Calendar source | `691e2b092476f00d20749cac09eb54d4cb177dfa2ab47d503687e7dca0690430` |
| Calendar evidence | `d9a2c20d750d1c458b06d9ba7291ea8edf4e3d2a7f63d7ee054360e0d5e7458a` |
| UTC TZif rules | `fddce1e648a1732ac29afd9a16151b2973cdf082e7ec0c690f7e42be6b598b93` |
| Normalized M1 | `9f2c2f112c76a7e9a38a1c508640882441e485926a9bb52f5f4ea504075d80c4` |
| Engine CSV | `b83cbde353fb8bc629a71d3cba7cb006eec73d60dbd8ca7daa22dfb63c0773df` |
| Audit | `b15665028c8af9269a16d08313282c4fa7525e33706cdc44d71aea445af22c43` |

The audit hash includes the INT dataset version, which incorporates the Python patch version and tzdata package version. The other fixture hashes should match on the pinned timezone rules.
