import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

import { parseCsv } from '../js/data.js';
import { runBacktest } from '../js/engine.js';
import { barsPerYear, passes, summarise } from '../js/metrics.js';

const cases = JSON.parse(readFileSync(new URL('./engine_cases.json', import.meta.url), 'utf8'));
const defaults = {
  initialEquity: 10000, spread: 0, commissionPerLot: 0,
  partialAtR: null, breakevenAtR: null, trailAtR: null, timeStopBars: null,
};

function camel(key) {
  return key.replace(/_([a-z])/g, (_, letter) => letter.toUpperCase());
}

function check(actual, expected, label) {
  if (typeof expected === 'number') {
    assert.ok(Math.abs(actual - expected) <= 1e-8, `${label}: got ${actual}, expected ${expected}`);
  } else {
    assert.equal(actual, expected, label);
  }
}

function fields(actual, expected, label, map = camel) {
  for (const [key, value] of Object.entries(expected)) {
    check(actual[map(key)], value, `${label}.${key}`);
  }
}

function data(bars, minutes, timestamps) {
  const csv = bars.map((bar, i) => {
    const stamp = timestamps?.[i] ?? new Date(Date.UTC(2026, 2, 2, 7, i * minutes)).toISOString();
    const date = stamp.slice(0, 10).replaceAll('-', '.');
    return `${date},${stamp.slice(11, 16)},${bar.join(',')},1`;
  });
  return parseCsv(['DATE,TIME,OPEN,HIGH,LOW,CLOSE,TICKVOL', ...csv].join('\n'), 0);
}

function strategy(signals, times = {}) {
  return {
    generate(df) {
      const side = new Int8Array(df.length);
      const [sl, tp, invLevel] = Array.from({ length: 3 }, () => new Float64Array(df.length).fill(NaN));
      for (const [i, s, stop, target, invalidation = NaN] of signals) {
        side[i] = s;
        sl[i] = stop;
        tp[i] = target;
        invLevel[i] = invalidation;
      }
      const at = Object.entries(times).map(([key, stamp]) => [camel(key), new Float64Array(df.length).fill(Date.parse(stamp))]);
      return { side, sl, tp, invLevel, ...Object.fromEntries(at) };
    },
  };
}

for (const [name, item] of Object.entries(cases)) {
  const config = { ...defaults, ...Object.fromEntries(
    Object.entries(item.config ?? {}).map(([key, value]) => [camel(key), value]),
  ) };
  const df = data(item.bars, config.timeframeMinutes ?? 15, item.timestamps);
  const result = runBacktest(df, strategy(item.signals ?? [[0, 1, 98, 104]], item.signal_times), config);
  assert.equal(result.trades.length, item.expected.length, name);
  if (item.partial_blocked !== undefined) assert.equal(result.partialBlocked, item.partial_blocked, name);
  result.trades.forEach((trade, i) => {
    fields({
      ...trade, entryBar: df.ts.indexOf(trade.entryTime), exitBar: df.ts.indexOf(trade.exitTime),
    }, item.expected[i], `${name} trade ${i}`);
    check(trade.grossPnl - trade.commission - trade.financing, trade.pnl, `${name} net ledger`);
    check(trade.fills.reduce((sum, fill) => sum + fill.pnl, 0), trade.pnl, `${name} fills ledger`);
    check(trade.fills.reduce((sum, fill) => sum + fill.lot, 0), trade.lot, `${name} lot ledger`);
  });
  if (item.fills) {
    const fills = result.trades[0].fills;
    assert.equal(fills.length, item.fills.length, name);
    fills.forEach((fill, i) => fields({ ...fill, bar: df.ts.indexOf(fill.time) }, item.fills[i], name));
  }
  for (const field of ['balance', 'equity']) {
    item[field]?.forEach((value, i) => check(result[field][i], value, `${name} ${field}[${i}]`));
  }
  const final = result.trades.reduce((balance, trade) => balance + trade.pnl, config.initialEquity);
  check(result.balance.at(-1), final, `${name} final balance`);
  check(result.equity.at(-1), final, `${name} final equity`);
  if (item.summary) {
    fields(summarise(result.trades, result.equity, config.initialEquity), item.summary, name, (key) => key);
  }
}

const invalidConfigs = [
  { spread: -1 }, { riskPct: 101 }, { slippage: NaN }, { commissionPerLot: Infinity },
  { minLot: 0 }, { lotStep: 0 }, { minLot: 0.1, maxLot: 0.09 }, { maxLot: 0.015 },
  { partialFraction: 1 }, { timeStopBars: 1.5 }, { timeframeMinutes: 10 },
  { stopOutPct: 100 }, { leverage: 0 }, { undersizedPolicy: 'force' },
  { financingPerLotNight: -1 }, { financingPerLotNight: 1, timeStopBars: null },
  { rolloverHourUtc: 24 }, { tripleWeekday: 7 }, { rolloverHourUtc: 1.5 },
];
for (const config of invalidConfigs) {
  assert.throws(() => runBacktest(data([[100, 100, 100, 100]], 15), strategy([]), config), RangeError);
}

for (const [minutes, annualBars, expected] of [[5, 72576, 190.49], [15, 24192, 109.98]]) {
  assert.equal(barsPerYear(minutes), annualBars);
  const { sharpe } = summarise([{ pnl: 25, r: 1, barsHeld: 1 }], [100, 125, 125], 100, minutes);
  assert.equal(Number(sharpe.toFixed(2)), expected);
}
console.log(`✓ ${Object.keys(cases).length} manual execution, ${invalidConfigs.length} invalid config, 2 annualization cases`);


for (const [win, trough, totalR, failure] of [
  [129.96, 85, 30.002, 'profit factor'], [130, 84.996, 30.002, 'max drawdown'],
  // T3 (owner, 24 Des 2026): tepat 0,15R (total 30R / 200 trade) tidak lolos.
  [130, 85, 29.992, 'expectancy'], [130, 85, 30, 'expectancy'], [130, 85, 30.002, null],
]) {
  const trades = Array.from({ length: 200 }, (_, i) => ({
    pnl: i === 0 ? win : i === 1 ? -100 : 0,
    r: i === 0 ? totalR : 0,
    barsHeld: 1,
  }));
  const { ok, reasons } = passes(summarise(trades, [100, trough], 100));
  assert.equal(ok, failure === null, failure ?? 'exact thresholds');
  if (failure) {
    assert.equal(reasons.length, 1);
    assert.ok(reasons[0].startsWith(failure));
  }
}
console.log('✓ 5 pass/fail precision boundary cases');

// Batas gap entry, cermin tests/test_entry_gap.py: ATR(14) bar sinyal = 8, jadi batasnya 2,40.
// BUY dan SELL, searah dan melawan posisi, tepat di batas dan 0,01 di atasnya.
let gapCases = 0;
for (const side of [1, -1]) {
  for (const direction of [1, -1]) {
    for (const [gap, limited, skipped] of [[2.4, true, 0], [2.41, true, 1], [2.41, false, 0]]) {
      const open = 4000 + direction * gap;
      const df = data([[4000, 4004, 3996, 4000], [4000, 4004, 3996, 4000], [open, open + 1, open - 1, open]], 15);
      const strat = { ...strategy([[1, side, 4000 - side * 10, 4000 + side * 60]]), entryGapLimited: limited };
      const result = runBacktest(df, strat, { ...defaults, initialEquity: 50000 });
      const label = `gap ${direction * gap}, side ${side}, limited ${limited}`;
      assert.equal(result.skippedGap, skipped, label);
      assert.equal(result.trades.length, 1 - skipped, label);
      assert.equal(result.skippedRr + result.skippedUndersized, 0, label);
      gapCases += 1;
    }
  }
}
for (const maxEntryGapAtr of [0, -1, NaN]) {
  assert.throws(() => runBacktest(data([[100, 100, 100, 100]], 15), strategy([]), { maxEntryGapAtr }), RangeError);
}
console.log(`✓ ${gapCases} entry gap boundary cases`);
