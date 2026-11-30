import { ToolRegistry } from './tools.mjs';
import { assertValid, parseJsonLoose, formatSchemaInstruction } from './schema.mjs';

/**
 * The agent loop.
 *
 * One turn = one model call. Tool calls returned by the model are executed,
 * their results appended as `tool` messages, then the loop continues. This is
 * the smallest correct shape; everything else (memory, planning, sandboxes) is
 * an add-on, not a rewrite.
 *
 * Notable behaviours borrowed from production runtimes:
 *  - status and type are separate: `stopReason` is data, not control flow.
 *  - retries are classified (retryable vs not) and bounded.
 *  - every step emits an event, so the run can be replayed and observed.
 */
export async function runAgent({
  provider,
  model,
  messages = [],
  system,
  tools = new ToolRegistry(),
  maxTurns = 20,
  hooks = [],
  signal,
  retry = { attempts: 2, backoffMs: 150 },
  onEvent = () => {},
  structured = null,
  context = {},
} = {}) {
  if (!provider || typeof provider.stream !== 'function') throw new TypeError('runAgent requires a provider with .stream()');
  const toolList = Array.isArray(tools) ? new ToolRegistry(tools) : tools;
  const history = messages.map((m) => ({ ...m }));
  const emit = (type, payload) => onEvent(type, payload);

  let systemPrompt = system ?? '';
  if (structured?.schema) {
    systemPrompt = [systemPrompt, formatSchemaInstruction(structured.name ?? 'output', structured.schema)].filter(Boolean).join('\n\n');
  }

  let ctx = { messages: history, system: systemPrompt, model, context };
  for (const hook of hooks) {
    if (hook.transformContext) ctx = (await hook.transformContext(ctx)) ?? ctx;
  }
  systemPrompt = ctx.system ?? systemPrompt;

  let usage = { input: 0, output: 0 };
  let totalText = '';
  let stopReason = 'stop';
  const MAX_TOOL_ROUNDS_PER_TURN = 8;

  for (let turn = 0; turn < maxTurns; turn++) {
    if (signal?.aborted) return finish('aborted');
    emit('turn_start', { turn });

    const request = {
      model,
      messages: buildMessages(systemPrompt, ctx.messages),
      tools: toolList.list().length ? toolList.modelSpecs() : undefined,
      signal,
      responseSchema: structured?.schema,
    };

    let turnText = '';
    const toolCalls = [];
    let turnUsage = { input: 0, output: 0 };
    let endReason = 'stop';

    const runStream = async () => {
      let stream = provider.stream(request);
      for (const hook of hooks) {
        if (hook.wrapModelStream) stream = hook.wrapModelStream(stream, { turn, history: ctx.messages });
      }
      for await (const evt of stream) {
        switch (evt.type) {
          case 'text_delta':
            turnText += evt.text;
            emit('message_delta', { turn, text: evt.text });
            break;
          case 'thinking_delta':
            emit('thinking_delta', { turn, text: evt.text });
            break;
          case 'tool_call':
            toolCalls.push(evt);
            emit('tool_call_requested', { turn, id: evt.id, name: evt.name });
            break;
          case 'usage':
            turnUsage = { input: evt.input ?? 0, output: evt.output ?? 0 };
            break;
          case 'end':
            endReason = evt.reason ?? 'stop';
            break;
          default:
            break; // unknown events are tolerated by design
        }
      }
    };

    await withRetry(runStream, retry, emit, signal);

    usage = { input: usage.input + turnUsage.input, output: usage.output + turnUsage.output };
    totalText += turnText;

    const assistantMessage = { role: 'assistant', content: turnText };
    if (toolCalls.length) {
      assistantMessage.tool_calls = toolCalls.map((c) => ({ id: c.id, name: c.name, arguments: c.arguments }));
    }
    ctx.messages.push(assistantMessage);
    emit('turn_end', { turn, text: turnText, toolCalls: toolCalls.length, usage: turnUsage });

    if (toolCalls.length) {
      let rounds = 0;
      for (const call of toolCalls) {
        if (signal?.aborted) return finish('aborted');
        if (++rounds > MAX_TOOL_ROUNDS_PER_TURN) break;
        const result = await executeToolCall(call, { tools: toolList, hooks, signal, context, turn, emit });
        ctx.messages.push({ role: 'tool', tool_call_id: call.id, name: call.name, content: result.content });
      }
      stopReason = 'tool_calls';
      continue; // let the model react to tool output
    }

    let shouldStop = false;
    for (const hook of hooks) {
      if (hook.shouldStopAfterTurn && (await hook.shouldStopAfterTurn({ turn, messages: ctx.messages, text: turnText, context }))) shouldStop = true;
    }
    if (shouldStop) {
      stopReason = 'hook_stop';
      break;
    }
    if (endReason === 'length') {
      stopReason = 'length';
      break;
    }
    stopReason = 'stop';
    break;
  }

  function finish(reason) {
    for (const hook of hooks) {
      if (hook.beforeDone) {
        try {
          hook.beforeDone({ messages: ctx.messages, text: totalText, stopReason: reason, usage });
        } catch {
          /* hooks must not break teardown */
        }
      }
    }
    return { messages: ctx.messages, text: totalText, usage, stopReason: reason, structured: null };
  }

  if (structured?.schema) {
    const parsed = await coerceStructured({ text: totalText, schema: structured.schema, name: structured.name, provider, request: () => ({
      model,
      messages: buildMessages(systemPrompt, ctx.messages),
      signal,
    }), emit, retry, hooks });
    const result = finish(parsed.ok ? 'stop' : 'invalid_structured_output');
    result.structured = parsed.value ?? null;
    result.structuredError = parsed.ok ? null : parsed.error;
    return result;
  }

  return finish(stopReason);
}

async function executeToolCall(call, { tools, hooks, signal, context, turn, emit }) {
  emit('tool_execution_start', { turn, id: call.id, name: call.name });
  // Hooks receive structured arguments, not the raw JSON string, so they can
  // inspect/rewrite fields without parsing themselves.
  let args = call.arguments;
  if (typeof args === 'string') {
    try {
      args = JSON.parse(args || '{}');
    } catch {
      args = {};
    }
  }
  for (const hook of hooks) {
    if (!hook.beforeToolCall) continue;
    const verdict = await hook.beforeToolCall({ callId: call.id, toolName: call.name, args, turn, context });
    if (verdict === false) {
      emit('tool_execution_end', { turn, id: call.id, name: call.name, ok: false, blocked: true });
      return { ok: false, isError: true, content: `Tool "${call.name}" was blocked by a hook.` };
    }
    if (verdict && typeof verdict === 'object' && verdict.args !== undefined) args = verdict.args;
  }

  let result = await tools.execute(call.name, args, { signal, context });

  for (const hook of hooks) {
    if (!hook.afterToolCall) continue;
    const replaced = await hook.afterToolCall({ callId: call.id, toolName: call.name, args, result, turn, context });
    if (replaced && typeof replaced === 'object' && 'content' in replaced) result = replaced;
  }

  emit('tool_execution_end', { turn, id: call.id, name: call.name, ok: result.ok, isError: result.isError });
  return result;
}

async function withRetry(fn, { attempts = 1, backoffMs = 150 } = {}, emit, signal) {
  let lastError;
  for (let i = 0; i < Math.max(1, attempts); i++) {
    try {
      return await fn();
    } catch (err) {
      lastError = err;
      const retryable = err?.retryable !== false && err?.status !== 401 && err?.status !== 403 && err?.status !== 400;
      if (signal?.aborted || !retryable || i === attempts - 1) break;
      emit('model_retry', { attempt: i + 1, message: String(err?.message ?? err) });
      await sleep(backoffMs * 2 ** i, signal);
    }
  }
  throw lastError;
}

async function coerceStructured({ text, schema, name, provider, request, emit, retry, hooks }) {
  const tryParse = (candidate) => {
    try {
      const value = parseJsonLoose(candidate);
      assertValid(value, schema, name ?? 'output');
      return { ok: true, value };
    } catch (err) {
      return { ok: false, error: String(err?.message ?? err) };
    }
  };

  const first = tryParse(text);
  if (first.ok) return first;

  emit('structured_repair', { error: first.error });
  // One bounded repair turn: ask the model to fix its own output.
  const repairMessages = [
    ...request().messages,
    { role: 'user', content: `Your previous output was not valid against the schema:\n${first.error}\n\nReturn ONLY corrected JSON.` },
  ];
  let repaired = '';
  try {
    const run = async () => {
      let stream = provider.stream({ ...request(), messages: repairMessages, responseSchema: schema });
      for (const hook of hooks ?? []) {
        if (hook.wrapModelStream) stream = hook.wrapModelStream(stream, { turn: -1, history: repairMessages });
      }
      for await (const evt of stream) if (evt.type === 'text_delta') repaired += evt.text;
    };
    await withRetry(run, retry, emit);
  } catch (err) {
    return { ok: false, error: `${first.error}; repair failed: ${err.message}` };
  }
  return tryParse(repaired);
}

function buildMessages(systemPrompt, messages) {
  return systemPrompt ? [{ role: 'system', content: systemPrompt }, ...messages] : messages;
}

function sleep(ms, signal) {
  return new Promise((resolve) => {
    const t = setTimeout(resolve, ms);
    signal?.addEventListener('abort', () => {
      clearTimeout(t);
      resolve();
    }, { once: true });
  });
}
