import { z } from 'zod';
import { candle, quote } from './api.js';
import { CandleChart } from './chart.js';

const stamp = z.iso.datetime({ offset: true });
const frames = z.enum(['M1', 'M5', 'M15']);
const schema = z.object({
  contract_version: z.literal('1.0.0'),
  source: z.object({
    provider: z.string(), symbol: z.string(),
    environment: z.enum(['SYNTHETIC', 'DEMO LIVE', 'LIVE']),
    coverage: z.enum(['SNAPSHOT', 'EVENT_STREAM', 'FIXTURE']),
    timestamp_unit_us: z.literal([1, 1000, 1_000_000]),
  }),
  mode: z.enum(['CAPTURE', 'REPLAY']),
  revision: z.number().int().nonnegative(),
  qualified: z.literal(false),
  execution_allowed: z.literal(false),
  fresh: z.boolean(),
  quote_age_seconds: z.number().nullable(),
  health: z.object({
    connection: z.enum(['CONNECTING', 'CONNECTED', 'DISCONNECTED', 'STOPPED']),
    reason: z.string(), quote: quote.nullable(), observed_at: stamp.nullable(),
    counts: z.record(z.string(), z.number().int().nonnegative()),
  }),
  frame: frames,
  candles: z.array(candle),
}).refine(data => !data.health.quote || (
  data.source.provider === data.health.quote.provider && data.source.symbol === data.health.quote.symbol
));

const node = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const write = (id: string, text: string) => { node(id).textContent = text; };
const price = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
const frame = node<HTMLSelectElement>('feed-frame');
const canvas = node<HTMLCanvasElement>('feed-chart');
let bars: z.infer<typeof candle>[] = [];
let request: AbortController | undefined;
let timer = 0;

function inspect(index: number) {
  const bar = bars[index];
  write('feed-candle', bar ?
    `${bar.opens_at} · Bid O ${bar.bid.open} · H ${bar.bid.high} · L ${bar.bid.low} · C ${bar.bid.close}` : '');
}
const chart = new CandleChart(canvas, inspect);

function renderChart() {
  canvas.hidden = !bars.length;
  node('feed-empty').hidden = !!bars.length;
  chart.set(bars, 'UTC');
  inspect(bars.length - 1);
}

function unavailable(message: string) {
  write('feed-environment', 'Unavailable');
  write('feed-message', message);
  for (const id of ['feed-bid', 'feed-ask', 'feed-age', 'feed-connection']) write(id, '—');
  write('feed-coverage', 'Bid OHLC · UTC');
  node('feed-diagnostics').replaceChildren();
  bars = [];
  renderChart();
}

async function poll() {
  clearTimeout(timer);
  request?.abort();
  const task = new AbortController();
  request = task;
  const selected = frames.parse(frame.value);
  try {
    const response = await fetch(`/api/market-data/v1/snapshot?frame=${selected}`, {
      cache: 'no-store', signal: AbortSignal.any([task.signal, AbortSignal.timeout(2800)]),
    });
    if (!response.ok) throw new Error('Feed request failed');
    const data = schema.parse(await response.json());
    if (task.signal.aborted) return;
    if (data.frame !== selected || data.candles.some(bar => bar.timeframe !== selected)) throw new Error('Feed timeframe mismatch');
    const market = data.health.quote;
    write('feed-environment', data.source.environment + (data.mode === 'REPLAY' ? ' · REPLAY' : ''));
    write('feed-message', `${data.fresh ? 'Fresh observation' : 'Feed unavailable or stale'} · ${data.health.reason}`);
    write('feed-bid', market ? price.format(market.bid) : '—');
    write('feed-ask', market ? price.format(market.ask) : '—');
    write('feed-age', data.quote_age_seconds === null ? '—' : `${data.quote_age_seconds.toFixed(2)} s`);
    write('feed-connection', data.health.connection);
    const coverage = { SNAPSHOT: 'Sampled snapshots', EVENT_STREAM: 'Observed events', FIXTURE: 'Generated fixture' };
    write('feed-coverage', `${coverage[data.source.coverage]} · Bid OHLC · UTC`);
    const diagnostics = [
      ['Provider', data.source.provider], ['Symbol', data.source.symbol],
      ['Observed at', data.health.observed_at ?? '—'],
      ['Timestamp unit', `${data.source.timestamp_unit_us} μs`], ['Journal revision', data.revision],
      ...Object.entries(data.health.counts),
    ];
    node('feed-diagnostics').replaceChildren(...diagnostics.map(([label, value]) => {
      const row = document.createElement('div');
      const title = document.createElement('dt');
      const description = document.createElement('dd');
      title.textContent = String(label);
      description.textContent = String(value);
      row.append(title, description);
      return row;
    }));
    bars = data.candles;
    renderChart();
  } catch {
    if (!task.signal.aborted) unavailable('Market data request failed.');
  } finally {
    if (!task.signal.aborted) timer = window.setTimeout(() => void poll(), 1600);
  }
}

frame.addEventListener('change', () => {
  bars = [];
  renderChart();
  void poll();
});
void poll();
