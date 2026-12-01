/* Single-position backtest using bid OHLC and executable bid/ask fills. */

import { addSession } from './data.js';
import { atr } from './indicators.js';
import { MIN_RR } from './strategies.js';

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
  timeframeMinutes: 15,
  leverage: null,
  stopOutPct: null,
};

function roundLot(lot, step) {
  return Math.floor(lot / step + 1e-9) * step;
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
  for (const key of ['spread', 'slippage', 'commissionPerLot']) {
    if (!Number.isFinite(cfg[key]) || cfg[key] < 0) throw new RangeError(`${key} must be finite and nonnegative`);
  }
  for (const key of ['minRr', 'partialAtR', 'breakevenAtR', 'trailAtR', 'dailyLossLimitR',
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
  let skippedUndersized = 0;
  let partialBlocked = 0;
  let balance = cfg.initialEquity;
  let equity = balance;
  let peakEquity = balance;
  let pos = null;

  function settleFill(price, lot, reason, index) {
    const grossPnl = pos.side * (price - pos.entry) * lot * CONTRACT_SIZE;
    const commission = cfg.commissionPerLot * lot;
    const pnl = grossPnl - commission;
    pos.grossPnl += grossPnl;
    pos.commission += commission;
    pos.realisedPnl += pnl;
    pos.openLot = Math.max(0, roundLot(pos.openLot - lot, cfg.lotStep));
    pos.fills.push({ time: ts[index], price, lot, reason, grossPnl, commission, pnl });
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

  function size(effectiveEquity, riskDist) {
    const lossPerLot = riskDist * CONTRACT_SIZE + (cfg.commissionPerLot + cfg.slippage * CONTRACT_SIZE);
    const budget = effectiveEquity * cfg.riskPct / 100;
    let lot = roundLot(budget / lossPerLot, cfg.lotStep);
    if (lot < cfg.minLot) {
      if (cfg.undersizedPolicy === 'skip') return [0, 0];
      lot = cfg.minLot;
    }
    lot = Math.min(lot, cfg.maxLot);
    return [lot, lot * lossPerLot];
  }

  function mark(position, quote) {
    return position.openLot * (
      (position.side * (quote - position.entry) - cfg.slippage) * CONTRACT_SIZE - cfg.commissionPerLot
    );
  }

  function margin(quote, lot) {
    return cfg.leverage === null ? 0 : quote * lot * CONTRACT_SIZE / cfg.leverage;
  }

  function stopOut(position, quote) {
    return cfg.stopOutPct !== null
      && 100 * (balance + mark(position, quote)) <= cfg.stopOutPct * margin(quote, position.openLot);
  }

  for (let i = 1; i < n; i += 1) {
    const day = df.wibDay[i];
    const week = df.weekKey[i];
    const stamp = ts[i];

    // Reserve the open for a carried position, including open exits.
    if (pos === null && balance > 0 && sessionSet.has(df.session[i]) && !blackout[i]
      && (cfg.dailyLossLimitR === null || (dailyR.get(day) ?? 0) > -cfg.dailyLossLimitR)
      && (cfg.weeklyLossLimitR === null || (weeklyR.get(week) ?? 0) > -cfg.weeklyLossLimitR)) {
      const side = sig.side[i - 1];
      const sl = sig.sl[i - 1];
      const tp = sig.tp[i - 1];
      if ((side === 1 || side === -1) && Number.isFinite(sl) && Number.isFinite(tp)) {
        const entry = opens[i] + (side === 1 ? cfg.spread : 0) + side * cfg.slippage;
        const quote = opens[i] + (side === -1 ? cfg.spread : 0);
        const riskDist = side * (entry - sl);
        const reward = side * (tp - entry);
        if (riskDist > 0 && side * (quote - sl) > 0 && reward + 1e-9 >= minRr * (riskDist + cfg.slippage)) {
          let effectiveEquity = equity;
          if (equity < peakEquity * (1 - cfg.drawdownDeriskPct / 100)) {
            effectiveEquity *= cfg.drawdownDeriskFactor;
          }
          const [lot, riskUsd] = size(effectiveEquity, riskDist);
          if (lot <= 0) {
            skippedUndersized += 1;
          } else {
            const candidate = {
              side, entry, sl, tp, riskDist, lot, openLot: lot, riskUsd, entryTime: stamp,
              entryIndex: i, strategy: strategy.name ?? 'unknown', session: df.session[i],
              invLevel: sig.invLevel?.[i - 1], realisedPnl: 0, grossPnl: 0, commission: 0,
              partialDone: false, beDone: false, trailing: false, pendingExit: null,
              stopReason: 'sl', fills: [],
            };
            if ((cfg.leverage === null || balance + mark(candidate, quote) >= margin(entry, lot))
              && !stopOut(candidate, quote)) {
              pos = candidate;
            }
          }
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
        } else if (pos.pendingExit === 'stop_out' || stopOut(pos, opening)) {
          reason = 'stop_out';
        } else if (pos.pendingExit) {
          reason = pos.pendingExit;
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
        if (stopOut(pos, closing)) {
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
        });
        pos = null;
      }
    }

    equity = balance;
    if (pos !== null) equity += mark(pos, closes[i] + (pos.side === -1 ? cfg.spread : 0));
    peakEquity = Math.max(peakEquity, equity);
    balances[i] = balance;
    equities[i] = equity;
  }

  return { trades, equity: equities, balance: balances, ts, skippedUndersized, partialBlocked, config: cfg };
}
