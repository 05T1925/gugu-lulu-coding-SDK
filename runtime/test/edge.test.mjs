import { test } from 'node:test';
import assert from 'node:assert/strict';
import { runAgent } from '../src/core/agent.mjs';
import { mockProvider } from '../src/core/provider.mjs';
import { ToolRegistry, defineTool } from '../src/core/tools.mjs';
import { EventLog } from '../src/core/events.mjs';
import { runFlow, agent, parallel } from '../src/flow/flow.mjs';
import { deepResearch, renderMarkdown } from '../src/research/deep-research.mjs';

// ── edge cases: empty, undefined, oversized, concurrent ─────────────────────

test('runAgent works with zero prior messages', async () => {
  const result = await runAgent({ provider: mockProvider(['ok']), messages: [] });
  assert.equal(result.text, 'ok');
});

test('tool returning undefined yields empty content, not "undefined"', async () => {
  const reg = new ToolRegistry([defineTool({ name: 'noop', execute: () => undefined })]);
  const res = await reg.execute('noop', {});
  assert.equal(res.ok, true);
  assert.equal(res.content, '');
});

test('agent loop survives a tool that returns a huge payload', async () => {
  const big = 'x'.repeat(200_000);
  const reg = new ToolRegistry([defineTool({ name: 'big', execute: () => big })]);
  const provider = mockProvider([{ toolCalls: [{ name: 'big', arguments: {} }] }, 'done']);
  const result = await runAgent({ provider, tools: reg, messages: [{ role: 'user', content: 'go' }] });
  assert.equal(result.text, 'done');
  assert.equal(result.messages.find((m) => m.role === 'tool').content.length, 200_000);
});

test('event log handles 10k appends and binary-search replay', () => {
  const log = new EventLog('bulk');
  for (let i = 0; i < 10_000; i++) log.append('e', { i });
  assert.equal(log.lastSeq, 10_000);
  const tail = log.since(9_990);
  assert.equal(tail.length, 10);
  assert.equal(tail[0].seq, 9_991);
});

test('iterate with an already-aborted signal yields nothing', async () => {
  const log = new EventLog('aborted');
  log.append('a');
  const c = new AbortController();
  c.abort();
  const out = [];
  for await (const e of log.iterate({ signal: c.signal })) out.push(e);
  assert.equal(out.length, 0);
});

test('concurrent flows do not share checkpoints', async () => {
  const runner = async ({ prompt }) => prompt;
  const [a, b] = await Promise.all([
    runFlow(() => agent('same-id', { prompt: 'A' }), { runner }),
    runFlow(() => agent('same-id', { prompt: 'B' }), { runner }),
  ]);
  assert.equal(a, 'A');
  assert.equal(b, 'B');
});

test('parallel with zero thunks resolves to an empty array', async () => {
  const result = await runFlow(() => parallel([]), { runner: async () => 1 });
  assert.deepEqual(result, []);
});

test('deepResearch tolerates a reader that returns empty text', async () => {
  const { mkdtempSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const { join } = await import('node:path');
  const dir = mkdtempSync(join(tmpdir(), 'loom-edge-'));
  const result = await deepResearch({
    brief: 'b',
    angles: [{ key: 'a', question: 'q' }],
    runner: async ({ schema }) => {
      if (schema?.required?.includes('findings')) return { findings: [], follow_ups: [] };
      if (schema?.required?.includes('verified')) return { verified: false };
      if (schema?.required?.includes('executive_summary')) return { executive_summary: 'none' };
      return { limitations: [] };
    },
    search: async () => [{ url: 'https://x', title: 't' }],
    read: async () => '',
    depth: 0,
    reportPath: join(dir, 'r.md'),
  });
  assert.equal(result.stats.findings, 0);
  assert.match(result.markdown, /Executive Summary/);
});

test('renderMarkdown tolerates malformed report fields', () => {
  const md = renderMarkdown({ per_question: 'not-an-array', implications: null, bibliography: [{}] });
  assert.match(md, /# Research Report/);
});

test('a tool call with missing required args returns an error result instead of throwing', async () => {
  const reg = new ToolRegistry([
    defineTool({
      name: 'needs',
      parameters: { type: 'object', properties: { x: { type: 'number' } }, required: ['x'], additionalProperties: false },
      execute: ({ x }) => x,
    }),
  ]);
  const res = await reg.execute('needs', {});
  assert.equal(res.ok, false);
  assert.ok(Array.isArray(res.errors));
});
