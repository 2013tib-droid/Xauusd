/* IQA Phase 02B-INT: jalankan engine JS yang disetujui pada CSV hasil jembatan
 * engine_csv() dan cetak trade sebagai JSON untuk dibandingkan dengan Python.
 *
 *     node tests/phase02b_int_iqa/js_backtest.mjs <path.csv>
 */
import { readFileSync } from 'node:fs';

import { parseCsv } from '../../web/js/data.js';
import { runBacktest } from '../../web/js/engine.js';
import { REGISTRY } from '../../web/js/strategies.js';

const df = parseCsv(readFileSync(process.argv[2], 'utf8'), 0);
const iso = (t) => new Date(t).toISOString().replace('.000Z', '+00:00');
const out = {
  bars: df.length,
  ts: Array.from(df.ts, iso),
  ohlc: ['open', 'high', 'low', 'close'].map((k) => Array.from(df[k])),
  cases: {},
};
const CONFIGS = { default: {}, min_lot: { undersizedPolicy: 'min', partialAtR: null } };
for (const [cfgName, cfg] of Object.entries(CONFIGS)) for (const name of Object.keys(REGISTRY)) {
  const result = runBacktest(df, new REGISTRY[name](), cfg);
  out.cases[`${cfgName}/${name}`] = result.trades.map((t) => ({
    entry_time: iso(t.entryTime), exit_time: iso(t.exitTime), side: t.side,
    entry: t.entry, exit: t.exit, pnl: t.pnl, lot: t.lot,
  }));
}
process.stdout.write(JSON.stringify(out));
