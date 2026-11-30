import { test } from 'node:test';
import assert from 'node:assert/strict';
import { EventLog, toSseFrame } from '../src/core/events.mjs';

test('append increments seq', () => {
  const log = new EventLog('test');
  const e1 = log.append('turn_start', { n: 1 });
  const e2 = log.append('turn_end', { n: 1 });
  assert.equal(e1.seq, 1);
  assert.equal(e2.seq, 2);
  assert.equal(log.lastSeq, 2);
  assert.equal(log.size, 2);
});

test('since returns events after a cursor', () => {
  const log = new EventLog('t');
  log.append('a');
  log.append('b');
  log.append('c');
  const slice = log.since(1);
  assert.equal(slice.length, 2);
  assert.equal(slice[0].type, 'b');
});

test('subscribe replays then delivers live events', () => {
  const log = new EventLog('t');
  log.append('x1');
  log.append('x2');
  const received = [];
  log.subscribe((e) => received.push(e.type));
  assert.deepEqual(received, ['x1', 'x2'], 'replay on subscribe');
  log.append('x3');
  assert.deepEqual(received, ['x1', 'x2', 'x3'], 'live delivery');
});

test('subscribe afterSeq filters replay', () => {
  const log = new EventLog('t');
  log.append('a');
  log.append('b');
  log.append('c');
  const received = [];
  log.subscribe((e) => received.push(e.type), { afterSeq: 2 });
  assert.deepEqual(received, ['c']);
});

test('unsubscribe stops delivery', () => {
  const log = new EventLog('t');
  const received = [];
  const unsub = log.subscribe((e) => received.push(e));
  log.append('one');
  unsub();
  log.append('two');
  assert.equal(received.length, 1);
});

test('broken subscriber does not crash the log', () => {
  const log = new EventLog('t');
  log.subscribe(() => { throw new Error('boom'); });
  assert.doesNotThrow(() => log.append('safe'));
});

test('toSseFrame produces correct format', () => {
  const e = { seq: 7, type: 'msg', payload: { text: 'hi' }, ts: 0 };
  const frame = toSseFrame(e);
  assert.match(frame, /^id: 7\n/);
  assert.match(frame, /^event: msg/m);
  assert.match(frame, /^data: /m);
  assert.ok(frame.endsWith('\n\n'));
});

test('toJSON / fromJSON round-trip', () => {
  const log = new EventLog('rt');
  log.append('type1', { a: 1 });
  log.append('type2', { b: 2 });
  const snap = JSON.parse(JSON.stringify(log));
  const restored = EventLog.fromJSON(snap);
  assert.equal(restored.streamId, 'rt');
  assert.equal(restored.lastSeq, 2);
  assert.equal(restored.size, 2);
  const slice = restored.since(0);
  assert.equal(slice[0].type, 'type1');
});

test('async iterate yields existing and new events', async () => {
  const log = new EventLog('async');
  log.append('pre');
  const controller = new AbortController();
  const collected = [];
  const iter = log.iterate({ afterSeq: 0, signal: controller.signal });
  // Collect the first event (replayed)
  const first = await iter.next();
  collected.push(first.value.type);
  // Inject a new event and collect it
  log.append('live');
  const second = await iter.next();
  collected.push(second.value.type);
  controller.abort();
  assert.deepEqual(collected, ['pre', 'live']);
});
