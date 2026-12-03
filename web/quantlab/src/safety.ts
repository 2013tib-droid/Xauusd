import { ApiError, checkPage, type Api, type Health, type Market, type Page, type Signal, type System } from './api.js';

export type Clock = { wall: number; mono: number };
export const now = (): Clock => ({ wall: Date.now(), mono: performance.now() });
export const maxLeaseMs = 2400;

export type Bundle = {
  health: Health; market: Market; system: System; latest: Page<Signal>;
  started: Clock; completed: Clock;
};

export async function readBundle(api: Api, context: Parameters<Api['system']>[0]): Promise<Bundle> {
  const started = now();
  const before = await api.system(context);
  const [health, market, latest] = await Promise.all([
    api.health(context), api.market(context), api.latest(context),
  ]);
  const system = await api.system(context);
  const completed = now();
  const hash = system.config_hash;
  if (before.config_hash !== hash || market.config_hash !== hash ||
      latest.config_hash !== hash || (health.config_hash !== null && health.config_hash !== hash) ||
      before.processed_events !== system.processed_events || before.generation !== system.generation ||
      Date.parse(before.observed_at) > Date.parse(health.observed_at) ||
      Date.parse(health.observed_at) > Date.parse(system.observed_at) ||
      system.ok !== before.ok || system.ok !== health.ok || system.ok !== market.usable ||
      latest.items.some(row => row.config_hash !== hash || row.engine_baseline !== system.engine_baseline ||
        row.source.provider !== market.source.provider || row.source.symbol !== market.source.symbol ||
        row.source.synthetic !== market.source.synthetic || row.publication_event_order > system.processed_events) ||
      new Set(latest.items.map(row => row.timeframe + '/' + row.strategy_id)).size !== latest.items.length ||
      new Set(latest.items.map(row => row.signal_id)).size !== latest.items.length || latest.next_after !== null) {
    throw new ApiError('API reads crossed a checkpoint or configuration boundary');
  }
  checkPage(latest, { limit: 10 });
  return { health, market, system, latest, started, completed };
}

export type View = {
  state: Signal['current_eligibility'] | 'UNVERIFIED';
  reason: string | null;
  remaining: number;
  reference: Signal['validated_executable_reference'];
};

const active = (signal: Signal) => signal.current_eligibility === 'ELIGIBLE' || signal.current_eligibility === 'PENDING';
const time = (stamp: string | null) => stamp ? Date.parse(stamp) : -Infinity;
const key = (signal: Signal) => signal.config_hash + '/' + signal.signal_id;
const deadline = (signal: Signal) => Math.min(time(signal.entry_deadline), time(signal.expires_at));
const closed = (state: View['state'], reason: string | null): View => ({ state, reason, remaining: 0, reference: null });
const terminal = (state: View['state']) => state === 'INVALIDATED' || state === 'EXPIRED';

export class Validation {
  private bundle?: Bundle;
  private issue = 'Awaiting server validation';
  private readonly ended = new Map<string, View>();
  private readonly seen = new Map<string, Signal>();
  private last?: Bundle;

  suspend(issue: string) {
    this.bundle = undefined;
    this.issue = issue;
  }

  accept(bundle: Bundle): boolean {
    const previous = this.last;
    this.last = bundle;
    if (previous && (previous.system.config_hash !== bundle.system.config_hash ||
        previous.system.generation !== bundle.system.generation ||
        previous.system.processed_events > bundle.system.processed_events ||
        previous.latest.snapshot_id > bundle.latest.snapshot_id ||
        Date.parse(previous.system.observed_at) > Date.parse(bundle.system.observed_at))) {
      this.suspend('Journal identity changed · awaiting revalidation');
      return false;
    }
    const current = new Map(bundle.latest.items.map(row => [row.timeframe + '/' + row.strategy_id, row]));
    for (const [series, prior] of this.seen) {
      const next = current.get(series);
      if (next && key(next) !== key(prior) && next.config_hash === prior.config_hash &&
          next.publication_event_order > prior.publication_event_order && active(prior) && !this.ended.has(key(prior))) {
        this.ended.set(key(prior), closed('INVALIDATED', 'SUPERSEDED'));
      }
    }
    for (const [series, row] of current) {
      if (terminal(row.current_eligibility) && !this.ended.has(key(row))) {
        this.ended.set(key(row), closed(row.current_eligibility, row.invalidation_reason));
      }
      this.seen.set(series, row);
    }
    this.bundle = bundle;
    return true;
  }

  view(signal: Signal, clock: Clock): View {
    const ended = this.ended.get(key(signal));
    if (ended) return ended;
    if (!active(signal)) return closed(signal.current_eligibility, signal.invalidation_reason);
    const hardDeadline = deadline(signal);
    // A fast browser clock may close the view early. A slow one cannot extend the server lease.
    if (clock.wall >= hardDeadline) {
      const expired = closed('EXPIRED', 'ENTRY_WINDOW_EXPIRED');
      this.ended.set(key(signal), expired);
      return expired;
    }
    const bundle = this.bundle;
    if (!bundle || !bundle.latest.items.includes(signal)) return closed('UNVERIFIED', this.issue);
    const { system, started, market } = bundle;
    const observed = time(system.observed_at);
    const elapsed = Math.max(clock.mono - started.mono, clock.wall - started.wall);
    if (elapsed < 0 || Math.abs((clock.mono - started.mono) - (clock.wall - started.wall)) > 350) {
      this.suspend('Browser clock changed · awaiting revalidation');
      return closed('UNVERIFIED', this.issue);
    }
    if (observed + elapsed >= hardDeadline) {
      const expired = closed('EXPIRED', 'ENTRY_WINDOW_EXPIRED');
      this.ended.set(key(signal), expired);
      return expired;
    }
    const available = Math.min(
      maxLeaseMs, signal.remaining_entry_window_us / 1000,
      hardDeadline - observed, time(system.data_valid_until) - observed,
      time(system.quote_valid_until) - observed, time(system.heartbeat_valid_until) - observed,
      time(system.calendar_valid_until) - observed, time(system.news_valid_until) - observed,
    );
    if (available <= elapsed) return closed('UNVERIFIED', 'Server validation window ended');
    const account = system.accounts[signal.timeframe];
    if (!system.ok || !bundle.health.ok || !market.usable || !market.latest_quote || !market.source.synthetic ||
        !market.source.stream_verified || market.data_age_seconds === null || market.data_age_seconds < 0 ||
        system.connection !== 'CONNECTED' || system.circuit !== 'CLOSED' ||
        account.missing_data_lock || !account.warmup_ready || signal.generation !== system.generation ||
        signal.account_id !== account.account_id || time(signal.published_at) > observed) {
      return closed('UNVERIFIED', 'Feed or account validation unavailable');
    }
    return { state: signal.current_eligibility, reason: null,
      remaining: Math.min(available - elapsed, hardDeadline - clock.wall),
      reference: signal.validated_executable_reference };
  }
}

/** One current operation per consumer. Superseded fetches can never commit a result. */
export class RequestSlot {
  private current?: AbortController;

  start() {
    this.cancel();
    const controller = new AbortController();
    this.current = controller;
    return { signal: controller.signal, current: () => this.current === controller && !controller.signal.aborted };
  }

  cancel() {
    this.current?.abort();
    this.current = undefined;
  }
}
