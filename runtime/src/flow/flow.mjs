import { AsyncLocalStorage } from 'node:async_hooks';
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { dirname } from 'node:path';

/**
 * Code-as-workflow engine.
 *
 * A flow is ordinary async JavaScript. The engine adds four primitives:
 *   phase(name)            — label a stage (for logs/events)
 *   agent(id, opts)        — a unit of model work, keyed for checkpointing
 *   parallel(thunks)       — fan-out with bounded concurrency
 *   subflow(id, fn)        — nested scope with its own id prefix
 *   script(id, fn)         — pure local computation, no model
 *
 * Why code instead of YAML: loops, per-item logic and data-dependent fan-out
 * are one line of JS, and you can unit-test the flow by injecting a fake runner.
 */

const als = new AsyncLocalStorage();
const MAX_DEPTH = 6;

export class FlowError extends Error {
  constructor(message) {
    super(message);
    this.name = 'FlowError';
  }
}

function ctx() {
  const c = als.getStore();
  if (!c) throw new FlowError('flow primitives must be called inside runFlow()');
  return c;
}

/** Label the current phase. */
export function phase(name) {
  const c = ctx();
  c.phase = name;
  c.emit?.('phase', { phase: name, at: Date.now() });
}

/** Log a message scoped to the current phase. */
export function log(message) {
  const c = ctx();
  c.emit?.('log', { phase: c.phase, message: String(message) });
  if (typeof c.onLog === 'function') c.onLog(`[${c.phase ?? 'flow'}] ${message}`);
}

/**
 * Run one unit of agent work.
 * @param {string} id  stable id (becomes the checkpoint key)
 * @param {object} opts  { prompt, schema, retry, timeoutMs, model, force }
 */
export async function agent(id, opts = {}) {
  const c = ctx();
  const key = `${c.idPrefix}${id}`;
  if (!opts.force && c.checkpoint?.has(key)) {
    c.emit?.('agent_cache_hit', { id: key });
    return c.checkpoint.get(key);
  }
  if (!c.runner) throw new FlowError('no runner configured; pass { runner } to runFlow()');
  if (typeof c.runner !== 'function') throw new FlowError('runner must be a function');

  c.emit?.('agent_start', { id: key, phase: c.phase, prompt: truncate(opts.prompt, 200) });
  const startedAt = Date.now();
  const attempts = opts.retry ?? c.retry ?? 1;
  let lastError;
  await c.sem.acquire();
  try {
    for (let attempt = 0; attempt < Math.max(1, attempts); attempt++) {
      try {
        const value = await withTimeout(
          c.runner({ id: key, prompt: opts.prompt, schema: opts.schema, model: opts.model, phase: c.phase, signal: c.signal }),
          opts.timeoutMs ?? c.timeoutMs,
          c.signal,
        );
        c.checkpoint?.set(key, value);
        c.emit?.('agent_end', { id: key, phase: c.phase, ms: Date.now() - startedAt, ok: true });
        return value;
      } catch (err) {
        lastError = err;
        if (c.signal?.aborted) break;
        if (attempt < Math.max(1, attempts) - 1) {
          c.emit?.('agent_retry', { id: key, attempt: attempt + 1, error: String(err?.message ?? err) });
          await sleep(200 * 2 ** attempt, c.signal);
        }
      }
    }
  } finally {
    c.sem.release();
  }
  c.emit?.('agent_end', { id: key, phase: c.phase, ms: Date.now() - startedAt, ok: false });
  throw lastError;
}

/**
 * Fan-out. Failures become `null` by default (one broken branch must not kill
 * the flow); pass `{ throwOnError: true }` to fail fast.
 */
export async function parallel(thunks, { throwOnError = false } = {}) {
  const c = ctx();
  const results = await Promise.all(
    thunks.map(async (thunk) => {
      try {
        return await thunk();
      } catch (err) {
        c.emit?.('parallel_error', { error: String(err?.message ?? err) });
        if (throwOnError) throw err;
        return null;
      }
    }),
  );
  return results;
}

/** Run a nested flow with its own id namespace. */
export async function subflow(id, fn) {
  const parent = ctx();
  if (parent.depth >= MAX_DEPTH) throw new FlowError(`subflow depth limit (${MAX_DEPTH}) exceeded at "${id}"`);
  const child = {
    ...parent,
    idPrefix: `${parent.idPrefix}${id}/`,
    depth: parent.depth + 1,
    phase: parent.phase,
  };
  return als.run(child, fn);
}

/** Run a pure local computation. Same checkpointing semantics as agent(). */
export async function script(id, fn) {
  const c = ctx();
  const key = `${c.idPrefix}${id}`;
  if (c.checkpoint?.has(key)) return c.checkpoint.get(key);
  const value = await fn({ log, phase, checkpoint: c.checkpoint, signal: c.signal });
  c.checkpoint?.set(key, value);
  c.emit?.('script_end', { id: key, phase: c.phase });
  return value;
}

/** Map over items with bounded concurrency, preserving order. */
export async function map(items, fn, { concurrency = 4 } = {}) {
  const sem = new Semaphore(concurrency);
  return Promise.all(
    items.map((item, index) =>
      sem.run(async () => {
        const c = ctx();
        return als.run({ ...c, idPrefix: `${c.idPrefix}map${index}/` }, () => fn(item, index));
      }),
    ),
  );
}

/** Define a reusable flow. */
export function defineFlow(name, fn) {
  return {
    name,
    async run(options = {}) {
      return runFlow(fn, options);
    },
  };
}

/** Execute a flow function. */
export async function runFlow(fn, {
  runner,
  concurrency = 4,
  checkpoint,
  signal,
  retry = 1,
  timeoutMs = 15 * 60_000,
  onLog,
  onEvent,
} = {}) {
  const store = {
    runner,
    sem: new Semaphore(concurrency),
    checkpoint: checkpoint ?? memoryCheckpoint(),
    signal,
    retry,
    timeoutMs,
    idPrefix: '',
    depth: 0,
    phase: undefined,
    onLog,
    emit: onEvent,
  };
  return als.run(store, () => fn());
}

/* ─────────────────────────── checkpoints ─────────────────────────── */

export function memoryCheckpoint(initial = new Map()) {
  return {
    kind: 'memory',
    has: (k) => initial.has(k),
    get: (k) => initial.get(k),
    set: (k, v) => initial.set(k, v),
    snapshot: () => Object.fromEntries(initial),
  };
}

export function fileCheckpoint(path) {
  let data = {};
  if (existsSync(path)) {
    try {
      data = JSON.parse(readFileSync(path, 'utf8'));
    } catch {
      data = {};
    }
  }
  const flush = () => {
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, JSON.stringify(data, null, 2));
  };
  return {
    kind: 'file',
    has: (k) => Object.prototype.hasOwnProperty.call(data, k),
    get: (k) => data[k],
    set: (k, v) => {
      data[k] = v;
      flush();
    },
    snapshot: () => ({ ...data }),
  };
}

/* ─────────────────────────── primitives ─────────────────────────── */

class Semaphore {
  constructor(limit) {
    this.limit = Math.max(1, limit);
    this.active = 0;
    this.queue = [];
  }
  acquire() {
    if (this.active < this.limit) {
      this.active++;
      return Promise.resolve();
    }
    return new Promise((resolve) => this.queue.push(resolve));
  }
  release() {
    this.active--;
    const next = this.queue.shift();
    if (next) {
      this.active++;
      next();
    }
  }
  async run(fn) {
    await this.acquire();
    try {
      return await fn();
    } finally {
      this.release();
    }
  }
}

function withTimeout(promise, ms, signal) {
  if (!ms || !Number.isFinite(ms)) return promise;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new FlowError(`step timed out after ${ms}ms`)), ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(new FlowError('aborted'));
    };
    signal?.addEventListener('abort', onAbort, { once: true });
    promise.then(
      (value) => {
        clearTimeout(timer);
        signal?.removeEventListener('abort', onAbort);
        resolve(value);
      },
      (err) => {
        clearTimeout(timer);
        signal?.removeEventListener('abort', onAbort);
        reject(err);
      },
    );
  });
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

function truncate(text, n) {
  if (typeof text !== 'string') return text;
  return text.length > n ? `${text.slice(0, n)}…` : text;
}
