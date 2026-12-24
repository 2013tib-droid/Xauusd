/* Kunci jaminan "tidak ada lookahead" di port JavaScript — padanan
 * tests/test_no_lookahead.py.
 *
 *     node web/tests/no_lookahead.mjs
 *
 * Dua cara yang saling melengkapi, dijalankan di fixture paritas yang sama
 * dengan sisi Python:
 *
 *   • Pemotongan — hitung ulang dengan data yang berhenti di bar t; semua nilai
 *     sampai t harus identik dengan versi data penuh.
 *   • Perturbasi masa depan — bar ≤ t dibiarkan, bar > t diacak. Hasil ≤ t
 *     tidak boleh berubah satu bit pun.
 *
 * Ditambah tiga jaminan engine: entry selalu di open bar sesudah bar sinyal,
 * sinyal di bar terakhir tidak pernah terisi, dan bar yang menyentuh SL dan TP
 * sekaligus dihitung SL. Kalau ada yang merah, itu kebocoran — bukan tes rewel.
 */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { gunzipSync } from 'node:zlib';

import { addSession, parseCsv } from '../js/data.js';
import { runBacktest } from '../js/engine.js';
import { HOUR_MS, adx, atr, ema, htfBias, swingHigh, swingLow } from '../js/indicators.js';
import { REGISTRY, SmartMoney } from '../js/strategies.js';

const HERE = dirname(fileURLToPath(import.meta.url));
const BARS = 8000;
const MIN_MS = 60 * 1000;

const csv = gunzipSync(readFileSync(join(HERE, 'fixture.csv.gz'))).toString('utf8');
const base = slice(parseCsv(csv, 0), BARS);

let checks = 0;

/* ---------------------------------------------------------------- utilitas */

function slice(df, end) {
  const out = { length: end };
  for (const key of ['ts', 'open', 'high', 'low', 'close', 'volume']) out[key] = df[key].slice(0, end);
  return out;
}

function clone(df) {
  return slice(df, df.length);
}

/** PRNG deterministik (mulberry32). */
function prng(seed) {
  let a = seed >>> 0;
  return () => {
    a += 0x6d2b79f5;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function gauss(rand) {
  let u = 0;
  while (u === 0) u = rand();
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rand());
}

/** Ganti semua bar > t dengan OHLC acak yang konsisten. Mode bergantian:
 *  lompatan liar, tren kuat satu arah, dan pasar yang nyaris diam. */
function perturb(df, t, seed) {
  const out = clone(df);
  const rand = prng(seed * 7919 + 17);
  const mode = seed % 3;
  let level = df.close[t] * (mode === 0 ? (rand() < 0.5 ? 0.9 : 1.1) : 1);
  const drift = mode === 1 ? (rand() < 0.5 ? -1.5 : 1.5) : 0;
  const sd = mode === 0 ? 6 : mode === 1 ? 1 : 0.05;
  const wickSd = mode === 2 ? 0.02 : 2;
  let open = level + gauss(rand) * 3;
  for (let i = t + 1; i < df.length; i += 1) {
    level += drift + gauss(rand) * sd;
    const close = level;
    out.open[i] = open;
    out.close[i] = close;
    out.high[i] = Math.max(open, close) + Math.abs(gauss(rand) * wickSd);
    out.low[i] = Math.min(open, close) - Math.abs(gauss(rand) * wickSd);
    open = close;
  }
  return out;
}

function prepare(df) {
  const out = addSession(df);
  out.atr = atr(out, 14);
  return out;
}

function sample(rand, items, k) {
  const pool = [...items];
  const picked = [];
  while (picked.length < k && pool.length) picked.push(pool.splice(Math.floor(rand() * pool.length), 1)[0]);
  return picked;
}

/** Titik potong: acak + batas H1/H4/hari WIB/UTC + titik tambahan (bar sinyal). */
function cutPoints(df, extra = []) {
  const rand = prng(2026);
  const n = df.length;
  const lo = 300;
  const picks = new Set();
  for (let k = 0; k < 12; k += 1) picks.add(lo + Math.floor(rand() * (n - 5 - lo)));
  const boundaries = [
    (ts) => ts % (4 * HOUR_MS) === 0,
    (ts) => ts % HOUR_MS === 0,
    (ts) => (ts + 7 * HOUR_MS) % (24 * HOUR_MS) === 0,
    (ts) => ts % (24 * HOUR_MS) === 0,
  ];
  for (const isBoundary of boundaries) {
    const hits = [];
    for (let i = lo + 1; i < n - 5; i += 1) if (isBoundary(df.ts[i])) hits.push(i);
    for (const b of sample(rand, hits, 3)) [b - 1, b, b + 1].forEach((x) => picks.add(x));
  }
  for (const e of extra) if (e >= lo && e < n - 1) [e - 1, e, e + 1, e + 2].forEach((x) => picks.add(x));
  return [...picks].sort((a, b) => a - b);
}

function same(a, b) {
  return a === b || (Number.isNaN(a) && Number.isNaN(b));
}

function assertPrefix(full, part, t, label) {
  for (let i = 0; i <= t; i += 1) {
    if (!same(full[i], part[i])) {
      assert.fail(`${label}: kebocoran — nilai di bar ${i} (≤ t=${t}) berubah: ${full[i]} (data penuh) vs ${part[i]}`);
    }
  }
  checks += 1;
}

/* ------------------------------------------------- indikator dan bias H4/H1 */

const INDICATORS = {
  ema20: (d) => ema(d.close, 20),
  ema50: (d) => ema(d.close, 50),
  atr14: (d) => atr(d, 14),
  adx14: (d) => adx(d, 14),
  swingHigh: (d) => swingHigh(d),
  swingLow: (d) => swingLow(d),
  biasH4: (d) => htfBias(d, 4 * HOUR_MS),
  biasH1: (d) => htfBias(d, HOUR_MS),
  smcPoolHigh: (d) => new SmartMoney().liquidityPools(addSession(d)).poolHigh,
  smcPoolLow: (d) => new SmartMoney().liquidityPools(addSession(d)).poolLow,
};

const basePoints = cutPoints(base);
for (const [name, fn] of Object.entries(INDICATORS)) {
  const full = fn(base);
  basePoints.forEach((t, k) => {
    assertPrefix(full, fn(slice(base, t + 1)), t, `${name} potong@${t}`);
    assertPrefix(full, fn(perturb(base, t, k)), t, `${name} perturbasi@${t}`);
  });
}

// Bias di sepanjang periode HTF P ditentukan sebelum P dibuka: mengacak P dan
// semua sesudahnya tidak menggeser bias di P, dan bias konstan di dalam P.
for (const [label, period] of [['4h', 4 * HOUR_MS], ['1h', HOUR_MS]]) {
  const bias = htfBias(base, period);
  const starts = [];
  for (let i = 301; i < base.length - 20; i += 1) if (base.ts[i] % period === 0) starts.push(i);
  for (const s of sample(prng(4), starts, 25)) {
    let end = s;
    while (end < base.length && base.ts[end] < base.ts[s] + period) end += 1;
    const got = htfBias(perturb(base, s - 1, s), period);
    for (let i = s; i < end; i += 1) {
      assert.equal(got[i], bias[i], `bias ${label} periode ${new Date(base.ts[s]).toISOString()}`);
      assert.equal(got[i], got[s], `bias ${label} berubah di tengah periode`);
    }
    checks += 1;
  }
}

/* ------------------------------------------------------------ sinyal strategi */

const SIGNAL_COLS = ['side', 'sl', 'tp', 'invLevel'];
const prepared = prepare(base);

for (const [name, Strategy] of Object.entries(REGISTRY)) {
  const strat = new Strategy();
  const full = strat.generate(prepared);
  const signalBars = [];
  full.side.forEach((s, i) => { if (s !== 0) signalBars.push(i); });
  assert.ok(signalBars.length >= 3, `${name}: data uji tidak menghasilkan cukup sinyal`);

  cutPoints(base, signalBars).forEach((t, k) => {
    for (const [how, df] of [['potong', slice(base, t + 1)], ['perturbasi', perturb(base, t, k)]]) {
      const s = new Strategy();
      const pdf = prepare(df);
      const got = s.generate(pdf);
      for (const col of SIGNAL_COLS) assertPrefix(full[col], got[col], t, `${name}.${col} ${how}@${t}`);
      if (typeof s.invalidate === 'function') {
        for (let i = Math.max(0, t - 8); i <= t; i += 1) {
          for (const side of [1, -1]) {
            assert.equal(s.invalidate(pdf, i, side), strat.invalidate(prepared, i, side),
              `${name}.invalidate ${how}@${t} bar ${i}`);
          }
        }
      }
    }
  });

  // Kasus briefing: sinyal di bar terakhir data = sinyal yang kelak tercatat di bar itu.
  for (const t of signalBars) {
    const last = new Strategy().generate(prepare(slice(base, t + 1)));
    for (const col of SIGNAL_COLS) {
      assert.ok(same(last[col][t], full[col][t]), `${name}.${col} di bar terakhir @${t}`);
    }
  }
  checks += 1;
}

/* --------------------------------------------------------------------- engine */

const ENGINE_CONFIGS = {
  default: {},
  min_lot: { undersizedPolicy: 'min', partialAtR: null },
};

function closedBy(result, stamp) {
  return result.trades
    .filter((t) => t.exitTime <= stamp)
    .map((t) => [t.entryTime, t.exitTime, t.side, t.entry, t.exit, t.sl, t.tp, t.lot, t.pnl,
      t.exitReason, t.fills.length]);
}

for (const [name, Strategy] of Object.entries(REGISTRY)) {
  for (const [cfgName, cfg] of Object.entries(ENGINE_CONFIGS)) {
    const full = runBacktest(base, new Strategy(), cfg);
    assert.ok(full.trades.length, `${name}/${cfgName}: tidak ada trade untuk diuji`);
    const idx = (stamp) => base.ts.indexOf(stamp);
    const marks = full.trades.flatMap((t) => [idx(t.exitTime), idx(t.entryTime)]);
    const rand = prng(9);
    const points = new Set(sample(rand, marks, Math.min(15, full.trades.length)));
    for (let k = 0; k < 5; k += 1) points.add(500 + Math.floor(rand() * (base.length - 505)));

    [...points].sort((a, b) => a - b).forEach((t, k) => {
      const stamp = base.ts[t];
      const noisy = runBacktest(perturb(base, t, k), new Strategy(), cfg);
      assert.deepEqual(closedBy(noisy, stamp), closedBy(full, stamp), `${name}/${cfgName} trade @ ${t}`);
      assertPrefix(full.balance, noisy.balance, t, `${name}/${cfgName} balance @ ${t}`);
      assertPrefix(full.equity, noisy.equity, t, `${name}/${cfgName} equity @ ${t}`);

      // Pemotongan: bar t sendiri ditutup paksa (end_of_data), bandingkan sampai t − 1.
      const cut = runBacktest(slice(base, t + 1), new Strategy(), cfg);
      const prev = base.ts[t - 1];
      assert.deepEqual(closedBy(cut, prev), closedBy(full, prev), `${name}/${cfgName} potong @ ${t}`);
      assertPrefix(full.equity, cut.equity, t - 1, `${name}/${cfgName} equity potong @ ${t}`);
    });
  }
}

// Tiap trade: sinyal di bar i−1, entry di stempel bar i, harga = open bar i
// (+ spread untuk buy, + slippage searah), SL dari sinyal i−1. TP dari sinyal
// i−1, atau kelipatan jarak SL dari entry bila strategi mengisi tpRr. BE/trailing
// dimatikan supaya Trade.sl tidak tergeser.
for (const [name, Strategy] of Object.entries(REGISTRY)) {
  const cfg = { undersizedPolicy: 'min', spread: 0.3, slippage: 0.05, breakevenAtR: null, trailAtR: null };
  const strat = new Strategy();
  const result = runBacktest(base, strat, cfg);
  const sig = strat.generate(prepared);
  assert.ok(result.trades.length, `${name}: tidak ada trade`);
  for (const trade of result.trades) {
    const i = base.ts.indexOf(trade.entryTime);
    assert.ok(i >= 1, `${name}: entry di bar pertama`);
    assert.equal(sig.side[i - 1], trade.side, `${name}: sisi sinyal bar ${i - 1}`);
    assert.equal(trade.sl, sig.sl[i - 1], `${name}: SL dari sinyal bar ${i - 1}`);
    const want = base.open[i] + (trade.side === 1 ? cfg.spread : 0) + trade.side * cfg.slippage;
    assert.ok(Math.abs(trade.entry - want) <= 1e-12, `${name}: entry ${trade.entry} ≠ open berikutnya ${want}`);
    const risk = trade.side * (want - trade.sl) + cfg.slippage;
    let target = want + trade.side * 1.5 * risk;
    if (name === 'smc') target = sig.tp[i - 1];
    else if (trade.side * (sig.tpLevel[i - 1] - target) > 0) target = sig.tpLevel[i - 1];
    assert.ok(Math.abs(trade.tp - target) <= 1e-9, `${name}: TP ${trade.tp} ≠ ${target}`);
    assert.ok(trade.side * (trade.tp - want) >= 1.5 * risk - 1e-8, `${name}: RR di bawah 1,5`);
  }
  checks += 1;
}

/* ---------------------------------------------------------- kasus buatan tangan */

const PLAIN = {
  initialEquity: 50000, spread: 0, commissionPerLot: 0, partialAtR: null,
  breakevenAtR: null, trailAtR: null, timeStopBars: null,
};

function bars(rows) {
  const start = Date.UTC(2026, 2, 2, 7, 0);
  const n = rows.length;
  const df = { length: n };
  for (const key of ['ts', 'open', 'high', 'low', 'close', 'volume']) df[key] = new Float64Array(n);
  rows.forEach(([o, h, l, c], i) => {
    df.ts[i] = start + i * 15 * MIN_MS;
    df.open[i] = o;
    df.high[i] = h;
    df.low[i] = l;
    df.close[i] = c;
    df.volume[i] = 1;
  });
  return df;
}

function at(i, side, sl, tp) {
  return {
    generate(df) {
      const n = df.length;
      const out = {
        side: new Int8Array(n),
        sl: new Float64Array(n).fill(NaN),
        tp: new Float64Array(n).fill(NaN),
        invLevel: new Float64Array(n).fill(NaN),
      };
      out.side[i] = side;
      out.sl[i] = sl;
      out.tp[i] = tp;
      return out;
    },
  };
}

// Sinyal di bar terakhir belum punya "open berikutnya".
assert.equal(runBacktest(bars(Array(4).fill([4000, 4001, 3999, 4000])), at(3, 1, 3990, 4030), PLAIN).trades.length, 0,
  'sinyal di bar terakhir tidak boleh terisi');

// Gap: close bar sinyal 4001, open berikutnya 4020 → entry 4020, bukan 4001.
{
  const df = bars([[4000, 4002, 3998, 4001], [4020, 4021, 4019, 4020], [4020, 4021, 4019, 4020]]);
  const trade = runBacktest(df, at(0, 1, 3990, 4080), PLAIN).trades[0];
  assert.equal(trade.entry, 4020, 'entry harus open bar berikutnya');
  assert.equal(trade.entryTime, df.ts[1]);
}

// Bar yang menyentuh SL dan TP sekaligus → SL, untuk buy/sell dan beberapa varian.
for (const side of [1, -1]) {
  for (const variant of ['plain', 'partial', 'costs', 'entry_bar']) {
    const cfg = { ...PLAIN };
    if (variant === 'partial') Object.assign(cfg, { partialAtR: 1, breakevenAtR: 1, trailAtR: 2 });
    if (variant === 'costs') Object.assign(cfg, { spread: 0.25, commissionPerLot: 7, slippage: 0.1 });
    const entry = 4000;
    const sl = entry - side * 5;
    const tp = entry + side * 20;
    const wide = [entry, entry + 30, entry - 30, entry + side * 3];
    const rows = [[4000, 4001, 3999, 4000], [entry, entry + 1, entry - 1, entry]];
    if (variant === 'entry_bar') rows[1] = wide;
    else rows.push(wide);
    rows.push([4000, 4001, 3999, 4000]);
    const trade = runBacktest(bars(rows), at(0, side, sl, tp), cfg).trades[0];
    const label = `SL+TP satu bar (${variant}, side ${side})`;
    assert.equal(trade.exitReason, 'sl', label);
    assert.ok(!trade.fills.some((f) => f.reason === 'tp' || f.reason === 'partial'), label);
    assert.ok(Math.abs(trade.exit - (sl - side * (cfg.slippage ?? 0))) <= 1e-9, label);
    assert.ok(trade.r < 0, label);
    checks += 1;
  }
}

console.log(`✓ tidak ada lookahead (JS): ${checks} pemeriksaan pada ${base.length} bar fixture`);
