# Phase 05B QA handoff

Branch `codex/phase-05b-dashboard`. The approved research commit is `4d0b52b1ef15fcc23638f6d2339f77d75a3d2120` and the approved realtime parent is `16fe479b3c2d280f906d64a4cee2e32996ab92f6`.

## Start the ordinary synthetic demo

Use Python 3.12 and Node 22 or newer. Run from the repository root.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-data.txt -r requirements-realtime.txt
npm ci --prefix web/quantlab
npm run build --prefix web/quantlab
demo_dir="$(mktemp -d)"
python -m xauusd.realtime replay --source mock --execution-contract v2 --db "$demo_dir/execution-v2.sqlite"
python -m web.quantlab.serve --db "$demo_dir/execution-v2.sqlite"
```

Open `http://127.0.0.1:3000/` on the machine running the commands. Hash routes are `#overview`, `#signals`, `#history`, `#research` and `#system`. The ordinary demo uses the real UTC server clock and reports stale fixture data. The standard mock replay ends with NO SIGNAL in all ten latest series. Production startup has no simulated-clock option.

1. Confirm the market quotes and chart are tagged with the fixture source. Change candle timeframe and use Inspect candle data.
2. Confirm Signals shows ten distinct series and the stale fixture exposes no validated reference.
3. Filter History, page forward and back, switch to Asia/Jakarta and open a publication detail.
4. Review Research and System for blocked live, historical and qualification gates.
5. Use DevTools offline or interrupt the backend to check fail-closed status. Restore the connection and wait for server revalidation.

[Browser screenshots](phase_05b/screenshots) · [Architecture](../docs/PHASE_05B_ARCHITECTURE.md) · [Test report](PHASE_05B_TEST_REPORT.md)

## Real-clock expiry evidence

The supplemental directional fixture reuses the Phase 05A warmup and quote-order test inputs. It cuts the synthetic journal after the candidate plan is recorded. The API uses the real clock, so the M5 S01 publication is expired and its retained plan is labeled historical.

```sh
python -m pip install httpx==0.28.1
python -m web.quantlab.tests.expired_fixture "$demo_dir/expired.sqlite"
python -m web.quantlab.serve --db "$demo_dir/expired.sqlite" --port 3001
```

Open `http://127.0.0.1:3001/#signals` on the machine running the commands.
