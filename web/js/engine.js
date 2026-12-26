/* Single-position backtest using bid OHLC and executable bid/ask fills. */

import { addSession } from './data.js';
import { atr } from './indicators.js';
import { MIN_RR, RR_TOL } from './strategies.js';

/** XAUUSD: 1,00 lot = 100 oz, jadi pergerakan $1,00 = $100 per lot. */
export const CONTRACT_SIZE = 100.0;

const MINUTE_MS = 60 * 1000;

/** Parameter akun dan manajemen risiko. Default-nya akun kecil (< $1.000),
 *  risiko 1% — lihat TRADING_PLAN §3.2 soal kenapa akun segitu sering tidak
 *  bisa menegakkan risiko 1% yang sebenarnya. */
export const DEFAULT_CONFIG = {
  initialEquity: 1000.0,
  riskPct: 1.0,
  spread: 0.25, // dalam dollar; gold ritel biasanya $0.15–0.40
  commissionPerLot: 7.0, // round-turn per 1,00 lot
  minLot: 0.01,
  lotStep: 0.01,
  maxLot: 100.0,

  // Saat lot hasil perhitungan < minLot:
  //   "skip" — trade dilewati (jujur: setup ini memang tak terjangkau modalmu)
  //   "min"  — tetap masuk dengan minLot, risiko riil jadi > riskPct
  undersizedPolicy: 'skip',

  // Manajemen posisi (TRADING_PLAN §3.4)
  partialAtR: 1.0,
  partialFraction: 0.5,
  breakevenAtR: 1.0,
  trailAtR: 2.0,
  trailAtrMult: 2.0,
  timeStopBars: 12, // 12 bar M15 = 3 jam

  // Rem risiko (TRADING_PLAN §3.3)
  dailyLossLimitR: 2.0,
  weeklyLossLimitR: 4.0,
  drawdownDeriskPct: 10.0,
  drawdownDeriskFactor: 0.5,

  sessions: ['asia', 'london', 'ny'],
  // { stamp: milidetik UTC, before: menit, after: menit }
  newsBlackout: [],
  slippage: 0,
  minRr: null,
  // Asumsi eksekusi (keputusan owner 24 Des 2026, bukan pasal TRADING_PLAN): setup dilewati
  // bila |open bar entry − close bar sinyal| > nilai ini × ATR(14) bar sinyal, dua arah.
  // Hanya untuk strategi dengan entryGapLimited (breakout, trend). null = tanpa batas.
  maxEntryGapAtr: 0.3,
  timeframeMinutes: 15,
  leverage: null,
  stopOutPct: null,

  // Swap USD per 1,00 lot per rollover, DEBIT di kedua arah. 0 = tanpa swap. Bila > 0,
  // allowance rollover di jendela time stop masuk anggaran risiko; timeStopBars wajib.
  financingPerLotNight: 0,
  rolloverHourUtc: 21,
  tripleWeekday: 2, // Senin = 0
};

const DAY_MS = 86400000;

/** Malam swap untuk rollover hourUtc:00 UTC dalam (opened, closed]; cermin
 *  `engine.rollover_nights` Python (ms bilangan bulat, 1970-01-01 = Kamis). */
export function rolloverNights(openedMs, closedMs, hourUtc, tripleWeekday) {
  let roll = Math.floor(openedMs / DAY_MS) * DAY_MS + hourUtc * 3600000;
  if (roll <= openedMs) roll += DAY_MS;
  let nights = 0;
  while (roll <= closedMs) {
    const weekday = (Math.floor(roll / DAY_MS) + 3) % 7;
    if (weekday < 5) nights += weekday === tripleWeekday ? 3 : 1;
    roll += DAY_MS;
  }
  return nights;
}

function roundLot(lot, step) {
  return Math.floor(lot / step + 1e-9) * step;
}

/* Q3-F4: sizing eksak, cermin `engine.size_position` Python (Fraction). Setiap angka
 * dibaca sebagai desimal terpendeknya (String(x) = repr(x) Python), lalu dihitung
 * dengan BigInt sebagai n / 10^k. Tidak ada toleransi yang menaikkan lot. */
function dec(x) {
  const m = /^(\d+)(?:\.(\d+))?(?:e([+-]?\d+))?$/.exec(String(x));
  if (!m) throw new RangeError(`angka sizing tidak sah: ${x}`);
  const frac = m[2] ?? '';
  let k = frac.length - Number(m[3] ?? 0);
  let n = BigInt(m[1] + frac);
  if (k < 0) {
    n *= 10n ** BigInt(-k);
    k = 0;
  }
  return { n, k };
}

function pow10(k) {
  return 10n ** BigInt(k);
}

function exactSteps(equity, riskPct, riskDist, contractSize, costPerLot, lotStep, maxLot) {
  const e = dec(equity);
  const r = dec(riskPct);
  const d = dec(riskDist);
  const c = dec(contractSize);
  const cost = dec(costPerLot);
  const step = dec(lotStep);
  const max = dec(maxLot);
  // perLot = d*c + cost, dengan penyebut 10^pk.
  const pk = Math.max(d.k + c.k, cost.k);
  const perN = d.n * c.n * pow10(pk - d.k - c.k) + cost.n * pow10(pk - cost.k);
  // budget / (perLot * step) = (e.n r.n / 10^(e.k+r.k) / 100) / (perN step.n / 10^(pk+step.k))
  const num = e.n * r.n * pow10(pk + step.k);
  const den = perN * step.n * 100n * pow10(e.k + r.k);
  let steps = den > 0n && num > 0n ? num / den : 0n;
  const maxSteps = (max.n * pow10(step.k)) / (step.n * pow10(max.k));
  if (steps > maxSteps) steps = maxSteps;
  return steps;
}

function stepsToLot(steps, lotStep) {
  const step = dec(lotStep);
  return Number(`${steps * step.n}e-${step.k}`);
}

function stepsReach(steps, lotStep, minLot) {
  const step = dec(lotStep);
  const min = dec(minLot);
  return steps * step.n * pow10(min.k) >= min.n * pow10(step.k);
}

function blackoutMask(ts, windows) {
  const out = new Uint8Array(ts.length);
  if (!windows || !windows.length) return out;
  for (let i = 0; i < ts.length; i += 1) {
    for (const w of windows) {
      if (ts[i] >= w.stamp - w.before * MINUTE_MS && ts[i] <= w.stamp + w.after * MINUTE_MS) {
        out[i] = 1;
        break;
      }
    }
  }
  return out;
}

function validate(cfg) {
  for (const key of ['initialEquity', 'minLot', 'lotStep', 'maxLot', 'trailAtrMult']) {
    if (!Number.isFinite(cfg[key]) || cfg[key] <= 0) throw new RangeError(`${key} must be finite and positive`);
  }
  for (const key of ['spread', 'slippage', 'commissionPerLot', 'financingPerLotNight']) {
    if (!Number.isFinite(cfg[key]) || cfg[key] < 0) throw new RangeError(`${key} must be finite and nonnegative`);
  }
  for (const key of ['minRr', 'maxEntryGapAtr', 'partialAtR', 'breakevenAtR', 'trailAtR', 'dailyLossLimitR',
    'weeklyLossLimitR', 'leverage', 'stopOutPct']) {
    if (cfg[key] !== null && (!Number.isFinite(cfg[key]) || cfg[key] <= 0)) {
      throw new RangeError(`${key} must be null or finite and positive`);
    }
  }
  for (const key of ['riskPct', 'partialFraction', 'drawdownDeriskPct', 'drawdownDeriskFactor']) {
    const limit = key.endsWith('Pct') ? 100 : 1;
    if (!Number.isFinite(cfg[key]) || cfg[key] <= 0 || cfg[key] > limit) {
      throw new RangeError(`${key} must be in (0, ${limit}]`);
    }
  }
  if (cfg.partialFraction === 1) throw new RangeError('partialFraction must be below 1');
  if (cfg.timeStopBars !== null && (!Number.isInteger(cfg.timeStopBars) || cfg.timeStopBars < 1)) {
    throw new RangeError('timeStopBars must be null or a positive integer');
  }
  if (![5, 15].includes(cfg.timeframeMinutes)) throw new RangeError('timeframeMinutes must be 5 or 15');
  for (const [key, upper] of [['rolloverHourUtc', 23], ['tripleWeekday', 6]]) {
    if (!Number.isInteger(cfg[key]) || cfg[key] < 0 || cfg[key] > upper) {
      throw new RangeError(`${key} must be an integer in [0, ${upper}]`);
    }
  }
  if (cfg.financingPerLotNight > 0 && cfg.timeStopBars === null) {
    throw new RangeError('financingPerLotNight requires timeStopBars (unbounded carry)');
  }
  if (!['skip', 'min'].includes(cfg.undersizedPolicy)) throw new RangeError('undersizedPolicy must be skip or min');
  if (cfg.minLot > cfg.maxLot || [cfg.minLot, cfg.maxLot].some(
    (lot) => Math.abs(roundLot(lot, cfg.lotStep) - lot) > cfg.lotStep * 1e-8,
  )) {
    throw new RangeError('minLot and maxLot must be ordered multiples of lotStep');
  }
  if (cfg.stopOutPct !== null && cfg.leverage === null) throw new RangeError('stopOutPct requires leverage');
}

/** Run one strategy on M5 or M15 bid candles. */
export function runBacktest(rawDf, strategy, userConfig = {}) {
  const cfg = { ...DEFAULT_CONFIG, ...userConfig };
  validate(cfg);
  const minRr = cfg.minRr ?? strategy.minRr ?? MIN_RR;
  if (!Number.isFinite(minRr) || minRr <= 0) throw new RangeError('strategy minRr must be finite and positive');
  const df = addSession(rawDf);
  df.atr = atr(df, 14);
  const sig = strategy.generate(df);
  const n = df.length;
  const { high: highs, low: lows, open: opens, close: closes, ts } = df;
  const blackout = blackoutMask(ts, cfg.newsBlackout);
  const sessionSet = new Set(cfg.sessions);
  const dailyR = new Map();
  const weeklyR = new Map();
  const trades = [];
  const balances = new Float64Array(n).fill(cfg.initialEquity);
  const equities = balances.slice();
  // Setup yang sampai ke titik entry tetapi dilewati, dihitung sekali menurut penyebab pertama.
  let skippedEntryTime = 0; // bar berikutnya bukan bar entry yang diminta sinyal (entryAt)
  let skippedGap = 0;
  let skippedRr = 0; // termasuk SL yang sudah terlewati di open: RR-nya tidak ada
  let skippedUndersized = 0;
  let partialBlocked = 0;
  let balance = cfg.initialEquity;
  let equity = balance;
  let peakEquity = balance;
  let derisked = false;
  const barMs = cfg.timeframeMinutes * 60000;
  let pos = null;

  function nights(position, stampMs) {
    if (!(cfg.financingPerLotNight > 0)) return 0;
    return rolloverNights(position.entryTime, stampMs, cfg.rolloverHourUtc, cfg.tripleWeekday);
  }

  function settleFill(price, lot, reason, index) {
    const grossPnl = pos.side * (price - pos.entry) * lot * CONTRACT_SIZE;
    const commission = cfg.commissionPerLot * lot;
    const financing = nights(pos, ts[index]) * cfg.financingPerLotNight * lot;
    const pnl = grossPnl - commission - financing;
    pos.grossPnl += grossPnl;
    pos.commission += commission;
    pos.financing += financing;
    pos.realisedPnl += pnl;
    pos.openLot = Math.max(0, roundLot(pos.openLot - lot, cfg.lotStep));
    pos.fills.push({ time: ts[index], price, lot, reason, grossPnl, commission, financing, pnl });
    balance += pnl;
    const fillR = pnl / pos.riskUsd;
    const day = df.wibDay[index];
    const week = df.weekKey[index];
    dailyR.set(day, (dailyR.get(day) ?? 0) + fillR);
    weeklyR.set(week, (weeklyR.get(week) ?? 0) + fillR);
  }

  function tryPartial(quote, index) {
    if (cfg.partialAtR === null || pos.partialDone) return;
    const { side } = pos;
    const level = pos.entry + side * cfg.partialAtR * pos.riskDist;
    if (side * (pos.tp - level) <= 0 || side * (quote - level) < 0) return;
    const part = roundLot(pos.openLot * cfg.partialFraction, cfg.lotStep);
    const residual = roundLot(pos.openLot - part, cfg.lotStep);
    if (part >= cfg.minLot && residual >= cfg.minLot) {
      settleFill(level, part, 'partial', index);
    } else {
      partialBlocked += 1;
    }
    pos.partialDone = true;
  }

  function size(effectiveEquity, riskDist, carryNights) {
    const costPerLot = cfg.commissionPerLot + cfg.slippage * CONTRACT_SIZE
      + carryNights * cfg.financingPerLotNight;
    const lossPerLot = riskDist * CONTRACT_SIZE + costPerLot;
    if (!(Number.isFinite(riskDist) && Number.isFinite(effectiveEquity)) || riskDist <= 0 || effectiveEquity <= 0) {
      return [0, 0];
    }
    const steps = exactSteps(effectiveEquity, cfg.riskPct, riskDist, CONTRACT_SIZE, costPerLot,
      cfg.lotStep, cfg.maxLot);
    let lot = stepsToLot(steps, cfg.lotStep);
    if (!stepsReach(steps, cfg.lotStep, cfg.minLot)) {
      if (cfg.undersizedPolicy === 'skip') return [0, 0];
      lot = cfg.minLot;
    }
    lot = Math.min(lot, cfg.maxLot);
    return [lot, lot * lossPerLot];
  }

  function mark(position, quote, stampMs) {
    return position.openLot * (
      (position.side * (quote - position.entry) - cfg.slippage) * CONTRACT_SIZE - cfg.commissionPerLot
      - nights(position, stampMs) * cfg.financingPerLotNight
    );
  }

  /** Open bar i terlalu jauh dari close bar i−1 untuk setup dari bar i−1. Hanya memakai open
   *  bar i serta close dan ATR bar i−1, semuanya bid. Tepat di batas masih diterima. */
  function gapExceeded(i) {
    if (cfg.maxEntryGapAtr === null || !strategy.entryGapLimited) return false;
    return !(Math.abs(opens[i] - closes[i - 1]) <= cfg.maxEntryGapAtr * df.atr[i - 1] + RR_TOL);
  }

  function margin(quote, lot) {
    return cfg.leverage === null ? 0 : quote * lot * CONTRACT_SIZE / cfg.leverage;
  }

  function stopOut(position, quote, stampMs) {
    return cfg.stopOutPct !== null
      && 100 * (balance + mark(position, quote, stampMs)) <= cfg.stopOutPct * margin(quote, position.openLot);
  }

  for (let i = 1; i < n; i += 1) {
    const day = df.wibDay[i];
    const week = df.weekKey[i];
    const stamp = ts[i];

    // Reserve the open for a carried position, including open exits.
    if (pos === null && balance > 0 && sessionSet.has(df.session[i]) && !blackout[i]
      && (cfg.dailyLossLimitR === null || (dailyR.get(day) ?? 0) > -cfg.dailyLossLimitR)
      && (cfg.weeklyLossLimitR === null || (weeklyR.get(week) ?? 0) > -cfg.weeklyLossLimitR)) {
      let side = sig.side[i - 1];
      const entryAt = sig.entryAt?.[i - 1];
      if (side && Number.isFinite(entryAt) && stamp !== entryAt) {
        skippedEntryTime += 1;
        side = 0;
      }
      if (side && gapExceeded(i)) {
        skippedGap += 1;
        side = 0;
      }
      const sl = sig.sl[i - 1];
      let tp = sig.tp[i - 1];
      if ((side === 1 || side === -1) && Number.isFinite(sl) && Number.isFinite(tp)) {
        const entry = opens[i] + (side === 1 ? cfg.spread : 0) + side * cfg.slippage;
        const quote = opens[i] + (side === -1 ? cfg.spread : 0);
        const riskDist = side * (entry - sl);
        const tpRr = sig.tpRr?.[i - 1];
        if (Number.isFinite(tpRr)) {
          // TP kelipatan jarak SL dihitung dari entry sebenarnya. Kalau dari close
          // bar sinyal, spread saja sudah menurunkan RR ke bawah minimum.
          tp = entry + side * tpRr * (riskDist + cfg.slippage);
          const level = sig.tpLevel?.[i - 1];
          if (side * (level - tp) > 0) tp = level;
        }
        const reward = side * (tp - entry);
        if (riskDist > 0 && side * (quote - sl) > 0 && reward + 1e-9 >= minRr * (riskDist + cfg.slippage)) {
          let effectiveEquity = equity;
          if (derisked) {
            effectiveEquity *= cfg.drawdownDeriskFactor;
          }
          let carry = 0;
          if (cfg.financingPerLotNight > 0) {
            const holdMs = cfg.timeStopBars * cfg.timeframeMinutes * 60000;
            carry = rolloverNights(stamp, stamp + holdMs, cfg.rolloverHourUtc, cfg.tripleWeekday);
          }
          const [lot, riskUsd] = size(effectiveEquity, riskDist, carry);
          if (lot <= 0) {
            skippedUndersized += 1;
          } else {
            const candidate = {
              side, entry, sl, tp, riskDist, lot, openLot: lot, riskUsd, entryTime: stamp,
              entryIndex: i, strategy: strategy.name ?? 'unknown', session: df.session[i],
              invLevel: sig.invLevel?.[i - 1], realisedPnl: 0, grossPnl: 0, commission: 0,
              financing: 0, carryAllowance: carry, exitAt: sig.exitAt?.[i - 1] ?? NaN,
              partialDone: false, beDone: false, trailing: false, pendingExit: null,
              stopReason: 'sl', fills: [],
            };
            if ((cfg.leverage === null || balance + mark(candidate, quote, stamp) >= margin(entry, lot))
              && !stopOut(candidate, quote, stamp)) {
              pos = candidate;
            }
          }
        } else {
          skippedRr += 1;
        }
      }
    }

    if (pos !== null) {
      const { side } = pos;
      const offset = side === -1 ? cfg.spread : 0;
      const opening = opens[i] + offset;
      const closing = closes[i] + offset;
      const adverse = (side === 1 ? lows[i] : highs[i]) + offset;
      const favorable = (side === 1 ? highs[i] : lows[i]) + offset;
      const barsHeld = i - pos.entryIndex;
      let reason = null;
      let price = opening - side * cfg.slippage;

      // The open is observed before range extremes. Limits keep their order prices.
      if (side * (opening - pos.sl) <= 0) {
        reason = pos.stopReason;
      } else {
        tryPartial(opening, i);
        if (side * (opening - pos.tp) >= 0) {
          reason = 'tp';
          price = pos.tp;
        } else if (pos.pendingExit === 'stop_out' || stopOut(pos, opening, stamp)) {
          reason = 'stop_out';
        } else if (pos.pendingExit) {
          reason = pos.pendingExit;
        } else if (stamp >= pos.exitAt) {
          // Menurut jam, bukan jumlah bar: bar di jam itu bisa hilang dari data.
          reason = 'jam_tutup';
        } else if (side * (adverse - pos.sl) <= 0) {
          // An ambiguous intrabar stop takes precedence over favorable limits.
          reason = pos.stopReason;
          price = pos.sl - side * cfg.slippage;
        } else {
          tryPartial(favorable, i);
          if (side * (favorable - pos.tp) >= 0) {
            reason = 'tp';
            price = pos.tp;
          }
        }
      }

      if (reason === null && i === n - 1) {
        reason = 'end_of_data';
        price = closing - side * cfg.slippage;
      }

      if (reason === null) {
        if (stopOut(pos, closing, stamp + barMs)) {
          pos.pendingExit = 'stop_out';
        } else if ((Number.isFinite(pos.invLevel) && side * (closes[i] - pos.invLevel) < 0)
          || (typeof strategy.invalidate === 'function' && strategy.invalidate(df, i, side))) {
          pos.pendingExit = 'invalidated';
        } else if (cfg.timeStopBars !== null && barsHeld + 1 >= cfg.timeStopBars) {
          pos.pendingExit = 'time_stop';
        }

        // Amend only against the executable-side close and only for a continuing trade.
        if (!pos.pendingExit) {
          const excursion = side * (favorable - pos.entry) / pos.riskDist;
          if (cfg.breakevenAtR !== null && !pos.beDone && excursion >= cfg.breakevenAtR) {
            const level = pos.entry + side * (cfg.commissionPerLot / CONTRACT_SIZE + cfg.slippage);
            if (side * (level - pos.sl) > 0 && side * (closing - level) > 0) {
              pos.sl = level;
              pos.stopReason = 'be_stop';
              pos.beDone = true;
            }
          }
          if (cfg.trailAtR !== null && excursion >= cfg.trailAtR) pos.trailing = true;
          if (pos.trailing && Number.isFinite(df.atr[i])) {
            const level = closing - side * cfg.trailAtrMult * df.atr[i];
            if (side * (level - pos.sl) > 0 && side * (closing - level) > 0) {
              pos.sl = level;
              pos.stopReason = 'trail_stop';
            }
          }
        }
      }

      if (reason !== null) {
        settleFill(price, pos.openLot, reason, i);
        const r = pos.realisedPnl / pos.riskUsd;
        trades.push({
          entryTime: pos.entryTime, exitTime: stamp, side, strategy: pos.strategy, session: pos.session,
          entry: pos.entry, exit: price, sl: pos.sl, tp: pos.tp, riskDist: pos.riskDist, lot: pos.lot,
          riskUsd: pos.riskUsd, pnl: pos.realisedPnl, r, barsHeld, exitReason: reason,
          equityAfter: balance, grossPnl: pos.grossPnl, commission: pos.commission, fills: pos.fills,
          financing: pos.financing, carryOverrun: nights(pos, stamp) > pos.carryAllowance,
          tutupTerlambat: stamp > pos.exitAt,
        });
        pos = null;
      }
    }

    equity = balance;
    if (pos !== null) equity += mark(pos, closes[i] + (pos.side === -1 ? cfg.spread : 0), stamp + barMs);
    // TRADING_PLAN §3.4: risiko dipotong sampai equity kembali ke puncak lama.
    if (equity >= peakEquity) {
      peakEquity = equity;
      derisked = false;
    } else if (equity <= peakEquity * (1 - cfg.drawdownDeriskPct / 100)) {
      derisked = true;
    }
    balances[i] = balance;
    equities[i] = equity;
  }

  return {
    trades, equity: equities, balance: balances, ts, skippedEntryTime, skippedGap, skippedRr, skippedUndersized,
    partialBlocked, config: cfg,
  };
}
