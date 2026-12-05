// IQA JavaScript replay: runs the unchanged web/js engine of the candidate
// checkout on an INT-CAL CSV. Input JSON on stdin: {root, csv, signals|strategy, config}.
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const req = JSON.parse(readFileSync(0, 'utf8'));
const lib = (p) => import(pathToFileURL(`${req.root}/web/js/${p}`).href);
const { parseCsv } = await lib('data.js');
const { runBacktest } = await lib('engine.js');
const { REGISTRY } = await lib('strategies.js');

const df = parseCsv(req.csv, 0);
let strategy;
if (req.signals) {
  strategy = {
    name: 'iqa_scripted',
    generate(data) {
      const side = new Int8Array(data.length);
      const sl = new Float64Array(data.length).fill(NaN);
      const tp = new Float64Array(data.length).fill(NaN);
      for (const [i, s, stop, target] of req.signals) {
        if (i >= data.length) continue;
        side[i] = s; sl[i] = stop; tp[i] = target;
      }
      return { side, sl, tp };
    },
  };
} else {
  strategy = new REGISTRY[req.strategy]();
}
const r = runBacktest(df, strategy, req.config ?? {});
const out = {
  timestamps: Array.from(df.ts),
  balance: Array.from(r.balance), equity: Array.from(r.equity),
  skipped_undersized: r.skippedUndersized, partial_blocked: r.partialBlocked,
  trades: r.trades.map((x) => ({
    entry_time: x.entryTime, exit_time: x.exitTime, side: x.side, entry: x.entry, exit: x.exit,
    sl: x.sl, tp: x.tp, risk_dist: x.riskDist, lot: x.lot, risk_usd: x.riskUsd, pnl: x.pnl,
    gross_pnl: x.grossPnl, commission: x.commission, r: x.r, equity_after: x.equityAfter,
    bars_held: x.barsHeld, exit_reason: x.exitReason, session: x.session,
    fills: x.fills.map((f) => ({
      time: f.time, price: f.price, lot: f.lot, reason: f.reason,
      gross_pnl: f.grossPnl, commission: f.commission, pnl: f.pnl,
    })),
  })),
};
process.stdout.write(JSON.stringify(out));
