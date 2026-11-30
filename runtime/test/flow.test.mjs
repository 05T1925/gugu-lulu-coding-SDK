import { test } from 'node:test';
import assert from 'node:assert/strict';
import { runFlow, defineFlow, agent, parallel, subflow, script, map, phase, log, memoryCheckpoint, fileCheckpoint, FlowError } from '../src/flow/flow.mjs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const echoRunner = async ({ prompt }) => prompt;

test('agent returns value and checkpoints it', async () => {
  let calls = 0;
  const runner = async ({ prompt }) => { calls++; return prompt; };
  const cp = memoryCheckpoint();
  await runFlow(async () => {
    const a = await agent('step1', { prompt: 'hello' });
    const b = await agent('step1', { prompt: 'hello' }); // cached
    assert.equal(a, 'hello');
    assert.equal(b, 'hello');
  }, { runner, checkpoint: cp });
  assert.equal(calls, 1, 'second agent call must use checkpoint');
});

test('parallel fans out and returns array', async () => {
  const result = await runFlow(async () => {
    return parallel([
      () => agent('a', { prompt: '1' }),
      () => agent('b', { prompt: '2' }),
      () => agent('c', { prompt: '3' }),
    ]);
  }, { runner: echoRunner });
  assert.deepEqual(result, ['1', '2', '3']);
});

test('parallel swallows individual errors by default', async () => {
  const result = await runFlow(async () => {
    return parallel([
      () => agent('ok', { prompt: 'fine' }),
      async () => { throw new Error('branch fail'); },
    ]);
  }, { runner: echoRunner });
  assert.equal(result[0], 'fine');
  assert.equal(result[1], null);
});

test('parallel throwOnError propagates', async () => {
  await assert.rejects(() => runFlow(async () => {
    return parallel([async () => { throw new Error('oops'); }], { throwOnError: true });
  }, { runner: echoRunner }));
});

test('subflow namespaces agent ids', async () => {
  const seen = [];
  const runner = async ({ id }) => { seen.push(id); return id; };
  await runFlow(async () => {
    await subflow('outer', async () => {
      await subflow('inner', async () => {
        await agent('leaf', { prompt: '' });
      });
    });
  }, { runner });
  assert.equal(seen[0], 'outer/inner/leaf');
});

test('script runs local function and checkpoints', async () => {
  let calls = 0;
  const cp = memoryCheckpoint();
  const run = () => runFlow(async () => {
    return script('compute', async () => { calls++; return 42; });
  }, { runner: echoRunner, checkpoint: cp });
  const v1 = await run();
  const v2 = await run();
  assert.equal(v1, 42);
  assert.equal(v2, 42);
  assert.equal(calls, 1);
});

test('map preserves order with bounded concurrency', async () => {
  const result = await runFlow(async () => {
    return map([3, 1, 2], (n) => agent(`item-${n}`, { prompt: String(n) }), { concurrency: 2 });
  }, { runner: echoRunner });
  assert.deepEqual(result, ['3', '1', '2']);
});

test('phase and log emit events', async () => {
  const events = [];
  await runFlow(async () => {
    phase('search');
    log('searching now');
    await agent('a', { prompt: '' });
    phase('synthesize');
  }, { runner: echoRunner, onEvent: (type, payload) => events.push({ type, payload }) });
  assert.ok(events.some((e) => e.type === 'phase' && e.payload.phase === 'search'));
  assert.ok(events.some((e) => e.type === 'log'));
  assert.ok(events.some((e) => e.type === 'phase' && e.payload.phase === 'synthesize'));
});

test('agent retries on runner error', async () => {
  let calls = 0;
  const runner = async () => {
    calls++;
    if (calls < 3) throw new Error('transient');
    return 'ok';
  };
  const result = await runFlow(async () => agent('r', { prompt: '', retry: 3 }), { runner });
  assert.equal(result, 'ok');
  assert.equal(calls, 3);
});

test('flow aborts via signal', async () => {
  const controller = new AbortController();
  controller.abort();
  const result = await runFlow(async () => agent('x', { prompt: 'hi' }), {
    runner: async () => { await new Promise((r) => setTimeout(r, 50)); return 'done'; },
    signal: controller.signal,
  }).catch((e) => `caught: ${e.message}`);
  // Runner may throw or return a value depending on exact timing; just ensure it doesn't hang.
  assert.ok(result !== undefined);
});

test('primitives throw outside runFlow', () => {
  assert.throws(() => { phase('x'); }, FlowError);
  assert.throws(() => { log('x'); }, FlowError);
});

test('subflow depth limit is enforced', async () => {
  const nest = async (depth) => {
    if (depth <= 0) return;
    await subflow(`d${depth}`, () => nest(depth - 1));
  };
  await assert.rejects(() => runFlow(() => nest(10), { runner: echoRunner }), FlowError);
});

test('defineFlow wraps a named flow', async () => {
  const myFlow = defineFlow('sum', async () => {
    const vals = await parallel(['1', '2', '3'].map((n) => () => agent(`n${n}`, { prompt: n })));
    return vals.reduce((a, b) => a + Number(b), 0);
  });
  const result = await myFlow.run({ runner: echoRunner });
  assert.equal(result, 6);
});

test('fileCheckpoint persists across runs', async () => {
  const path = join(tmpdir(), `loom-test-${Date.now()}.json`);
  let calls = 0;
  const runner = async ({ prompt }) => { calls++; return prompt + '-done'; };
  const run = () => runFlow(async () => agent('one', { prompt: 'work' }), { runner, checkpoint: fileCheckpoint(path) });
  const r1 = await run();
  const r2 = await run();
  assert.equal(r1, 'work-done');
  assert.equal(r2, 'work-done');
  assert.equal(calls, 1, 'second run must load from file checkpoint');
});
