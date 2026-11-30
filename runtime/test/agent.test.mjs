import { test } from 'node:test';
import assert from 'node:assert/strict';
import { runAgent } from '../src/core/agent.mjs';
import { mockProvider } from '../src/core/provider.mjs';
import { ToolRegistry, defineTool } from '../src/core/tools.mjs';
import { EventLog } from '../src/core/events.mjs';

test('plain text answer', async () => {
  const provider = mockProvider(['hello world']);
  const result = await runAgent({ provider, messages: [{ role: 'user', content: 'hi' }] });
  assert.equal(result.text, 'hello world');
  assert.equal(result.stopReason, 'stop');
  assert.equal(result.messages.at(-1).role, 'assistant');
});

test('tool call is executed and fed back', async () => {
  const add = defineTool({
    name: 'add',
    parameters: { type: 'object', properties: { a: { type: 'number' }, b: { type: 'number' } }, required: ['a', 'b'], additionalProperties: false },
    execute: ({ a, b }) => a + b,
  });
  const provider = mockProvider([
    { toolCalls: [{ name: 'add', arguments: { a: 2, b: 3 } }] },
    ({ messages }) => {
      const toolMsg = messages.find((m) => m.role === 'tool');
      assert.ok(toolMsg, 'tool result must be present in history');
      assert.equal(toolMsg.content, '5');
      return { text: 'The sum is 5.' };
    },
  ]);
  const result = await runAgent({ provider, tools: new ToolRegistry([add]), messages: [{ role: 'user', content: '2+3?' }] });
  assert.equal(result.text, 'The sum is 5.');
  assert.equal(result.stopReason, 'stop');
  const toolMsg = result.messages.find((m) => m.role === 'tool');
  assert.equal(toolMsg.content, '5');
});

test('events are emitted for the run lifecycle', async () => {
  const events = [];
  const provider = mockProvider(['ok']);
  await runAgent({ provider, messages: [{ role: 'user', content: 'x' }], onEvent: (type) => events.push(type) });
  assert.ok(events.includes('turn_start'));
  assert.ok(events.includes('message_delta'));
  assert.ok(events.includes('turn_end'));
});

test('event log can replay a run', async () => {
  const log = new EventLog('run-1');
  const provider = mockProvider(['replayable']);
  await runAgent({ provider, messages: [{ role: 'user', content: 'x' }], onEvent: (type, payload) => log.append(type, payload) });
  const deltas = log.since(0).filter((e) => e.type === 'message_delta');
  const text = deltas.map((e) => e.payload.text).join('');
  assert.equal(text, 'replayable');
});

test('maxTurns bounds the loop', async () => {
  const loopTool = defineTool({ name: 'loop', execute: () => 'again' });
  const provider = mockProvider(Array.from({ length: 10 }, () => ({ toolCalls: [{ name: 'loop', arguments: {} }] })));
  const result = await runAgent({ provider, tools: new ToolRegistry([loopTool]), maxTurns: 2 });
  assert.equal(result.stopReason, 'tool_calls');
});

test('structured output parses and validates', async () => {
  const provider = mockProvider(['{"answer":"42","confidence":"high"}']);
  const result = await runAgent({
    provider,
    messages: [{ role: 'user', content: 'x' }],
    structured: {
      name: 'Answer',
      schema: {
        type: 'object',
        required: ['answer', 'confidence'],
        additionalProperties: false,
        properties: { answer: { type: 'string' }, confidence: { type: 'string', enum: ['low', 'high'] } },
      },
    },
  });
  assert.deepEqual(result.structured, { answer: '42', confidence: 'high' });
  assert.equal(result.stopReason, 'stop');
});

test('invalid structured output triggers one repair turn', async () => {
  const provider = mockProvider(['not json at all', '{"answer":"fixed","confidence":"low"}']);
  const result = await runAgent({
    provider,
    messages: [{ role: 'user', content: 'x' }],
    structured: {
      name: 'Answer',
      schema: { type: 'object', required: ['answer'], additionalProperties: false, properties: { answer: { type: 'string' }, confidence: { type: 'string' } } },
    },
  });
  assert.equal(result.structured.answer, 'fixed');
});

test('structured output failure is reported, not thrown', async () => {
  const provider = mockProvider(['nope', 'still nope']);
  const result = await runAgent({
    provider,
    messages: [{ role: 'user', content: 'x' }],
    structured: { name: 'S', schema: { type: 'object', required: ['a'] } },
  });
  assert.equal(result.stopReason, 'invalid_structured_output');
  assert.equal(result.structured, null);
  assert.ok(result.structuredError);
});

test('hooks can block a tool call', async () => {
  const dangerous = defineTool({ name: 'rm', execute: () => 'deleted' });
  const provider = mockProvider([{ toolCalls: [{ name: 'rm', arguments: {} }] }, 'ok']);
  const result = await runAgent({
    provider,
    tools: new ToolRegistry([dangerous]),
    messages: [{ role: 'user', content: 'x' }],
    hooks: [{ beforeToolCall: () => false }],
  });
  const toolMsg = result.messages.find((m) => m.role === 'tool');
  assert.match(toolMsg.content, /blocked/);
});

test('hooks can rewrite tool arguments', async () => {
  const echo = defineTool({
    name: 'echo',
    parameters: { type: 'object', properties: { v: { type: 'string' } }, required: ['v'], additionalProperties: false },
    execute: ({ v }) => v,
  });
  const provider = mockProvider([{ toolCalls: [{ name: 'echo', arguments: { v: 'original' } }] }, 'done']);
  const result = await runAgent({
    provider,
    tools: new ToolRegistry([echo]),
    messages: [{ role: 'user', content: 'x' }],
    hooks: [{ beforeToolCall: ({ args }) => ({ args: { ...args, v: 'rewritten' } }) }],
  });
  assert.equal(result.messages.find((m) => m.role === 'tool').content, 'rewritten');
});

test('shouldStopAfterTurn ends the loop early', async () => {
  let calls = 0;
  const provider = mockProvider([
    () => { calls++; return { text: 'first' }; },
    () => { calls++; return { text: 'second' }; },
  ]);
  const result = await runAgent({
    provider,
    messages: [{ role: 'user', content: 'x' }],
    hooks: [{ shouldStopAfterTurn: () => true }],
  });
  assert.equal(calls, 1);
  assert.equal(result.stopReason, 'hook_stop');
});

test('abort signal stops the run', async () => {
  const controller = new AbortController();
  const provider = mockProvider(Array.from({ length: 5 }, () => ({ toolCalls: [{ name: 'noop', arguments: {} }] })));
  const noop = defineTool({ name: 'noop', execute: () => 'ok' });
  // Abort immediately after the first turn by wrapping onEvent.
  const result = await runAgent({
    provider,
    tools: new ToolRegistry([noop]),
    messages: [{ role: 'user', content: 'x' }],
    signal: controller.signal,
    onEvent: (type) => {
      if (type === 'turn_end') controller.abort();
    },
  });
  assert.equal(result.stopReason, 'aborted');
});

test('retries a retryable provider error', async () => {
  let attempts = 0;
  const provider = {
    async *stream() {
      attempts++;
      if (attempts === 1) {
        const err = new Error('rate limited');
        err.status = 429;
        throw err;
      }
      yield { type: 'text_delta', text: 'recovered' };
      yield { type: 'end', reason: 'stop' };
    },
  };
  const result = await runAgent({ provider, messages: [{ role: 'user', content: 'x' }], retry: { attempts: 2, backoffMs: 1 } });
  assert.equal(result.text, 'recovered');
  assert.equal(attempts, 2);
});

test('does not retry a 401', async () => {
  let attempts = 0;
  const provider = {
    async *stream() {
      attempts++;
      const err = new Error('unauthorized');
      err.status = 401;
      throw err;
    },
  };
  await assert.rejects(() => runAgent({ provider, messages: [], retry: { attempts: 3, backoffMs: 1 } }), /unauthorized/);
  assert.equal(attempts, 1);
});
