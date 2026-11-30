import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ToolRegistry, defineTool } from '../src/core/tools.mjs';

test('defineTool validates required fields', () => {
  assert.throws(() => defineTool({ name: '' }), /name/);
  assert.throws(() => defineTool({ name: 'x' }), /execute/);
  assert.throws(() => defineTool({ name: 'x', execute() {}, durability: 'wat' }), /durability/);
});

test('register rejects duplicates', () => {
  const reg = new ToolRegistry([defineTool({ name: 'a', execute: () => 1 })]);
  assert.throws(() => reg.register(defineTool({ name: 'a', execute: () => 2 })), /duplicate/);
});

test('modelSpecs returns provider-neutral shape', () => {
  const reg = new ToolRegistry([
    defineTool({
      name: 'add',
      description: 'add numbers',
      parameters: { type: 'object', properties: { a: { type: 'number' }, b: { type: 'number' } }, required: ['a', 'b'], additionalProperties: false },
      execute: ({ a, b }) => a + b,
    }),
  ]);
  const specs = reg.modelSpecs();
  assert.equal(specs.length, 1);
  assert.equal(specs[0].type, 'function');
  assert.equal(specs[0].function.name, 'add');
  assert.deepEqual(specs[0].function.parameters.required, ['a', 'b']);
});

test('execute validates arguments against schema', async () => {
  const reg = new ToolRegistry([
    defineTool({
      name: 'greet',
      parameters: { type: 'object', properties: { name: { type: 'string' } }, required: ['name'], additionalProperties: false },
      execute: ({ name }) => `hi ${name}`,
    }),
  ]);
  const bad = await reg.execute('greet', {});
  assert.equal(bad.ok, false);
  assert.match(bad.content, /required/);

  const good = await reg.execute('greet', { name: 'bob' });
  assert.equal(good.ok, true);
  assert.equal(good.content, 'hi bob');
});

test('execute handles unknown tool', async () => {
  const reg = new ToolRegistry();
  const res = await reg.execute('nope', {});
  assert.equal(res.ok, false);
  assert.match(res.content, /Unknown tool/);
});

test('execute handles invalid JSON string args', async () => {
  const reg = new ToolRegistry([defineTool({ name: 'x', execute: () => 1 })]);
  const res = await reg.execute('x', '{not json');
  assert.equal(res.ok, false);
  assert.match(res.content, /invalid JSON/);
});

test('execute returns error object when tool throws', async () => {
  const reg = new ToolRegistry([defineTool({ name: 'boom', execute: () => { throw new Error('kaboom'); } })]);
  const res = await reg.execute('boom', {});
  assert.equal(res.ok, false);
  assert.match(res.content, /kaboom/);
});

test('execute enforces per-tool timeout', async () => {
  const reg = new ToolRegistry([
    defineTool({
      name: 'slow',
      timeoutMs: 20,
      execute: () => new Promise((resolve) => setTimeout(() => resolve('late'), 200)),
    }),
  ]);
  const res = await reg.execute('slow', {});
  assert.equal(res.ok, false);
  assert.match(res.content, /timed out/);
});

test('execute honours abort signal', async () => {
  const controller = new AbortController();
  const reg = new ToolRegistry([
    defineTool({
      name: 'long',
      timeoutMs: 5000,
      execute: ({ signal }) =>
        new Promise((resolve, reject) => {
          signal.addEventListener('abort', () => reject(new Error('aborted by caller')), { once: true });
        }),
    }),
  ]);
  setTimeout(() => controller.abort(new Error('caller cancelled')), 10);
  const res = await reg.execute('long', {}, { signal: controller.signal });
  assert.equal(res.ok, false);
});
