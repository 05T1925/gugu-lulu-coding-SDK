import { assertValid } from './schema.mjs';

/**
 * Tool = name + JSON-Schema parameters + an async executor.
 *
 * Two details are worth copying from production systems:
 *  - `durability` lets the runtime decide what may be retried after a crash.
 *  - the model-facing `name` is separated from the internal `runtimeName`,
 *    so you can alias/version a tool without breaking prompts.
 */
export function defineTool({
  name,
  label,
  description = '',
  parameters = { type: 'object', properties: {}, additionalProperties: false },
  execute,
  timeoutMs = 60_000,
  durability = 'sideEffecting',
  executionMode = 'sequential',
}) {
  if (!name) throw new TypeError('tool requires a name');
  if (typeof execute !== 'function') throw new TypeError(`tool "${name}" requires execute()`);
  if (!['readOnly', 'idempotent', 'sideEffecting'].includes(durability)) {
    throw new TypeError(`tool "${name}" has invalid durability "${durability}"`);
  }
  return Object.freeze({
    name,
    label: label ?? name,
    description,
    parameters,
    execute,
    timeoutMs,
    durability,
    executionMode,
  });
}

export class ToolRegistry {
  constructor(tools = []) {
    this._tools = new Map();
    for (const tool of tools) this.register(tool);
  }

  register(tool) {
    if (this._tools.has(tool.name)) throw new Error(`duplicate tool "${tool.name}"`);
    this._tools.set(tool.name, tool);
    return this;
  }

  unregister(name) {
    return this._tools.delete(name);
  }

  get(name) {
    return this._tools.get(name);
  }

  has(name) {
    return this._tools.has(name);
  }

  list() {
    return [...this._tools.values()];
  }

  /** Tool specs in a provider-neutral shape. */
  modelSpecs() {
    return this.list().map((t) => ({
      type: 'function',
      function: { name: t.name, description: t.description, parameters: t.parameters },
    }));
  }

  /** Validate arguments and execute, honouring per-tool timeout and abort. */
  async execute(name, args, { signal, context } = {}) {
    const tool = this._tools.get(name);
    if (!tool) {
      return { ok: false, isError: true, content: `Unknown tool "${name}". Available: ${[...this._tools.keys()].join(', ')}` };
    }
    let parsed = args;
    if (typeof args === 'string') {
      try {
        parsed = JSON.parse(args || '{}');
      } catch {
        return { ok: false, isError: true, content: `Tool "${name}" received invalid JSON arguments.` };
      }
    }
    try {
      assertValid(parsed ?? {}, tool.parameters, `tool "${name}" arguments`);
    } catch (err) {
      return { ok: false, isError: true, content: err.message, errors: err.errors };
    }

    const controller = new AbortController();
    const onAbort = () => controller.abort(signal.reason);
    signal?.addEventListener('abort', onAbort, { once: true });
    const timer = setTimeout(() => controller.abort(new Error(`tool "${name}" timed out after ${tool.timeoutMs}ms`)), tool.timeoutMs);
    // A tool that ignores its AbortSignal must still be cut off: race an
    // abort rejection against the tool promise.
    const aborted = new Promise((_, reject) => {
      controller.signal.addEventListener(
        'abort',
        () => reject(controller.signal.reason ?? new Error('aborted')),
        { once: true },
      );
    });
    try {
      const result = await Promise.race([tool.execute(parsed ?? {}, { signal: controller.signal, context }), aborted]);
      const content = result === undefined ? '' : typeof result === 'string' ? result : JSON.stringify(result);
      return { ok: true, isError: false, content, result };
    } catch (err) {
      const message = controller.signal.aborted && controller.signal.reason
        ? String(controller.signal.reason?.message ?? controller.signal.reason)
        : String(err?.message ?? err);
      return { ok: false, isError: true, content: `Tool "${name}" failed: ${message}` };
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener('abort', onAbort);
    }
  }
}
