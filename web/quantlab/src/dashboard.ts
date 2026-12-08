import {
  Api, ApiError, frames, signalFrames, strategies, strategyNames, stampFraction,
  type Candle, type Frame, type HistoryRow, type Page, type Signal, type SignalFrame, type Strategy,
} from './api.js';
import { CandleChart } from './chart.js';
import { RequestSlot, Validation, feedLeaseMs, now, readBundle, type Bundle, type View } from './safety.js';

const element = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;
const select = (id: string) => element<HTMLSelectElement>(id);
const button = (id: string) => element<HTMLButtonElement>(id);
const write = (id: string, content: string) => { element(id).textContent = content; };
function node<K extends keyof HTMLElementTagNameMap>(tag: K, className = '', ...children: (Node | string)[]) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  item.append(...children);
  return item;
}
const dash = '—';
const label = (raw: string | null | undefined) => raw ? raw.replaceAll('_', ' ') : dash;
const priceFormat = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 6 });
const price = (value: number | null | undefined) => value == null ? dash : priceFormat.format(value);
const number = new Intl.NumberFormat('en-US');
const usd = (value: number) => '$' + price(value);
const lines = (fields: [string, string][]) => fields.map(([term, value]) =>
  node('div', '', node('dt', '', term), node('dd', '', value)));
const values = (fields: [string, string][]) => node('dl', 'value-grid', ...lines(fields));
const badge = (value: string, tone = 'neutral') => node('span', 'badge ' + tone, value);
const direction = (direction: Signal['published_direction']) => badge(label(direction),
  direction === 'BUY' ? 'buy' : direction === 'SELL' ? 'sell' : 'neutral');
const message = (error: unknown) => error instanceof ApiError ? error.message : 'Unable to verify the API response';

const copy = {
  overview: ['MARKET TERMINAL', 'Market overview', 'Gold spot pricing, closed candles and experimental setups.'],
  signals: ['STRATEGY MONITOR', 'Signal monitor', 'Five strategies across M5 and M15. Each series is evaluated independently.'],
  history: ['PUBLICATION JOURNAL', 'Signal history', 'Immutable published decisions from the v2 journal.'],
  research: ['QUALIFICATION', 'Research status', 'Engineering readiness and the gates for historical and live research.'],
  system: ['OBSERVABILITY', 'System diagnostics', 'Execution service health, source identity and gate readiness.'],
} as const;
type Route = keyof typeof copy;
type Conditions = 'loading' | 'ready' | 'stale' | 'error' | 'offline' | 'checking';
const api = new Api();
const validation = new Validation();
const polling = new RequestSlot();
const chartRequest = new RequestSlot();
const historyRequest = new RequestSlot();
const configPoll = Number(document.querySelector<HTMLMetaElement>('meta[name="poll-ms"]')?.content);
const pollMs = Number.isFinite(configPoll) ? Math.min(30_000, Math.max(500, configPoll)) : 1600;

let route: Route = 'overview';
const preferredZone = 'Asia/Jakarta';
let timezone = preferredZone;
try {
  if (localStorage.getItem('quantlab-timezone') === 'UTC') timezone = 'UTC';
} catch { /* The timezone still works for the current session. */ }
select('timezone').value = timezone;
let frame: Frame = 'M5';
let condition: Conditions = 'loading';
let notice = '';
let bundle: Bundle | undefined;
let revision = 0;
let contractChecked = false;
let timer: ReturnType<typeof setTimeout> | undefined;
let running = false;
let cycle = 0;
let refreshAfter = false;
let chartItems: Candle[] = [];
let chartIdentity: string | undefined;
let chartIndex = -1;
let chartRunning = false;
let candleCheckpoint: number | undefined;
let history: Page<HistoryRow> | undefined;
let historyError = '';
let cursorStarts = [0];
let pageIndex = 0;
let detailRow: HistoryRow | undefined;
let dialogTrigger: HTMLButtonElement | undefined;
let renderSignature = '';
const stackedOverview = matchMedia('(max-width: 910px)');

function date(stamp: string | null | undefined) {
  if (!stamp) return dash;
  const formatted = new Intl.DateTimeFormat('en-GB', {
    timeZone: timezone, day: '2-digit', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).format(new Date(stamp));
  const fraction = stampFraction(stamp);
  return fraction ? formatted + '.' + fraction : formatted;
}
const timeAgo = (age: number) => {
  if (age < 60) return Math.floor(age) + 's';
  if (age < 3600) return Math.floor(age / 60) + 'm';
  if (age < 86400) return Math.floor(age / 3600) + 'h ' + Math.floor(age % 3600 / 60) + 'm';
  return Math.floor(age / 86400) + 'd ' + Math.floor(age % 86400 / 3600) + 'h';
};
const zone = () => timezone === 'Asia/Jakarta' ? 'WIB' : 'UTC';
const formatStamp = (stamp: string | null | undefined) => stamp ? date(stamp) + ' ' + zone() : dash;

function showNotice() {
  const host = element('notice');
  const healthMessages: Record<Conditions, [string, string, string]> = {
    loading: ['Connecting', 'Loading', 'Reading the execution v2 service and checking its contract.'],
    ready: ['Feed healthy', 'Validated feed', 'Check current eligibility for each series.'],
    stale: ['Stale feed', 'Stale fixture feed', 'Entry closed. Last quotes and candles remain visible.'],
    error: ['API error', 'API unavailable', notice || 'Fresh server validation is unavailable.'],
    offline: ['Disconnected', 'Browser offline', 'Entry eligibility stays closed until the server can be reached.'],
    checking: ['Revalidating', 'Validation suspended', notice || 'Awaiting fresh server confirmation.'],
  };
  const [chip, title, text] = healthMessages[condition];
  const tone = condition === 'ready' ? 'good' : condition === 'error' || condition === 'offline' ? 'danger' :
    condition === 'loading' ? 'neutral' : 'warning';
  const source = bundle?.market.source;
  const detail = condition === 'stale' && !bundle?.system.blocking_reasons.includes('MARKET_DATA_STALE')
    ? 'Entry closed. See System for feed diagnostics.' : text;
  const signature = [condition, detail, source?.provider].join('/');
  if (host.dataset.signature === signature) return;
  host.dataset.signature = signature;
  host.dataset.tone = tone;
  host.replaceChildren(node('strong', '', title), node('span', '', detail));
  const marker = element('feed-chip');
  marker.className = 'badge ' + tone;
  marker.textContent = chip;
  write('environment-label', source?.synthetic ? 'Synthetic fixture' : 'Experimental desk');
}

function renderMarket() {
  const market = bundle?.market;
  const quote = market?.latest_quote;
  write('bid', price(quote?.bid));
  write('ask', price(quote?.ask));
  write('spread', quote ? price(quote.ask - quote.bid) : dash);
  write('source-kind', market?.source.synthetic ? 'FIXTURE' : dash);
  write('market-time', quote ? 'Received ' + formatStamp(quote.received_at) : 'Awaiting quote');
  write('chart-source', market ? 'XAUUSD · Bid OHLC · ' + market.source.provider : 'XAUUSD · Bid OHLC');
  write('rail-version', bundle ? 'API ' + bundle.system.execution_contract_version : 'API v2');
  element('feed-summary').replaceChildren(...lines([
    ['Source', market?.source.provider ?? dash], ['Symbol', market?.source.symbol ?? dash],
    ['Last market update', formatStamp(quote?.market_at)], ['Server observation', formatStamp(bundle?.system.observed_at)],
    ['Execution contract', bundle?.system.execution_contract_version ?? dash],
  ]));
  renderAge();
}

function renderAge() {
  const age = bundle?.market.data_age_seconds;
  const elapsed = bundle ? Math.max(0, now().mono - bundle.completed.mono) / 1000 : 0;
  const displayed = age != null && age >= 0 ? timeAgo(age + elapsed) : dash;
  if (element('data-age').textContent !== displayed) write('data-age', displayed);
}

const toneFor = (state: View['state']) => state === 'ELIGIBLE' ? 'good' : state === 'PENDING' || state === 'UNVERIFIED' ||
  state === 'EXPIRED' ? 'warning' : state === 'INVALIDATED' ? 'danger' : 'neutral';
function stateFor(row: Signal | undefined): View {
  return row ? validation.view(row, now()) : { state: 'NO_SIGNAL', reason: null, remaining: 0, reference: null };
}
function eligibility(row: Signal | undefined, view: View) {
  const emptyState = condition === 'loading' || condition === 'checking' ? 'AWAITING DATA' :
    condition === 'error' || condition === 'offline' ? 'UNAVAILABLE' : 'NO SIGNAL';
  return badge(row ? label(view.state) : emptyState, toneFor(view.state));
}

const windowText = (ms: number) => ms > 0 ? (Math.ceil(ms / 100) / 10).toFixed(1) + ' s' : 'Closed';

function setup(row: Signal | undefined, timeframe: SignalFrame, strategy?: Strategy) {
  const view = stateFor(row);
  const id = strategy ?? row?.strategy_id;
  const title = id ? strategyNames[id] : 'No publication';
  const card = node('article', 'setup');
  if (row) card.dataset.signalId = row.signal_id;
  const heading = node('div', 'setup-head', node('h3', '', title),
    node('span', 'frame', [id, timeframe].filter(Boolean).join(' · ')));
  card.append(heading, node('div', 'publication', 'Published direction', row ? direction(row.published_direction) : badge(dash)),
    node('div', 'state-line', 'Current eligibility', eligibility(row, view)));
  if (!row) return card;

  const data: [string, string][] = [
    ['Market regime', label(row.regime)], ['Publication delay', price(row.publication_delay_us / 1000) + ' ms'],
    ['Entry deadline', formatStamp(row.entry_deadline)], ['Entry window', windowText(view.remaining)],
  ];
  const list = node('dl');
  for (const [term, value] of data) {
    const detail = node('dd', '', value);
    if (term === 'Entry window') detail.dataset.window = '';
    list.append(node('div', 'data-line', node('dt', '', term), detail));
  }
  card.append(list);
  if (view.reason) card.append(node('span', 'reason', label(view.reason)));
  if (view.reference) card.append(node('div', 'reference',
    node('small', '', 'Validated executable reference'), price(view.reference.price),
    node('small', '', 'Quote received ' + formatStamp(view.reference.received_at))));
  const plan = row.candidate_entry_plan;
  if (plan) {
    const detail = node('details', 'plan',
      node('summary', '', view.reference ? 'Candidate entry plan' : 'Historical candidate plan'),
      values([['Plan entry', price(plan.reference_price)], ['Stop loss', price(plan.sl)], ['Take profit', price(plan.tp)],
        ['Planned risk', usd(plan.planned_loss_usd)], ['Risk budget', usd(plan.budget_usd)], ['Lot', price(plan.lot)]]));
    detail.dataset.disclosure = 'plan/' + row.signal_id;
    card.append(detail);
  }
  return card;
}

function seriesDisclosure(row: Signal | undefined, timeframe: SignalFrame, id: Strategy, overview: boolean) {
  const view = stateFor(row);
  const title = node('span', 'series-name', node('b', '', id), ' ', node('span', '', strategyNames[id]));
  const summary = node('summary', '', title, node('span', 'sr-only', 'Published direction'),
    row ? direction(row.published_direction) : badge(dash),
    node('span', 'sr-only', 'Current eligibility'), eligibility(row, view));
  const disclosure = node('details', overview ? 'series-row batch-row' : 'series-row', summary, setup(row, timeframe, id));
  disclosure.dataset.disclosure = timeframe + '/' + id;
  return disclosure;
}

function renderSetups() {
  if (route !== 'overview' && route !== 'signals') return;
  const rows = bundle?.latest.items ?? [];
  const signature = rows.map(row => {
    const view = stateFor(row);
    return JSON.stringify([row.signal_id, row.published_direction, row.regime, row.publication_delay_us,
      row.entry_deadline, view.state, view.reason, view.reference, row.candidate_entry_plan]);
  }).join('|') + '/' + condition + '/' + timezone + '/' + route;
  const id = route === 'overview' ? 'overview-setups' : 'series-grid';
  const host = element(id);
  const overview = signalFrames.map(timeframe => {
    const series = rows.filter(row => row.timeframe === timeframe);
    const newest = Math.max(...series.map(row => row.publication_event_order));
    return series.filter(row => row.publication_event_order === newest || row.published_direction !== 'NO_TRADE');
  });
  const visible = route === 'overview' ? overview.flat() : rows;
  if (signature !== renderSignature) {
    const open = new Map([...host.querySelectorAll<HTMLDetailsElement>('details[data-disclosure]')]
      .map(item => [item.dataset.disclosure, item.open]));
    const focus = document.activeElement?.closest<HTMLDetailsElement>('details[data-disclosure]')?.dataset.disclosure;
    if (route === 'overview') host.replaceChildren(...signalFrames.map((tf, i) => {
      const batch = overview[i]!;
      if (!batch.length) return setup(undefined, tf);
      const buys = batch.filter(row => row.published_direction === 'BUY').length;
      const sells = batch.filter(row => row.published_direction === 'SELL').length;
      const conflict = buys > 0 && sells > 0;
      const counts = new Map<View['state'], number>();
      for (const row of batch) {
        const state = stateFor(row).state;
        counts.set(state, (counts.get(state) ?? 0) + 1);
      }
      const states = Array.from(counts, ([state, count]) => badge(count + ' ' + label(state), toneFor(state)));
      const directionalCount = buys ? badge(buys + ' BUY', 'buy') : sells ? badge(sells + ' SELL', 'sell') : null;
      const title = node('summary', 'setup-head batch-head', node('h3', '', tf + ' publications'),
        conflict ? badge('BUY / SELL conflict', 'warning') : node('span', 'frame batch-count', batch.length + ' strategies'),
        node('span', 'batch-status', ...(!conflict && directionalCount ? [directionalCount] : []), ...states));
      const group = node('details', 'batch', title, ...batch.map(row => seriesDisclosure(row, tf, row.strategy_id, true)));
      group.dataset.disclosure = 'batch/' + tf;
      return group;
    }));
    else host.replaceChildren(...signalFrames.map(tf =>
      node('article', 'panel', panelHeader(tf + ' strategies', 'Published direction · Current eligibility'),
        node('div', 'setup-list', ...strategies.map(id =>
          seriesDisclosure(rows.find(r => r.timeframe === tf && r.strategy_id === id), tf, id, false))))));
    for (const detail of host.querySelectorAll<HTMLDetailsElement>('details[data-disclosure]')) {
      detail.open = open.get(detail.dataset.disclosure) ?? (detail.classList.contains('batch') && !stackedOverview.matches);
      if (focus === detail.dataset.disclosure) detail.querySelector('summary')?.focus();
    }
    renderSignature = signature;
  }
  const amounts = new Map(visible.filter((row): row is Signal => !!row).map(row => [row.signal_id, stateFor(row).remaining]));
  for (const card of host.querySelectorAll<HTMLElement>('[data-signal-id]')) {
    const remaining = amounts.get(card.dataset.signalId ?? '') ?? 0;
    const value = card.querySelector('[data-window]');
    const displayed = windowText(remaining);
    if (value && value.textContent !== displayed) value.textContent = displayed;
  }
}

function panelHeader(title: string, sub: string) {
  return node('header', 'panel-heading', node('div', '', node('h2', '', title), node('p', '', sub)));
}

function renderSystem() {
  const root = element('system-grid');
  const status = bundle?.system;
  const market = bundle?.market;
  if (!status || !market) {
    root.replaceChildren(node('article', 'panel wide', node('div', 'empty',
      condition === 'loading' || condition === 'checking' ? 'Loading system diagnostics…' : 'System diagnostics unavailable.')));
    return;
  }
  const panel = (title: string, subtitle: string, fields: [string, string][], extra?: Node) =>
    node('article', 'panel', panelHeader(title, subtitle), values(fields), ...(extra ? [extra] : []));
  const healthReasons = status.blocking_reasons.length
    ? node('div', 'blocking', ...status.blocking_reasons.map(reason => badge(label(reason), 'warning'))) : undefined;
  const tfReadiness = (tf: SignalFrame) => status.accounts[tf].warmup_ready && !status.accounts[tf].missing_data_lock
    ? (status.ok ? 'READY' : 'WARMUP READY · FEED BLOCKED') : 'LOCKED / WARMING';
  root.replaceChildren(
    panel('Feed diagnostics', 'Fixture transport and server clock', [
      ['Provider', market.source.provider], ['Symbol', market.source.symbol], ['Scope', market.source.synthetic ? 'SYNTHETIC FIXTURE' : status.dashboard_scope],
      ['Fixture connection', status.connection], ['Circuit breaker', label(status.circuit)],
      ['Circuit retry at', formatStamp(status.circuit_retry_at)], ['Fixture health', status.ok ? 'HEALTHY' : 'BLOCKED'],
      ['Last received', formatStamp(status.last_received_at)], ['Last heartbeat', formatStamp(status.last_heartbeat_at)],
      ['Data valid until', formatStamp(status.data_valid_until)], ['Quote valid until', formatStamp(status.quote_valid_until)],
      ['Heartbeat valid until', formatStamp(status.heartbeat_valid_until)], ['Processed events', number.format(status.processed_events)],
      ['Observed at', formatStamp(status.observed_at)],
    ], healthReasons),
    panel('Execution gates', 'Readiness reported by API v2', [
      ['Calendar', label(status.calendar)], ['News', label(status.news)], ['Calendar valid until', formatStamp(status.calendar_valid_until)],
      ['News valid until', formatStamp(status.news_valid_until)], ['M5 readiness', tfReadiness('M5')], ['M15 readiness', tfReadiness('M15')],
      ['Live broker connectivity', label(status.live_broker_connectivity)], ['Live broker signal readiness', status.live_broker_signal_readiness],
    ]),
    panel('Journal identity', 'Execution contract and research baseline', [
      ['Mode', label(status.mode)], ['API contract', status.execution_contract_version], ['Generation', number.format(status.generation)],
      ['Engine baseline', status.engine_baseline], ['Config hash', status.config_hash], ['Strategy hash', status.strategy_hash],
    ]),
  );
}

const canvas = element<HTMLCanvasElement>('chart');
const chart = new CandleChart(canvas, index => { chartIndex = index; renderCandleValues(); });
function renderCandleValues() {
  const row = chartItems[chartIndex];
  button('older-candle').disabled = chartIndex <= 0;
  button('newer-candle').disabled = chartIndex >= chartItems.length - 1;
  element('candle-values').replaceChildren(...(row ? lines([
    ['Closed', formatStamp(row.closes_at)], ['Bid open', price(row.bid.open)], ['Bid high', price(row.bid.high)],
    ['Bid low', price(row.bid.low)], ['Bid close', price(row.bid.close)], ['Available', formatStamp(row.available_at)],
  ]) : []));
}
function chartStatus(text: string, visible = false) {
  canvas.hidden = !visible;
  const empty = element('chart-empty');
  empty.hidden = visible;
  empty.textContent = text;
  element('candle-details').hidden = !visible;
  write('chart-count', visible ? chartItems.length + ' closed candles · ' + zone() : 'Closed candles');
}

async function loadChart(keep = false) {
  if (!navigator.onLine || document.hidden || route !== 'overview') return;
  const task = chartRequest.start();
  chartRunning = true;
  if (!keep) chartStatus('Loading ' + frame + ' closed candles…');
  try {
    const currentFrame = frame;
    const result = await api.recentCandles({ signal: task.signal, onFailure: () => {
      if (task.current()) suspend('Candle request failed');
    } }, currentFrame);
    if (!task.current()) return;
    if (bundle && result.config_hash !== bundle.system.config_hash) throw new ApiError('Candle configuration changed');
    chartItems = result.items;
    chartIdentity = result.config_hash;
    chartIndex = chartItems.length - 1;
    chartStatus('No closed candles for ' + currentFrame + '.', chartItems.length > 0);
    chart.set(chartItems, timezone);
    renderCandleValues();
  } catch (error) {
    if (!task.current()) return;
    chartItems = [];
    candleCheckpoint = undefined;
    chartStatus(message(error));
    suspend('Candle request failed');
  } finally {
    if (task.current()) chartRunning = false;
  }
}

function renderDetails(row: HistoryRow) {
  element('detail-content').replaceChildren(values([
    ['Timeframe', row.timeframe], ['Strategy', row.strategy_id + ' · ' + strategyNames[row.strategy_id]],
    ['Published direction', label(row.published_direction)], ['Regime', label(row.regime)],
    ['Published at', formatStamp(row.published_at)], ['Publication delay', price(row.publication_delay_us / 1000) + ' ms'],
    ['Candle closed at', formatStamp(row.candle_closed_at)], ['Entry deadline', formatStamp(row.entry_deadline)],
    ['Signal ID', row.signal_id], ['Experiment ID', row.experiment_id], ['Config hash', row.config_hash],
    ['Execution contract', row.execution_contract_version], ['Reason codes', row.reason_codes.join(', ') || dash],
    ['Publication invalidation', row.publication_invalidation_reason ?? dash],
  ]));
}

function renderHistory() {
  const host = element('history-results');
  write('page-number', 'Page ' + (pageIndex + 1));
  button('prev-page').disabled = !history || pageIndex === 0;
  button('next-page').disabled = history?.next_after == null;
  write('history-snapshot', history ? 'Snapshot ' + number.format(history.snapshot_id) + ' · Journal order · ' + zone() :
    historyError ? 'Publication journal unavailable' : 'Loading publication journal…');
  if (!history?.items.length) {
    host.replaceChildren(node('div', 'empty', historyError || (history ? 'No publications match these filters.' : 'Loading history…')));
    return;
  }
  const table = node('table', 'journal-table',
    node('thead', '', node('tr', '', ...['Series', 'Published', 'Timestamp', 'Reason codes', 'Detail'].map(title => {
      const heading = node('th', '', title);
      heading.scope = 'col';
      return heading;
    }))),
    node('tbody', '', ...history.items.map(row => {
      const open = node('button', '', 'View');
      open.setAttribute('aria-label', 'View ' + row.strategy_id + ' ' + row.timeframe + ' publication at ' + formatStamp(row.published_at));
      open.addEventListener('click', () => {
        detailRow = row;
        dialogTrigger = open;
        renderDetails(row);
        element<HTMLDialogElement>('details').showModal();
      });
      return node('tr', '', node('td', '', row.strategy_id + ' · ' + row.timeframe),
        node('td', '', direction(row.published_direction)), node('td', '', date(row.published_at)),
        node('td', '', row.reason_codes.join(', ') || dash), node('td', '', open));
    })));
  host.replaceChildren(table);
}

function resetHistory() {
  pageIndex = 0;
  cursorStarts = [0];
  history = undefined;
  element<HTMLDialogElement>('details').close();
}

async function loadHistory(reset = false) {
  if (reset) resetHistory();
  const snapshot = history;
  history = undefined;
  historyError = navigator.onLine ? '' : 'Browser offline';
  renderHistory();
  const task = historyRequest.start();
  if (!navigator.onLine || document.hidden) return;
  try {
    const result = await api.history({
      signal: task.signal, onFailure: () => { if (task.current()) suspend('History request failed'); },
    }, {
      limit: 10, timeframe: (select('history-frame').value || undefined) as SignalFrame | undefined,
      strategy_id: (select('history-strategy').value || undefined) as Strategy | undefined,
      after: cursorStarts[pageIndex] ?? 0, snapshot_id: snapshot?.snapshot_id,
    });
    if (!task.current()) return;
    if ((snapshot && result.config_hash !== snapshot.config_hash) ||
        (bundle && result.config_hash !== bundle.system.config_hash)) throw new ApiError('History configuration changed. Refresh the journal.');
    history = result;
    if (result.next_after != null) cursorStarts[pageIndex + 1] = result.next_after;
  } catch (error) {
    if (!task.current()) return;
    resetHistory();
    historyError = message(error);
    suspend('History request failed');
  }
  if (task.current()) renderHistory();
}

function paint() {
  showNotice();
  renderMarket();
  renderSetups();
  if (route === 'system') renderSystem();
}

function suspend(reason: string) {
  revision++;
  validation.suspend(reason);
  if (condition === 'ready') {
    condition = 'checking';
    notice = reason;
    showNotice();
  }
  renderSetups();
}

function invalidateForLifecycle(reason: string, state: Conditions) {
  suspend(reason);
  clearTimeout(timer);
  cycle++;
  polling.cancel();
  chartRequest.cancel();
  historyRequest.cancel();
  chartRunning = false;
  contractChecked = false;
  condition = state;
  notice = reason;
  if (!chartItems.length) chartStatus(state === 'offline' ? 'Browser offline' : 'Awaiting fresh server data…');
  if (route === 'history' && !history) {
    historyError = reason;
    renderHistory();
  }
  paint();
}

async function poll() {
  if (document.hidden || !navigator.onLine) return;
  clearTimeout(timer);
  if (running) {
    refreshAfter = true;
    return;
  }
  running = true;
  const currentCycle = cycle;
  const task = polling.start();
  const startedRevision = revision;
  const context = { signal: task.signal, onFailure: () => {
    if (task.current()) suspend('Request failed · awaiting fresh validation');
  } };
  try {
    if (!contractChecked) {
      const schema = await api.contract(context);
      if (!task.current()) return;
      element('market-data-link').hidden = !Object.hasOwn(schema.paths, '/api/market-data/v1/snapshot');
      contractChecked = true;
    }
    const result = await readBundle(api, context);
    if (!task.current()) return;
    const identityChanged = bundle && (bundle.system.config_hash !== result.system.config_hash ||
      bundle.system.generation !== result.system.generation);
    if (!validation.accept(result)) {
      condition = 'checking';
      notice = 'Awaiting a complete, current server snapshot.';
      paint();
      return;
    }
    if (identityChanged || (chartIdentity && chartIdentity !== result.system.config_hash) ||
        (history && history.config_hash !== result.system.config_hash)) {
      chartRequest.cancel();
      historyRequest.cancel();
      chartRunning = false;
      chartIdentity = undefined;
      chartItems = [];
      candleCheckpoint = undefined;
      chartStatus('Refreshing closed candle snapshot…');
      resetHistory();
      if (route === 'history') renderHistory();
    }
    const elapsed = Math.max(result.completed.mono - result.started.mono, result.completed.wall - result.started.wall);
    if (startedRevision !== revision || (result.system.ok && elapsed >= feedLeaseMs(result.system))) {
      validation.suspend('Awaiting a new coherent server validation');
      condition = 'checking';
      notice = 'Awaiting a new coherent server validation.';
    } else {
      condition = result.health.ok && result.system.ok && result.market.usable ? 'ready' : 'stale';
      notice = '';
    }
    bundle = result;
    paint();
    if (route === 'overview' && !chartRunning && candleCheckpoint !== result.system.processed_events) {
      candleCheckpoint = result.system.processed_events;
      void loadChart(!!chartItems.length);
    }
    if (route === 'history' && identityChanged) void loadHistory(true);
  } catch (error) {
    if (!task.current()) return;
    suspend('API response unavailable');
    condition = 'error';
    notice = message(error);
    if (!chartItems.length) chartStatus('Closed candle data unavailable.');
    paint();
  } finally {
    running = false;
    if (!document.hidden && navigator.onLine && (currentCycle === cycle || refreshAfter)) {
      const delay = refreshAfter ? 0 : pollMs;
      refreshAfter = false;
      timer = setTimeout(() => void poll(), delay);
    }
  }
}

function navigate() {
  const hash = location.hash.slice(1);
  if (hash === 'main-content') return;
  const next = Object.hasOwn(copy, hash) ? hash as Route : 'overview';
  const changed = next !== route;
  route = next;
  for (const view of Object.keys(copy)) element(view).hidden = view !== route;
  for (const link of document.querySelectorAll<HTMLElement>('a[data-view]')) {
    if (link.dataset.view === route) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  const [kicker, title, desc] = copy[route];
  write('view-kicker', kicker);
  write('view-title', title);
  write('view-description', desc);
  if (changed) {
    window.scrollTo({ top: 0 });
    element('main-content').focus({ preventScroll: true });
    chartRequest.cancel();
    chartRunning = false;
    historyRequest.cancel();
    if (route === 'history' && !history) void loadHistory(true);
    if (route === 'overview') {
      candleCheckpoint = bundle?.system.processed_events;
      void loadChart(!!chartItems.length);
    }
  }
  paint();
}

function resume(reason: string) {
  invalidateForLifecycle(reason, navigator.onLine ? 'checking' : 'offline');
  if (document.hidden || !navigator.onLine) return;
  if (route === 'overview') void loadChart(!!chartItems.length);
  if (route === 'history' && !history) void loadHistory(true);
  void poll();
}

window.addEventListener('hashchange', navigate);
window.addEventListener('offline', () => invalidateForLifecycle('Browser offline', 'offline'));
window.addEventListener('online', () => resume('Connection restored · checking the server'));
window.addEventListener('pageshow', event => { if (event.persisted) resume('Page restored · checking the server'); });
window.addEventListener('pagehide', () => invalidateForLifecycle('Page suspended', 'checking'));
document.addEventListener('visibilitychange', () => {
  if (document.hidden) invalidateForLifecycle('Tab suspended', 'checking');
  else resume('Tab resumed · checking the server');
});
window.addEventListener('focus', () => {
  if (condition === 'checking' || (bundle && now().mono - bundle.completed.mono > pollMs + 500)) {
    resume('Window resumed · checking the server');
  }
});
let tick = now();
setInterval(() => {
  const current = now();
  const elapsed = current.mono - tick.mono;
  const wall = current.wall - tick.wall;
  tick = current;
  if (document.hidden || !navigator.onLine) return;
  if (elapsed > 1100 || Math.abs(elapsed - wall) > 350) {
    resume('Browser activity resumed · checking the server');
  }
  if (condition === 'ready' && bundle) {
    const aged = Math.max(current.mono - bundle.started.mono, current.wall - bundle.started.wall);
    if (aged >= feedLeaseMs(bundle.system)) suspend('Entry closed · awaiting fresh feed validation');
  }
  renderAge();
  renderSetups();
}, 150);

select('timezone').addEventListener('change', () => {
  timezone = select('timezone').value === preferredZone ? preferredZone : 'UTC';
  try { localStorage.setItem('quantlab-timezone', timezone); } catch { /* Session only. */ }
  chartStatus('No closed candles for ' + frame + '.', !!chartItems.length);
  chart.set(chartItems, timezone);
  renderCandleValues();
  if (route === 'history') renderHistory();
  if (detailRow) renderDetails(detailRow);
  paint();
});
button('refresh').addEventListener('click', () => {
  resume('Manual refresh · checking the server');
  if (route === 'history' && history) void loadHistory(true);
});
for (const tab of document.querySelectorAll<HTMLButtonElement>('button[data-frame]')) {
  tab.addEventListener('click', () => {
    const next = frames.find(value => value === tab.dataset.frame);
    if (!next || next === frame) return;
    frame = next;
    chartItems = [];
    for (const item of document.querySelectorAll('button[data-frame]')) item.setAttribute('aria-pressed', String(item === tab));
    if (navigator.onLine) void loadChart();
    else chartStatus('Browser offline');
  });
}
button('older-candle').addEventListener('click', () => { chartIndex--; renderCandleValues(); chart.draw(chartIndex); });
button('newer-candle').addEventListener('click', () => { chartIndex++; renderCandleValues(); chart.draw(chartIndex); });
select('history-frame').addEventListener('change', () => void loadHistory(true));
select('history-strategy').addEventListener('change', () => void loadHistory(true));
button('prev-page').addEventListener('click', () => { if (history && pageIndex > 0) { pageIndex--; void loadHistory(); } });
button('next-page').addEventListener('click', () => { if (history?.next_after != null) { pageIndex++; void loadHistory(); } });
button('close-detail').addEventListener('click', () => element<HTMLDialogElement>('details').close());
element<HTMLDialogElement>('details').addEventListener('close', () => {
  detailRow = undefined;
  dialogTrigger?.focus();
  dialogTrigger = undefined;
});

function arrangeOverview() {
  const grid = element('overview-grid');
  grid.prepend(element(stackedOverview.matches ? 'setup-panel' : 'chart-panel'));
  for (const group of grid.querySelectorAll<HTMLDetailsElement>('details.batch')) group.open = !stackedOverview.matches;
}
stackedOverview.addEventListener('change', arrangeOverview);
arrangeOverview();
navigate();
if (!navigator.onLine) invalidateForLifecycle('Browser offline', 'offline');
else void poll();
