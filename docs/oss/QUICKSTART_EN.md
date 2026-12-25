# Run and reproduce the first synthetic example

[Indonesian quickstart](QUICKSTART.md) · [Installation (ID)](INSTALLATION.md) · [Reproduction (ID)](REPRODUCIBLE_RESEARCH.md) · [Architecture](ARCHITECTURE.md) · [Limitations](LIMITATIONS.md)

This is a software behavior check only. It requires no broker, MT5, VPS, Google Drive, credentials, market price history, or holdout data. No strategy is qualified. The repository is public but no open-source license has been approved. This guide does not grant distribution rights or authorize research operations.

## Install in a fresh environment

For an already approved checkout, start in the repository root. For a fresh checkout (subject to repository access terms), set REF to the full reviewed commit SHA: the pull request head during review, or the main commit after integration. Use Git, Bash and CPython 3.12 with venv; the package install needs an approved package index or local package cache.

```bash
git clone https://github.com/2013tib-droid/Xauusd.git
cd Xauusd
git switch --detach "${REF:?set REF to the full reviewed commit SHA}"
git rev-parse HEAD
python3 --version
envdir=$(mktemp -d)
python3 -m venv "$envdir"
source "$envdir/bin/activate"
python -m pip install -r requirements.txt
python -m pip check
python -m pip list
```

Set REF in the shell before switching, and keep the same Bash session for the steps below. Confirm Python 3.12 before creating the environment; if `python3` is another version, use `python3.12` for that step. The expected pip check result is `No broken requirements found.` The requirements specify minimum versions rather than a full locked environment; record actual resolved packages. To repeat previously observed versions, use the [recorded list (ID)](../../reports/oss/OSS_B2_HANDOFF.md). This path needs none of the extra data, realtime, backup or OAuth packages. If a module is missing, confirm the activated environment and that the working directory contains xauusd/ and examples/, then check `python -m pip list`. Do not silently substitute package versions.

## Run

With the virtual environment active:

```bash
python -m examples.oss.candles
```

Expected output for synthetic fixture v1.0.0 (the final line is in Indonesian):

```text
SYNTHETIC london_expansion v1.0.0 M15 | 321 candle
2026-03-26T00:00:00+00:00 -> 2026-03-29T08:15:00+00:00
Hasil sintetis tidak memiliki nilai prediktif atau profitabilitas.
```

The final line means **synthetic results have no predictive or profitability value**. The timestamps are generated, not market observations. The [generator](../../xauusd/research/synthetic.py) builds them from a fixed start time and reads no price file. The [example](../../examples/oss/candles.py) checks that each bar lasts 15 minutes, bars are contiguous and their availability equals the close time. The UTC interval runs from the first open through the last close.

## Reproduce in two processes

Record the commit, local changes, operating system and resolved packages before comparing.

```bash
git rev-parse HEAD
git status --short
uname -rm
python --version
python -m pip list
result=$(mktemp -d)
PYTHONHASHSEED=0 python -m examples.oss.candles > "$result/a.txt" &&
PYTHONHASHSEED=4242 python -m examples.oss.candles > "$result/b.txt" &&
cmp "$result/a.txt" "$result/b.txt" && cat "$result/a.txt"
```

Both runs must succeed and cmp must exit zero; compare the summary to the reference above. Different Python hash seeds do not change the synthetic input. Matching summaries do **not** prove all OHLC values match. If different, preserve both synthetic outputs, exit states, fixture version, SHA and package versions; investigate local changes before rerunning in a clean environment. Do not modify the fixture to hide a discrepancy.

The targeted H1 information-availability test should report two passing tests:

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_phase_03b.py::test_h1_as_of_and_contiguous_partition
```

pytest may also print an Indonesian reminder that `web/quantlab/dist` has not been built. That concerns the dashboard tests and does not affect this check.

Run only the approved synthetic checks. Record failures and skips honestly. See [research constraints](LIMITATIONS.md) and the [binding project decisions](../../XAUUSD_MASTER_PROJECT_LOG.md). Historical use also needs Phase 02B data qualification and explicit approval under the [03A specification](../PHASE_03A_RESEARCH_SPEC.md) and [03C protocol](../PHASE_03C_VALIDATION_PROTOCOL.md). Do not add credentials, market data or personal data to reproduction evidence. Phase 04 and pilot remain blocked; no historical backtest, holdout access, actionable signal, native deployment or trading is authorized. Finish with `deactivate` when done.
