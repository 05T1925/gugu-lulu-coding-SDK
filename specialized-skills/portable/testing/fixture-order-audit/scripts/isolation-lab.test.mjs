// Synthetic isolation lab. Node >=22. No global patches, external calls or filesystem writes.
import { test } from 'node:test';
import assert from 'node:assert/strict';

test('context-owned mock restores before the next sibling starts', async (t) => {
  const api = { read: () => 'real-local-value' };
  await t.test('scoped replacement', (child) => {
    child.mock.method(api, 'read', () => 'fixture-value');
    assert.equal(api.read(), 'fixture-value');
  });
  await t.test('next sibling sees original implementation', () => {
    assert.equal(api.read(), 'real-local-value');
  });
});

test('copying only the outer array/object leaves nested aliases', () => {
  const baseline = [{ content: [{ text: 'seed' }] }];
  const shallow = baseline.map(item => ({ ...item }));
  shallow[0].content[0].text = 'mutated';
  assert.equal(baseline[0].content[0].text, 'mutated');
  const fresh = [{ content: [{ text: 'seed' }] }];
  const separate = structuredClone(fresh);
  separate[0].content[0].text = 'mutated';
  assert.equal(fresh[0].content[0].text, 'seed');
});

test('frozen wrappers do not freeze nested JSON declarations', () => {
  const declaration = Object.freeze({ parameters: { type: 'string' } });
  assert.equal(Object.isFrozen(declaration), true);
  declaration.parameters.type = 'number';
  assert.equal(declaration.parameters.type, 'number');
  const isolated = structuredClone(declaration.parameters);
  isolated.type = 'boolean';
  assert.equal(declaration.parameters.type, 'number');
});

test('a fresh fixture factory resets consumable queues', () => {
  const factory = () => { const queue = ['A', 'B']; return () => queue.shift(); };
  const shared = factory();
  assert.deepEqual([shared(), shared()], ['A', 'B']);
  assert.deepEqual([factory()(), factory()()], ['A', 'A']);
});

test('join owned async work before asserting teardown and starting the next case', async () => {
  let release;
  const latch = new Promise(resolve => { release = resolve; });
  const state = { value: 0 };
  const work = latch.then(() => { state.value = 1; });
  assert.equal(state.value, 0);
  release();
  await work;
  assert.equal(state.value, 1);
  // No detached operation survives this test. Joining is explicit, not a sleep guess.
});
