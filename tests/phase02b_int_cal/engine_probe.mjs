import { readFileSync } from 'node:fs';

import { parseCsv } from '../../web/js/data.js';
import { runBacktest } from '../../web/js/engine.js';

const input = JSON.parse(readFileSync(0, 'utf8'));
const df = parseCsv(input.csv, 0);
const strategy = {
  name: 'calendar_fixture',
  generate(data) {
    const side = new Int8Array(data.length);
    const sl = new Float64Array(data.length).fill(NaN);
    const tp = new Float64Array(data.length).fill(NaN);
    for (const [index, stop, target] of input.signals) {
      if (index >= data.length) continue;
      side[index] = 1;
      sl[index] = stop;
      tp[index] = target;
    }
    return { side, sl, tp };
  },
};

const config = Object.fromEntries(Object.entries(input.config).map(
  ([key, value]) => [key.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase()), value],
));
const result = runBacktest(df, strategy, config);
const trades = result.trades.map((trade) => ({
  entry: trade.entryTime, exit: trade.exitTime, reason: trade.exitReason,
  lot: trade.lot, pnl: trade.pnl, bars: trade.barsHeld,
  fills: trade.fills.map(({ time, price, lot, reason, pnl }) => ({ time, price, lot, reason, pnl })),
}));
console.log(JSON.stringify({
  timestamps: Array.from(df.ts), trades,
  balance: Array.from(result.balance), equity: Array.from(result.equity),
}));
