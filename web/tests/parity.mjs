/* Uji paritas: port JavaScript harus menghasilkan angka yang sama dengan engine
 * Python, sampai ke tiap trade.
 *
 *     node web/tests/parity.mjs
 *
 * Fixture-nya dibuat oleh make_fixture.py. Kalau uji ini merah setelah kamu
 * mengubah sesuatu di web/js/, artinya web dan CLI sudah bercerita beda tentang
 * strategi yang sama — dan itu jauh lebih berbahaya daripada sekadar bug tampilan.
 */

import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';

import { parseCsv } from '../js/data.js';
import { runBacktest } from '../js/engine.js';
import { passes, summarise } from '../js/metrics.js';
import { REGISTRY } from '../js/strategies.js';
import './engine_regression.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));

const CONFIGS = {
  default: {},
  min_lot_no_partial: {
    undersizedPolicy: 'min',
    partialAtR: null,
    riskPct: 0.5,
    spread: 0.4,
  },
  big_account_no_trail: {
    initialEquity: 50000,
    riskPct: 2.0,
    trailAtR: null,
    commissionPerLot: 0,
    sessions: ['london', 'ny'],
    timeStopBars: 24,
  },
  overnight_financing: {
    initialEquity: 10000,
    timeStopBars: 48,
    financingPerLotNight: 74.75,
    rolloverHourUtc: 21,
  },
};

// Kasus dengan gap: data yang sama, level digeser menurut expected.gap_steps.
const GAP_CONFIGS = {
  gap_default: {},
  gap_stress: { initialEquity: 10000, spread: 0.375, commissionPerLot: 10.5, slippage: 0.1 },
};

// Fixture menyimpan ringkasan hingga 8 desimal. Verdict memakai nilai mentah.
const SUMMARY_TOL = 1e-7;
const TRADE_TOL = 1e-6;

let failures = 0;
const problems = [];

function fail(message) {
  failures += 1;
  if (problems.length < 25) problems.push(message);
}

function near(actual, expected, tol) {
  if (expected === null || expected === undefined) return actual === expected;
  if (typeof expected === 'string') {
    const asNumber = Number(expected);
    if (expected === 'inf' || expected === 'Infinity') return actual === Infinity;
    if (!Number.isNaN(asNumber)) return Math.abs(actual - asNumber) <= tol;
    return actual === expected;
  }
  if (typeof expected !== 'number') return actual === expected;
  if (!Number.isFinite(expected)) return actual === expected;
  return Math.abs(actual - expected) <= tol;
}

const expected = JSON.parse(readFileSync(join(HERE, 'expected.json'), 'utf8'));
const csv = gunzipSync(readFileSync(join(HERE, 'fixture.csv.gz'))).toString('utf8');
const df = parseCsv(csv, 0);

if (df.length !== expected.bars) {
  fail(`jumlah bar: JS ${df.length} vs Python ${expected.bars}`);
}

/** Cermin `apply_gaps` di make_fixture.py: geser OHLC dalam sen bulat. */
function applyGaps(source, steps) {
  const out = { ...source };
  for (const key of ['open', 'high', 'low', 'close']) {
    let shift = 0;
    out[key] = source[key].map((price, i) => {
      shift += steps[i];
      return (Math.round(price * 100) + shift) / 100;
    });
  }
  return out;
}

const TRADE_FIELDS = {
  side: TRADE_TOL,
  entry: TRADE_TOL,
  exit: TRADE_TOL,
  sl: TRADE_TOL,
  tp: TRADE_TOL,
  risk_dist: TRADE_TOL,
  lot: TRADE_TOL,
  risk_usd: TRADE_TOL,
  pnl: 1e-6,
  gross_pnl: 1e-6,
  commission: 1e-6,
  financing: 1e-6,
  equity_after: 1e-6,
  r: 1e-9,
  bars_held: 0,
};

const JS_FIELD = {
  risk_dist: 'riskDist',
  risk_usd: 'riskUsd',
  bars_held: 'barsHeld',
  exit_reason: 'exitReason',
  gross_pnl: 'grossPnl',
  equity_after: 'equityAfter',
};

/** Bandingkan satu hasil JS dengan hasil Python: trade, fill, kurva, ringkasan dan verdict. */
function compare(caseKey, want, result) {
  const got = summarise(result.trades, result.equity, result.config.initialEquity, result.config.timeframeMinutes);

  if (result.trades.length !== want.trades.length) {
    fail(
      `${caseKey}: jumlah trade JS ${result.trades.length} vs Python ${want.trades.length}`,
    );
  }
  for (const [field, key] of [['skippedGap', 'skipped_gap'], ['skippedRr', 'skipped_rr'],
    ['skippedUndersized', 'skipped_undersized'], ['partialBlocked', 'partial_blocked']]) {
    if (result[field] !== want[key]) fail(`${caseKey}: ${key} JS ${result[field]} vs Python ${want[key]}`);
  }

  const count = Math.min(result.trades.length, want.trades.length);
  for (let i = 0; i < count; i += 1) {
    const a = result.trades[i];
    const b = want.trades[i];

    const entryIso = new Date(a.entryTime).toISOString().replace('.000Z', '+00:00');
    if (entryIso !== b.entry_time) {
      fail(`${caseKey} trade ${i}: entry_time JS ${entryIso} vs Python ${b.entry_time}`);
    }
    const exitIso = new Date(a.exitTime).toISOString().replace('.000Z', '+00:00');
    if (exitIso !== b.exit_time) {
      fail(`${caseKey} trade ${i}: exit_time JS ${exitIso} vs Python ${b.exit_time}`);
    }
    if (a.fills.length !== b.fills.length) fail(`${caseKey} trade ${i}: fill count differs`);
    a.fills.slice(0, b.fills.length).forEach((fill, index) => {
      const expectedFill = b.fills[index];
      const time = new Date(fill.time).toISOString().replace('.000Z', '+00:00');
      if (time !== expectedFill.time || fill.reason !== expectedFill.reason) {
        fail(`${caseKey} trade ${i} fill ${index}: time or reason differs`);
      }
      for (const field of ['price', 'lot', 'gross_pnl', 'commission', 'financing', 'pnl']) {
        if (!near(fill[JS_FIELD[field] ?? field], expectedFill[field], TRADE_TOL)) {
          fail(`${caseKey} trade ${i} fill ${index}: ${field} differs`);
        }
      }
    });
    for (const [field, tol] of Object.entries(TRADE_FIELDS)) {
      const actual = a[JS_FIELD[field] ?? field];
      if (!near(actual, b[field], tol)) {
        fail(`${caseKey} trade ${i}: ${field} JS ${actual} vs Python ${b[field]}`);
      }
    }
    if (a.carryOverrun !== b.carry_overrun) {
      fail(`${caseKey} trade ${i}: carry_overrun JS ${a.carryOverrun} vs Python ${b.carry_overrun}`);
    }
    if (a.exitReason !== b.exit_reason) {
      fail(`${caseKey} trade ${i}: exit_reason JS ${a.exitReason} vs Python ${b.exit_reason}`);
    }
    if (a.session !== b.session) {
      fail(`${caseKey} trade ${i}: session JS ${a.session} vs Python ${b.session}`);
    }
  }

  for (const [i, balance, equity] of want.curves) {
    if (!near(result.balance[i], balance, TRADE_TOL) || !near(result.equity[i], equity, TRADE_TOL)) {
      fail(`${caseKey} bar ${i}: balance or equity differs`);
    }
  }
  if (passes(got).ok !== want.passes) fail(`${caseKey}: verdict differs`);
  for (const [key, value] of Object.entries(want.summary)) {
    if (key === 'note') continue;
    if (!near(got[key], value, SUMMARY_TOL)) {
      fail(`${caseKey} summary.${key}: JS ${got[key]} vs Python ${value}`);
    }
  }
}

const gapped = applyGaps(df, expected.gap_steps);
const RUNS = [
  ...Object.entries(CONFIGS).map(([name, cfg]) => [name, cfg, df]),
  ...Object.entries(GAP_CONFIGS).map(([name, cfg]) => [name, cfg, gapped]),
];
const covered = new Set();

for (const [cfgName, cfg, bars] of RUNS) {
  for (const stratName of Object.keys(REGISTRY)) {
    const caseKey = `${cfgName}/${stratName}`;
    covered.add(caseKey);
    const want = expected.cases[caseKey];
    if (!want) {
      fail(`kasus ${caseKey} tidak ada di expected.json`);
      continue;
    }

    const strategy = new REGISTRY[stratName]();
    const result = runBacktest(bars, strategy, cfg);
    compare(caseKey, want, result);
  }
}

for (const key of Object.keys(expected.cases)) {
  if (!covered.has(key)) fail(`kasus ${key} ada di expected.json tetapi tidak dijalankan`);
}
// Fixture gap harus benar-benar menguji batasnya: ada yang dilewati, ada yang tetap jadi trade.
for (const cfgName of Object.keys(GAP_CONFIGS)) {
  for (const stratName of Object.keys(REGISTRY)) {
    const want = expected.cases[`${cfgName}/${stratName}`];
    if (!want?.trades.length) fail(`${cfgName}/${stratName}: fixture gap tidak menghasilkan trade`);
    if (want && (stratName === 'smc') !== (want.skipped_gap === 0)) {
      fail(`${cfgName}/${stratName}: skipped_gap ${want.skipped_gap} tidak sesuai aturan`);
    }
  }
}

// Riset H1: sinyal dari Python, engine dari JS. Yang diuji adalah aturan jam (entryAt, exitAt)
// pada data yang sebagian bar-nya hilang.
function dropBars(source, drop) {
  const gone = new Set(drop);
  const out = { ...source };
  for (const [key, value] of Object.entries(source)) {
    if (value?.length === source.length && typeof value !== 'string') out[key] = value.filter((_, i) => !gone.has(i));
  }
  out.length = source.length - gone.size;
  return out;
}

function fixedSignals(n, rows) {
  const column = () => new Float64Array(n).fill(NaN);
  const sig = {
    side: new Int8Array(n), sl: column(), tp: column(), tpRr: column(), entryAt: column(), exitAt: column(),
  };
  for (const [i, ...values] of rows) Object.keys(sig).forEach((key, k) => { sig[key][i] = values[k]; });
  return { name: 'h1', entryGapLimited: true, generate: () => sig };
}

const H1_COSTS = {
  base: { spread: 0.25, commissionPerLot: 7, slippage: 0 },
  biaya_stress: { spread: 0.375, commissionPerLot: 10.5, slippage: 0.1 },
};
const h1Bars = dropBars(gapped, expected.h1.drop);
let late = 0;
for (const [key, want] of Object.entries(expected.h1.cases)) {
  const caseKey = `h1:${key}`;
  const cfg = { initialEquity: 10000, riskPct: 0.5, ...H1_COSTS[key.split('/')[0]] };
  const result = runBacktest(h1Bars, fixedSignals(h1Bars.length, want.signals), cfg);
  compare(caseKey, want, result);
  if (result.skippedEntryTime !== want.skipped_entry_time) fail(`${caseKey}: skipped_entry_time differs`);
  result.trades.forEach((trade, i) => {
    if (trade.tutupTerlambat !== want.tutup_terlambat[i]) fail(`${caseKey} trade ${i}: tutup_terlambat differs`);
  });
  late += want.tutup_terlambat.filter(Boolean).length;
  if (!want.skipped_entry_time) fail(`${caseKey}: fixture tidak menguji bar entry yang hilang`);
}
if (!late) fail('h1: fixture tidak menguji bar tutup yang hilang');

const allCases = [...Object.values(expected.cases), ...Object.values(expected.h1.cases)];
const caseCount = allCases.length;
if (failures) {
  console.error(`\n✗ ${failures} ketidakcocokan pada ${caseCount} kasus:\n`);
  for (const p of problems) console.error(`  • ${p}`);
  if (failures > problems.length) console.error(`  … dan ${failures - problems.length} lagi`);
  process.exit(1);
}

const totalTrades = allCases.reduce((a, c) => a + c.trades.length, 0);
console.log(`✓ paritas JS ↔ Python cocok: ${caseCount} kasus, ${totalTrades} trade, ${df.length} bar`);
