import test from 'node:test';
import assert from 'node:assert/strict';
import { Api, ApiError, checkPage } from '../test-dist/api.js';
import { RequestSlot, Validation, readBundle } from '../test-dist/safety.js';

const wall = Date.parse('2026-01-01T12:00:00Z');
const stamped = ms => new Date(wall + ms).toISOString();
const clock = ms => ({ wall: wall + ms, mono: ms });
function signal(state = 'ELIGIBLE') {
  return {
    config_hash: 'fixture-a', signal_id: 'signal-a', account_id: 'fixture-m5', timeframe: 'M5', strategy_id: 'S01',
    current_eligibility: state, generation: 1, published_at: stamped(0), expires_at: stamped(3000),
    entry_deadline: stamped(3000), remaining_entry_window_us: 2900000,
    validated_executable_reference: state === 'ELIGIBLE' ? { price: 2345 } : null,
    invalidation_reason: state === 'INVALIDATED' ? 'ENTRY_PRICE_DRIFT' : null,
  };
}
function bundle(row = signal(), hash = 'fixture-a') {
  return {
    started: clock(0), completed: clock(100),
    health: { ok: true },
    market: { usable: true, latest_quote: {}, data_age_seconds: .1, source: { synthetic: true, stream_verified: true } },
    latest: { items: [row], snapshot_id: 2 },
    system: {
      config_hash: hash, processed_events: 3, generation: 1, observed_at: stamped(100), ok: true,
      data_valid_until: stamped(10000), quote_valid_until: stamped(10000), heartbeat_valid_until: stamped(10000),
      calendar_valid_until: stamped(10000), news_valid_until: stamped(10000), connection: 'CONNECTED', circuit: 'CLOSED',
      accounts: { M5: { missing_data_lock: false, warmup_ready: true, account_id: 'fixture-m5' } },
    },
  };
}
test('all server states are represented and only eligible exposes the price', () => {
  for (const state of ['NO_SIGNAL', 'PENDING', 'ELIGIBLE', 'INVALIDATED', 'EXPIRED']) {
    const gate = new Validation();
    const row = signal(state);
    gate.accept(bundle(row));
    assert.equal(gate.view(row, clock(200)).state, state);
    assert.equal(!!gate.view(row, clock(200)).reference, state === 'ELIGIBLE');
  }
});

test('validation lease lapses and hard expiry stays closed across a clock rewind', () => {
  const gate = new Validation();
  const row = signal();
  gate.accept(bundle(row));
  assert.equal(gate.view(row, clock(2600)).state, 'UNVERIFIED');
  assert.equal(gate.view(row, clock(3000)).state, 'EXPIRED');
  gate.accept(bundle(row));
  assert.equal(gate.view(row, clock(100)).state, 'EXPIRED');
  assert.equal(gate.view(row, clock(100)).reference, null);
});

test('invalidated signal never reactivates even after a resumed coherent read', () => {
  const gate = new Validation();
  gate.accept(bundle(signal('INVALIDATED')));
  gate.suspend('Tab resumed');
  const row = signal();
  gate.accept(bundle(row));
  assert.equal(gate.view(row, clock(200)).state, 'INVALIDATED');
  assert.equal(gate.view(row, clock(200)).reference, null);
});

test('failure, browser resume and config changes close references until fresh validation', () => {
  const gate = new Validation();
  const row = signal();
  gate.accept(bundle(row));
  for (const reason of ['Request failed', 'Tab resumed', 'Browser offline']) {
    gate.suspend(reason);
    assert.equal(gate.view(row, clock(200)).reference, null);
    assert.equal(gate.view(row, clock(200)).reason, reason);
    assert.equal(gate.accept(bundle(row)), true);
    assert.equal(gate.view(row, clock(200)).state, 'ELIGIBLE');
  }
  const next = { ...signal(), config_hash: 'fixture-b' };
  assert.equal(gate.accept(bundle(next, 'fixture-b')), false);
  assert.equal(gate.view(next, clock(200)).reference, null);
  assert.equal(gate.accept(bundle(next, 'fixture-b')), true);
  assert.equal(gate.view(next, clock(200)).state, 'ELIGIBLE');
});

test('older requests are unconditionally obsolete even after resolving late', async () => {
  const slot = new RequestSlot();
  const older = slot.start();
  let finish;
  const late = new Promise(resolve => { finish = resolve; }).then(() => older.current());
  const current = slot.start();
  finish();
  assert.equal(await late, false);
  assert.equal(older.signal.aborted, true);
  assert.equal(current.current(), true);
});

test('pagination validates bounded forward cursors and fixed snapshots', () => {
  const page = { snapshot_id: 37, next_after: 21, items: [1, 2] };
  checkPage(page, { limit: 2, after: 19, snapshot_id: 37 });
  assert.throws(() => checkPage(page, { limit: 2, after: 21, snapshot_id: 37 }), ApiError);
  assert.throws(() => checkPage(page, { limit: 2, after: 19, snapshot_id: 38 }), ApiError);
});

test('schema mismatch fails before data is used and GET is the only request method', async () => {
  let failed = 0;
  const api = new Api(async (url, options) => {
    assert.equal(url, '/api/v2/market');
    assert.equal(options.method, 'GET');
    assert.equal(options.cache, 'no-store');
    return Response.json({ execution_contract_version: '1.0.0' });
  });
  await assert.rejects(api.market({ signal: new AbortController().signal, onFailure: () => failed++ }), /schema mismatch/);
  assert.equal(failed, 1);
});

test('retry is bounded and a failed attempt triggers suspension before retry', async () => {
  let attempts = 0;
  let failed = 0;
  const api = new Api(async () => {
    attempts++;
    assert.equal(attempts - 1, failed);
    return Response.json({}, { status: 500 });
  });
  await assert.rejects(api.system({ signal: new AbortController().signal, onFailure: () => failed++ }), /HTTP 500/);
  assert.equal(attempts, 2);
  assert.equal(failed, 2);
});

test('repeated rollback cannot replace the last accepted checkpoint', () => {
  const gate = new Validation();
  const current = bundle();
  assert.equal(gate.accept(current), true);
  const old = bundle();
  old.system.processed_events--;
  old.latest.snapshot_id--;
  assert.equal(gate.accept(old), false);
  assert.equal(gate.accept(old), false);
  assert.equal(gate.view(old.latest.items[0], clock(200)).reference, null);
  assert.equal(gate.accept(current), true);
});

test('a previously published series cannot vanish within the same generation', () => {
  const gate = new Validation();
  const next = bundle();
  next.latest.items = [];
  assert.equal(new Validation().accept(next), true, 'empty warmup journal');
  gate.accept(bundle());
  assert.equal(gate.accept(next), false);
  assert.equal(gate.accept(next), false);
});

test('deadline comparison retains fractional milliseconds', () => {
  const gate = new Validation();
  const row = { ...signal(), entry_deadline: '2026-01-01T12:00:00.250900Z' };
  gate.accept(bundle(row));
  const time = { wall: wall + 150, mono: 150.5 };
  assert.equal(gate.view(row, time).state, 'ELIGIBLE');
  assert.equal(gate.view(row, { ...time, mono: 151 }).state, 'EXPIRED');
});


test('parallel polling cancels an unfinished sibling on failure before the next cycle', async () => {
  const context = { signal: new AbortController().signal, onFailure: () => {} };
  let aborted = false;
  const api = {
    system: async () => ({}),
    health: async () => ({}),
    latest: async () => { throw new ApiError('invalid latest'); },
    market: ({ signal }) => new Promise((_, reject) => {
      signal.addEventListener('abort', () => {
        aborted = true;
        reject(signal.reason);
      }, { once: true });
    }),
  };
  await assert.rejects(readBundle(api, context), /invalid latest/);
  assert.equal(aborted, true);
  assert.equal(context.signal.aborted, false);
});

test('request latency is charged to the entry window and every feed gate', () => {
  const gate = new Validation();
  const row = signal();
  const result = bundle(row);
  result.system.quote_valid_until = stamped(900);
  result.system.heartbeat_valid_until = stamped(950);
  result.completed = clock(600);
  gate.accept(result);
  assert.equal(gate.view(row, clock(600)).remaining, 200);
  assert.equal(gate.view(row, clock(799)).remaining, 1);
  assert.equal(gate.view(row, clock(800)).reference, null);
});
