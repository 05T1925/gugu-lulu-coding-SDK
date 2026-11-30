import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Metrics, EventBus } from '../src/observe/metrics.mjs';

test('counters aggregate by tags', () => {
  const m = new Metrics();
  m.count('req', 1, { route: '/a' });
  m.count('req', 2, { route: '/a' });
  m.count('req', 1, { route: '/b' });
  const snap = m.snapshot();
  assert.equal(snap.counters['req{route=/a}'].value, 3);
  assert.equal(snap.counters['req{route=/b}'].value, 1);
});

test('timers compute count/avg/min/max and percentiles', () => {
  const m = new Metrics();
  for (const v of [10, 20, 30, 40, 50]) m.timing('latency', v);
  const t = m.snapshot().timers['latency'];
  assert.equal(t.count, 5);
  assert.equal(t.avg, 30);
  assert.equal(t.min, 10);
  assert.equal(t.max, 50);
  assert.equal(t.p50, 30);
  assert.equal(t.p95, 50);
});

test('startTimer records elapsed time', async () => {
  const m = new Metrics();
  const stop = m.startTimer('work');
  await new Promise((r) => setTimeout(r, 15));
  stop();
  const t = m.snapshot().timers['work'];
  assert.equal(t.count, 1);
  assert.ok(t.avg >= 10);
});

test('global dimensions are merged into every record', () => {
  const m = new Metrics({ dimensions: { service: 'svc' } });
  m.count('x', 1, { k: 'v' });
  const snap = m.snapshot();
  const entry = Object.values(snap.counters)[0];
  assert.equal(entry.tags.service, 'svc');
  assert.equal(entry.tags.k, 'v');
});

test('funnel tracks ordered steps and marks out-of-order as dropped', () => {
  const m = new Metrics();
  const f1 = m.funnel('checkout', ['view', 'cart', 'pay']);
  f1.step('view');
  f1.step('cart');
  f1.step('pay');
  const f2 = m.funnel('checkout', ['view', 'cart', 'pay']);
  f2.step('pay'); // skipped ahead
  const snap = m.snapshot().funnels['checkout'];
  assert.equal(snap.steps[0].count, 1, 'only f1 recorded the first step');
  assert.equal(snap.steps[1].count, 1);
  assert.equal(snap.steps[2].count, 2);
  assert.equal(snap.completed, 2);
  assert.ok(snap.dropped >= 1);
});

test('sampling at 0 disables recording', () => {
  const m = new Metrics({ sampleRate: 0 });
  m.count('x');
  m.timing('t', 5);
  const snap = m.snapshot();
  assert.equal(Object.keys(snap.counters).length, 0);
  assert.equal(Object.keys(snap.timers).length, 0);
});

test('flush pushes to sink and resets', () => {
  const records = [];
  const m = new Metrics({ sink: { emit: (r) => records.push(r) } });
  m.count('a');
  const snap = m.flush();
  assert.equal(records.length, 1);
  assert.equal(snap.counters['a'].value, 1);
  assert.equal(Object.keys(m.snapshot().counters).length, 0, 'aggregations reset after flush');
});

test('EventBus isolates a throwing handler', () => {
  const bus = new EventBus();
  const seen = [];
  bus.on('e', () => { throw new Error('bad'); });
  bus.on('e', (p) => seen.push(p));
  assert.doesNotThrow(() => bus.emit('e', 1));
  assert.deepEqual(seen, [1]);
});
