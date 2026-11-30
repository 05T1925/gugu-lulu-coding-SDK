/**
 * Quickstart — runs fully offline with a mock provider.
 *
 *   node examples/quickstart.mjs
 *
 * Swap `mockProvider` for `openaiProvider` / `anthropicProvider` and it talks
 * to a real model; nothing else changes.
 */
import { runAgent, mockProvider, ToolRegistry, defineTool, EventLog, toSseFrame } from '../src/index.mjs';

const tools = new ToolRegistry([
  defineTool({
    name: 'search_docs',
    description: 'Search a local corpus and return matching snippets.',
    parameters: {
      type: 'object',
      properties: { query: { type: 'string', minLength: 1 } },
      required: ['query'],
      additionalProperties: false,
    },
    execute: async ({ query }) => `Found 3 docs for "${query}": [routing, caching, retries]`,
  }),
]);

// Two scripted turns: ask for a tool, then answer using its output.
const provider = mockProvider([
  { toolCalls: [{ name: 'search_docs', arguments: { query: 'retry policy' } }] },
  ({ messages }) => {
    const toolOutput = messages.filter((m) => m.role === 'tool').at(-1)?.content ?? '';
    return { text: `Based on the docs: ${toolOutput}` };
  },
]);

const log = new EventLog('demo-run');

const result = await runAgent({
  provider,
  system: 'You are a concise assistant. Use tools when useful.',
  messages: [{ role: 'user', content: 'What is our retry policy?' }],
  tools,
  onEvent: (type, payload) => log.append(type, payload),
});

console.log('── answer ─────────────────────────────');
console.log(result.text);
console.log('── usage ──────────────────────────────');
console.log(result.usage);
console.log('── events (SSE frames) ────────────────');
for (const event of log.since(0).slice(0, 6)) process.stdout.write(toSseFrame(event));
console.log(`… ${log.size} events total, lastSeq=${log.lastSeq}`);
