import { parseSseStream } from './events.mjs';

/**
 * Provider = anything that can stream a model turn.
 *
 * Contract (async iterable of events):
 *   { type: 'text_delta',     text }
 *   { type: 'thinking_delta', text }
 *   { type: 'tool_call', id, name, arguments }   // complete call
 *   { type: 'usage', input, output }
 *   { type: 'end', reason }                       // 'stop' | 'tool_calls' | 'length'
 *
 * Keeping the contract this small is what makes the rest of the kit portable:
 * swap OpenAI for Anthropic, a local model, or a mock, and nothing else changes.
 */

/** A scripted provider for tests and offline demos. */
export function mockProvider(steps) {
  const queue = steps.slice();
  return {
    name: 'mock',
    async *stream({ messages } = {}) {
      const step = queue.shift();
      if (!step) {
        yield { type: 'text_delta', text: '(mock exhausted)' };
        yield { type: 'end', reason: 'stop' };
        return;
      }
      const turn = typeof step === 'function' ? await step({ messages }) : step;
      if (typeof turn === 'string') {
        yield { type: 'text_delta', text: turn };
        yield { type: 'usage', input: 0, output: turn.length };
        yield { type: 'end', reason: 'stop' };
        return;
      }
      if (turn.thinking) yield { type: 'thinking_delta', text: turn.thinking };
      if (turn.text) {
        // Chunk text to exercise streaming paths.
        for (const piece of chunk(turn.text, 12)) yield { type: 'text_delta', text: piece };
      }
      for (const call of turn.toolCalls ?? []) {
        yield {
          type: 'tool_call',
          id: call.id ?? `call_${Math.random().toString(36).slice(2, 10)}`,
          name: call.name,
          arguments: typeof call.arguments === 'string' ? call.arguments : JSON.stringify(call.arguments ?? {}),
        };
      }
      yield { type: 'usage', input: turn.inputTokens ?? 0, output: turn.outputTokens ?? 0 };
      yield { type: 'end', reason: turn.toolCalls?.length ? 'tool_calls' : 'stop' };
    },
  };
}

/**
 * OpenAI-compatible streaming provider.
 * Works with OpenAI, Azure, Ollama, vLLM, LM Studio, or any compatible gateway.
 */
export function openaiProvider({
  baseUrl = 'https://api.openai.com/v1',
  apiKey,
  model = 'gpt-4o-mini',
  headers = {},
  fetchImpl = globalThis.fetch,
  temperature,
  maxTokens,
  extraBody = {},
} = {}) {
  const url = `${baseUrl.replace(/\/$/, '')}/chat/completions`;
  return {
    name: 'openai',
    model,
    async *stream({ messages, tools, signal, responseSchema }) {
      const body = {
        model,
        messages: messages.map(toOpenAiMessage),
        stream: true,
        ...(tools?.length ? { tools, tool_choice: 'auto' } : {}),
        ...(temperature !== undefined ? { temperature } : {}),
        ...(maxTokens !== undefined ? { max_tokens: maxTokens } : {}),
        ...(responseSchema ? { response_format: { type: 'json_object' } } : {}),
        ...extraBody,
      };
      const res = await fetchImpl(url, {
        method: 'POST',
        headers: { 'content-type': 'application/json', ...(apiKey ? { authorization: `Bearer ${apiKey}` } : {}), ...headers },
        body: JSON.stringify(body),
        signal,
      });
      if (!res.ok) {
        const text = await res.text().catch(() => '');
        const err = new Error(`provider HTTP ${res.status}: ${text.slice(0, 500)}`);
        err.status = res.status;
        err.retryable = res.status === 429 || res.status >= 500;
        throw err;
      }

      const toolCalls = new Map();
      let finish = 'stop';
      let usage = null;

      for await (const frame of parseSseStream(res.body)) {
        const choice = frame.choices?.[0];
        if (frame.usage) usage = frame.usage;
        if (!choice) continue;

        const delta = choice.delta ?? {};
        if (delta.content) yield { type: 'text_delta', text: delta.content };
        if (delta.reasoning_content) yield { type: 'thinking_delta', text: delta.reasoning_content };

        for (const tc of delta.tool_calls ?? []) {
          const idx = tc.index ?? 0;
          const acc = toolCalls.get(idx) ?? { id: '', name: '', arguments: '' };
          if (tc.id) acc.id = tc.id;
          if (tc.function?.name) acc.name += tc.function.name;
          if (tc.function?.arguments) acc.arguments += tc.function.arguments;
          toolCalls.set(idx, acc);
        }
        if (choice.finish_reason) finish = choice.finish_reason;
      }

      for (const [, call] of [...toolCalls.entries()].sort((a, b) => a[0] - b[0])) {
        yield { type: 'tool_call', id: call.id || `call_${Math.random().toString(36).slice(2, 10)}`, name: call.name, arguments: call.arguments || '{}' };
      }
      if (usage) yield { type: 'usage', input: usage.prompt_tokens ?? 0, output: usage.completion_tokens ?? 0 };
      yield { type: 'end', reason: finish === 'tool_calls' ? 'tool_calls' : finish === 'length' ? 'length' : 'stop' };
    },
  };
}

/** Anthropic-compatible provider (Messages API, streaming). */
export function anthropicProvider({
  baseUrl = 'https://api.anthropic.com/v1',
  apiKey,
  model = 'claude-sonnet-4-5',
  version = '2023-06-01',
  maxTokens = 4096,
  fetchImpl = globalThis.fetch,
} = {}) {
  const url = `${baseUrl.replace(/\/$/, '')}/messages`;
  return {
    name: 'anthropic',
    model,
    async *stream({ messages, tools, system, signal }) {
      const body = {
        model,
        max_tokens: maxTokens,
        stream: true,
        system: system ? [{ type: 'text', text: system }] : undefined,
        messages: messages.filter((m) => m.role !== 'system').map(toAnthropicMessage),
        ...(tools?.length
          ? { tools: tools.map((t) => ({ name: t.function.name, description: t.function.description, input_schema: t.function.parameters })) }
          : {}),
      };
      const res = await fetchImpl(url, {
        method: 'POST',
        headers: { 'content-type': 'application/json', 'anthropic-version': version, ...(apiKey ? { 'x-api-key': apiKey } : {}) },
        body: JSON.stringify(body),
        signal,
      });
      if (!res.ok) {
        const text = await res.text().catch(() => '');
        const err = new Error(`provider HTTP ${res.status}: ${text.slice(0, 500)}`);
        err.status = res.status;
        err.retryable = res.status === 429 || res.status >= 500;
        throw err;
      }
      const blocks = new Map();
      let stop = 'stop';
      let inputTokens = 0;
      let outputTokens = 0;
      for await (const frame of parseSseStream(res.body)) {
        if (frame.type === 'message_start') inputTokens = frame.message?.usage?.input_tokens ?? 0;
        if (frame.type === 'content_block_start' && frame.content_block?.type === 'tool_use') {
          blocks.set(frame.index, { id: frame.content_block.id, name: frame.content_block.name, json: '' });
        }
        if (frame.type === 'content_block_delta') {
          if (frame.delta?.type === 'text_delta') yield { type: 'text_delta', text: frame.delta.text };
          if (frame.delta?.type === 'thinking_delta') yield { type: 'thinking_delta', text: frame.delta.thinking };
          if (frame.delta?.type === 'input_json_delta') {
            const acc = blocks.get(frame.index);
            if (acc) acc.json += frame.delta.partial_json ?? '';
          }
        }
        if (frame.type === 'message_delta') {
          stop = frame.delta?.stop_reason ?? stop;
          outputTokens = frame.usage?.output_tokens ?? outputTokens;
        }
      }
      for (const [, call] of [...blocks.entries()].sort((a, b) => a[0] - b[0])) {
        yield { type: 'tool_call', id: call.id, name: call.name, arguments: call.json || '{}' };
      }
      yield { type: 'usage', input: inputTokens, output: outputTokens };
      yield { type: 'end', reason: stop === 'tool_use' ? 'tool_calls' : 'stop' };
    },
  };
}

function toOpenAiMessage(m) {
  if (m.role === 'tool') return { role: 'tool', tool_call_id: m.tool_call_id, content: m.content };
  if (m.role === 'assistant' && m.tool_calls?.length) {
    return {
      role: 'assistant',
      content: m.content ?? '',
      tool_calls: m.tool_calls.map((c) => ({ id: c.id, type: 'function', function: { name: c.name, arguments: c.arguments } })),
    };
  }
  return { role: m.role, content: m.content ?? '' };
}

function toAnthropicMessage(m) {
  if (m.role === 'tool') {
    return { role: 'user', content: [{ type: 'tool_result', tool_use_id: m.tool_call_id, content: String(m.content ?? '') }] };
  }
  if (m.role === 'assistant' && m.tool_calls?.length) {
    const content = [];
    if (m.content) content.push({ type: 'text', text: m.content });
    for (const c of m.tool_calls) {
      let input = {};
      try {
        input = JSON.parse(c.arguments || '{}');
      } catch {
        input = {};
      }
      content.push({ type: 'tool_use', id: c.id, name: c.name, input });
    }
    return { role: 'assistant', content };
  }
  return { role: m.role === 'assistant' ? 'assistant' : 'user', content: String(m.content ?? '') };
}

function chunk(text, size) {
  if (!text) return [];
  const out = [];
  for (let i = 0; i < text.length; i += size) out.push(text.slice(i, i + size));
  return out;
}
