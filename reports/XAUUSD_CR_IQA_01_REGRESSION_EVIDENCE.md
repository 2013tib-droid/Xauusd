# CR-IQA-01 regression evidence for DQA-R-01

The exact QA file from `1f04100b13d0946c5969476ad4bcb4a4f45f6009` was adopted unchanged. On local Python 3.12 the six independent tests all failed against `829528b5afb49cf329c2c74c704bdc330cfb5ad0`. The signature was an observed stop skipped and a profitable DATA_GAP recovery exit. The same file passed 6/6 against the new execution blobs. The full local research suite passed **550 tests, with 3 inherited xfails**. The combined independent suite passed **324 tests**, including five dense cases, on local Python 3.12.

The 272 additional tests in `test_stop_coverage.py` enumerate all missing-or-late combinations of lengths 1–6 on both sides. Each chain test compares M1 and 15-minute replay, checks modeled price and observation time and asserts exactly one exit before recovery. Twenty additional cases cover incomplete bars, calendar overlaps, excessive bar delay, target-only unconfirmed bars, and an open through the stop. A break in admissible stop evidence prevents subsequent stale bars from filling. The recovery exit uses only the actually observed quote. Target-only ranges earn no target fill.

Reproduce on the research or integration checkout using configuration and dependencies from the checked-out workflow:

```bash
export IQA_CANDIDATE_ROOT="$PWD" PYTHONTZPATH="" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
python -m pytest -q --dense scripts/coordinated_delta_iqa/research \
  scripts/consolidated_release_iqa/test_dqa_r01_consecutive.py \
  scripts/consolidated_release_iqa/test_stop_coverage.py
python scripts/coordinated_delta_iqa/mutate_delta.py --candidate "$PWD" \
  --python "$(command -v python)" --group research --only S19,S20 \
  --out /tmp/xauusd-stop-mutations.json
```

Research and integrated blob IDs are identical for 03B `46cbba111be7c538ef7a845c1c57a246c6251234` and M1 `8541e82398ba1317e5f4de7b6bebeb7691520877`. The independent reproduction file on both candidates has blob `205d6563c862a8dcdc8fe5c6205161cf7e60ae46`, the same as the QA reference.

S19 and S20 remove stop-coverage advancement independently in the two engines. Both were killed by both local suites. Against the six unchanged probes alone, S19 failed just the four 03B reproductions and S20 failed just the two M1 reproductions. The mutation runner treats assertion failures as kills and excludes collection errors. See [exact-commit CI evidence](XAUUSD_RELEASE_HOSTED_CI.md).
