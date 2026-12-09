import { z } from 'zod';

export const version = '2.0.0';
export const frames = ['M1', 'M5', 'M15', 'H1'] as const;
export const signalFrames = ['M5', 'M15'] as const;
export const strategies = ['S01', 'S02', 'S03', 'S04', 'S05'] as const;
export const strategyNames = {
  S01: 'Trend Following', S02: 'Mean Reversion', S03: 'Volatility Breakout',
  S04: 'Session Breakout', S05: 'Regime Adaptive',
} as const;
export type Frame = typeof frames[number];
export type SignalFrame = typeof signalFrames[number];
export type Strategy = typeof strategies[number];

const stamp = z.iso.datetime({ offset: true });

export const stampFraction = (value: string) => value.match(/\.(\d+)/)?.[1] ?? '';
export const stampMs = (value: string | null) => {
  if (!value) return -Infinity;
  const subMillisecond = stampFraction(value).slice(3);
  return Date.parse(value) + (subMillisecond ? Number('0.' + subMillisecond) : 0);
};
const number = z.number();
const count = z.number().int().nonnegative();
const identifier = z.string().min(1);
const identity = z.object({ execution_contract_version: z.literal(version), config_hash: identifier });
const experimental = z.object({ experimental_status: z.literal('EXPERIMENTAL') });
const health = identity.merge(experimental).extend({
  historical_qualification: z.literal('NOT_QUALIFIED'),
  config_hash: identifier.nullable(), ok: z.boolean(), observed_at: stamp, blocking_reasons: z.array(identifier),
});
const source = z.object({ provider: identifier, symbol: identifier, instrument: z.literal('XAUUSD'), synthetic: z.boolean() });
export const quote = z.object({
  kind: z.literal('QUOTE'), provider: identifier, symbol: identifier, bid: number, ask: number,
  market_at: stamp, received_at: stamp, sequence: z.string().nullable(),
}).refine(q => q.bid > 0 && q.ask >= q.bid && stampMs(q.market_at) <= stampMs(q.received_at));
const market = identity.merge(experimental).extend({
  source: source.extend({
    contract_size: number, tick_size: number.positive(), min_lot: number, lot_step: number, max_lot: number,
    quote_currency: identifier, stream_verified: z.boolean(),
  }),
  latest_quote: quote.nullable(), data_age_seconds: number.nullable(), usable: z.boolean(),
}).refine(m => !m.latest_quote || (
  m.source.provider === m.latest_quote.provider && m.source.symbol === m.latest_quote.symbol
));
const account = z.object({ warmup_ready: z.boolean(), missing_data_lock: z.boolean(), account_id: identifier, equity_usd: number });
const system = health.merge(identity).extend({
  dashboard_scope: z.literal('SYNTHETIC_ONLY'), live_broker_signal_readiness: z.literal('BLOCKED'),
  live_broker_connectivity: z.literal('NOT_VERIFIED'), mode: z.literal('SIGNAL_ONLY'),
  connection: z.enum(['CONNECTING', 'CONNECTED', 'DISCONNECTED', 'STOPPED']),
  circuit: z.enum(['CLOSED', 'OPEN', 'HALF_OPEN']), circuit_retry_at: stamp.nullable(),
  generation: count, processed_events: count, last_received_at: stamp.nullable(), last_heartbeat_at: stamp.nullable(),
  calendar: z.enum(['OPEN', 'CLOSED', 'UNKNOWN', 'SESSION_BOUNDARY']), news: z.enum(['CLEAR', 'BLOCKED', 'UNKNOWN']),
  data_valid_until: stamp.nullable(), quote_valid_until: stamp.nullable(), heartbeat_valid_until: stamp.nullable(),
  calendar_valid_until: stamp.nullable(), news_valid_until: stamp.nullable(),
  accounts: z.object({ M5: account, M15: account }), strategy_hash: identifier, engine_baseline: identifier,
});
const ohlc = z.object({ open: number, high: number, low: number, close: number })
  .refine(o => o.low > 0 && o.high >= Math.max(o.open, o.close) && o.low <= Math.min(o.open, o.close));
export const candle = z.object({
  timeframe: z.enum(frames), opens_at: stamp, closes_at: stamp, available_at: stamp,
  bid: ohlc, ask: ohlc, complete: z.literal(true),
}).refine(c => stampMs(c.opens_at) < stampMs(c.closes_at) && stampMs(c.closes_at) <= stampMs(c.available_at));
const historyRow = identity.merge(experimental).extend({
  historical_qualification: z.literal('NOT_QUALIFIED'), signal_id: identifier, experiment_id: identifier,
  account_id: identifier, generation: count, timeframe: z.enum(signalFrames), strategy_id: z.enum(strategies),
  source_strategy_id: z.enum(strategies).nullable(), strategy_version: identifier, strategy_hash: identifier,
  engine_baseline: identifier, reason_codes: z.array(identifier), regime: identifier,
  published_direction: z.enum(['BUY', 'SELL', 'NO_TRADE']), publication_invalidation_reason: z.string().nullable(),
  close_side_reference: number.nullable(), candle_open_at: stamp, candle_closed_at: stamp,
  candle_available_at: stamp, published_at: stamp, publication_event_order: count, publication_delay_us: count,
  entry_deadline: stamp, expires_at: stamp.nullable(), source,
});
const reference = z.object({ price: number, market_at: stamp, received_at: stamp, event_order: count, transport_delay_us: count });
const plan = z.object({
  reference_price: number, sl: number, tp: number, stop_distance: number, equity: number, budget_usd: number,
  planned_loss_usd: number, lot: number,
});
const latestRow = historyRow.extend({
  current_eligibility: z.enum(['NO_SIGNAL', 'PENDING', 'ELIGIBLE', 'INVALIDATED', 'EXPIRED']),
  candidate_entry_plan: plan.nullable(), validated_executable_reference: reference.nullable(),
  remaining_entry_window_us: count, invalidation_reason: z.string().nullable(),
}).refine(row => {
  const active = row.current_eligibility === 'ELIGIBLE' || row.current_eligibility === 'PENDING';
  const ref = row.validated_executable_reference;
  if ((row.published_direction === 'NO_TRADE') !== (row.current_eligibility === 'NO_SIGNAL')) return false;
  if (active && (!row.expires_at || row.invalidation_reason || row.publication_invalidation_reason)) return false;
  if (!active && row.remaining_entry_window_us !== 0) return false;
  if (row.current_eligibility !== 'ELIGIBLE') return ref === null;
  const candidate = row.candidate_entry_plan;
  return !!ref && !!candidate && ref.price > 0 && ref.price === candidate.reference_price &&
    ref.event_order > row.publication_event_order && stampMs(ref.market_at) >= stampMs(row.published_at) &&
    stampMs(ref.received_at) >= stampMs(ref.market_at);
});

const page = <T extends z.ZodType>(row: T) => identity.merge(experimental).extend({
  items: z.array(row), next_after: count.nullable(), snapshot_id: count,
});
export const paths = {
  health: '/health', market: '/api/v2/market', system: '/api/v2/system/status',
  latest: '/api/v2/signals/latest', history: '/api/v2/signals/history', candles: '/api/v2/candles',
} as const;
const openapi = z.object({
  openapi: z.string().regex(/^3\.1\./), info: z.object({ title: identifier, version: z.literal(version) }),
  paths: z.record(z.string(), z.object({ get: z.object({}).passthrough() }).strict()),
}).refine(schema => Object.values(paths).every(path => Object.hasOwn(schema.paths, path)));

export type Health = z.infer<typeof health>;
export type Market = z.infer<typeof market>;
export type System = z.infer<typeof system>;
export type Candle = z.infer<typeof candle>;
export type HistoryRow = z.infer<typeof historyRow>;
export type Signal = z.infer<typeof latestRow>;
export type Page<T> = { items: T[]; next_after: number | null; snapshot_id: number; config_hash: string };
type PageQuery = { limit: number; after?: number; snapshot_id?: number };
type HistoryQuery = PageQuery & { timeframe?: SignalFrame; strategy_id?: Strategy };
type CandleQuery = PageQuery & { timeframe: Frame };
type RequestContext = { signal: AbortSignal; onFailure: () => void };

export class ApiError extends Error {}

export class Api {
  constructor(private readonly transport: typeof fetch = (input, init) => fetch(input, init), private readonly timeout = 2800) {}

  private async get<T>(
    path: string, schema: z.ZodType<T>, context: RequestContext, query: Record<string, unknown> = {},
  ): Promise<T> {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined) params.set(key, String(value));
    }
    const url = params.size ? path + '?' + params.toString() : path;
    for (let attempt = 0; ; attempt++) {
      context.signal.throwIfAborted();
      const signal = AbortSignal.any([context.signal, AbortSignal.timeout(this.timeout)]);
      try {
        const response = await this.transport(url, {
          method: 'GET', cache: 'no-store', credentials: 'same-origin', redirect: 'error',
          headers: { Accept: 'application/json' }, signal,
        });
        if (!response.ok && !(path === paths.health && response.status === 503)) {
          if (response.status >= 500 && attempt === 0) throw new TypeError('Temporary server error');
          throw new ApiError('HTTP ' + response.status + ' · ' + path);
        }
        if (!response.headers.get('content-type')?.toLowerCase().includes('application/json')) {
          throw new ApiError('Expected JSON · ' + path);
        }
        let body: unknown;
        try {
          body = await response.json();
        } catch (error) {
          signal.throwIfAborted();
          throw new ApiError('Invalid JSON · ' + path, { cause: error });
        }
        signal.throwIfAborted();
        const parsed = schema.safeParse(body);
        if (!parsed.success) throw new ApiError('API v2 schema mismatch · ' + path);
        if (path === paths.health && (parsed.data as Health).ok !== response.ok) {
          throw new ApiError('Health payload and HTTP status disagree');
        }
        return parsed.data;
      } catch (error) {
        context.signal.throwIfAborted();
        context.onFailure();
        if (error instanceof ApiError) throw error;
        if (attempt === 1) throw new ApiError('Request unavailable · ' + path, { cause: error });
        await new Promise<void>(resolve => setTimeout(resolve, 180));
      }
    }
  }

  contract(ctx: RequestContext) { return this.get('/openapi.json', openapi, ctx); }
  health(ctx: RequestContext) { return this.get(paths.health, health, ctx); }
  market(ctx: RequestContext) { return this.get(paths.market, market, ctx); }
  system(ctx: RequestContext) { return this.get(paths.system, system, ctx); }
  latest(ctx: RequestContext) { return this.get(paths.latest, page(latestRow), ctx, { limit: 10 }); }

  async history(ctx: RequestContext, query: HistoryQuery) {
    const result = await this.get(paths.history, page(historyRow), ctx, query);
    checkPage(result, query);
    if (result.items.some(row => row.config_hash !== result.config_hash ||
      (query.timeframe && row.timeframe !== query.timeframe) || (query.strategy_id && row.strategy_id !== query.strategy_id))) {
      throw new ApiError('History identity does not match the requested snapshot');
    }
    return result;
  }

  async recentCandles(ctx: RequestContext, timeframe: Frame) {
    const first = await this.get(paths.candles, page(candle), ctx, { timeframe, limit: 1 });
    checkPage(first, { limit: 1 });
    if (!first.items.length) return first;
    const minutes = { M1: 1, M5: 5, M15: 15, H1: 60 }[timeframe];
    // Candle IDs are global and forward-only. This bounded window is a chart sample.
    const query: CandleQuery = { timeframe, limit: 200, snapshot_id: first.snapshot_id,
      after: Math.max(0, first.snapshot_id - 125 * (1 + minutes)) };
    const items: Candle[] = [];
    for (let batch = 0; batch < 5; batch++) {
      const result = await this.get(paths.candles, page(candle), ctx, query);
      checkPage(result, query);
      if (result.config_hash !== first.config_hash || result.items.some(row => row.timeframe !== timeframe)) {
        throw new ApiError('Candle identity does not match the requested snapshot');
      }
      items.push(...result.items);
      if (result.next_after === null) {
        if (!items.length || items.some((row, i) => i > 0 &&
          stampMs(row.opens_at) < stampMs(items[i - 1]!.closes_at))) {
          throw new ApiError('Closed candle sample is incomplete or out of order');
        }
        return { ...result, items: items.slice(-96) };
      }
      query.after = result.next_after;
    }
    throw new ApiError('Closed candle sample exceeded the page limit');
  }
}

export function checkPage(result: Page<unknown>, query: PageQuery) {
  const after = query.after ?? 0;
  if (result.snapshot_id < after || (query.snapshot_id !== undefined && result.snapshot_id !== query.snapshot_id) ||
      result.items.length > query.limit || (result.next_after !== null &&
        (result.next_after <= after || result.next_after >= result.snapshot_id || result.items.length !== query.limit))) {
    throw new ApiError('Inconsistent snapshot cursor');
  }
}
