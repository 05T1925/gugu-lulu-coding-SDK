/**
 * Event log — append-only, monotonic per-stream sequence.
 *
 * Why: every consumer (SSE client, UI, metrics, trajectory) needs to resume
 * from "where I left off" without re-running work. The (streamId, seq) pair is
 * the cursor. This is the single most reusable idea in the whole kit: a run is
 * not a function call, it is a replayable log.
 */

let __streamCounter = 0;

export class EventLog {
  /** @param {string} [streamId] */
  constructor(streamId = `stream-${++__streamCounter}`) {
    this.streamId = streamId;
    this._seq = 0;
    this._events = [];
    this._subs = new Set();
  }

  /** Append one event. Returns the stored record (with seq + ts). */
  append(type, payload = {}) {
    if (typeof type !== 'string' || !type) throw new TypeError('event type must be a non-empty string');
    const event = { seq: ++this._seq, type, payload, ts: Date.now() };
    this._events.push(event);
    for (const sub of this._subs) {
      try {
        sub(event);
      } catch (err) {
        // A broken subscriber must never break the log.
        if (typeof this.onSubscriberError === 'function') this.onSubscriberError(err, event);
      }
    }
    return event;
  }

  /** All events with seq > afterSeq. */
  since(afterSeq = 0) {
    if (afterSeq >= this._seq) return [];
    // Events are appended in order, so binary search is valid.
    let lo = 0;
    let hi = this._events.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (this._events[mid].seq <= afterSeq) lo = mid + 1;
      else hi = mid;
    }
    return this._events.slice(lo);
  }

  /**
   * Subscribe to future events, replaying everything after `afterSeq` first.
   * Returns an unsubscribe function. Replay is synchronous and ordered; live
   * delivery is synchronous too, which makes tests deterministic.
   */
  subscribe(fn, { afterSeq = 0 } = {}) {
    for (const event of this.since(afterSeq)) fn(event);
    this._subs.add(fn);
    return () => this._subs.delete(fn);
  }

  /** Async iterator that yields events after `afterSeq` forever until aborted. */
  async *iterate({ afterSeq = 0, signal } = {}) {
    const queue = [];
    let wake = null;
    const push = (event) => {
      queue.push(event);
      if (wake) {
        const w = wake;
        wake = null;
        w();
      }
    };
    const unsub = this.subscribe(push, { afterSeq });
    try {
      while (true) {
        if (signal?.aborted) return;
        if (queue.length === 0) {
          await new Promise((resolve) => {
            wake = resolve;
            signal?.addEventListener('abort', resolve, { once: true });
          });
          continue;
        }
        yield queue.shift();
      }
    } finally {
      unsub();
    }
  }

  get lastSeq() {
    return this._seq;
  }

  get size() {
    return this._events.length;
  }

  toJSON() {
    return { streamId: this.streamId, seq: this._seq, events: this._events };
  }

  static fromJSON(snapshot) {
    const log = new EventLog(snapshot.streamId);
    log._seq = snapshot.seq ?? 0;
    log._events = Array.isArray(snapshot.events) ? snapshot.events.slice() : [];
    return log;
  }
}

/** Frame an event for Server-Sent Events. */
export function toSseFrame(event) {
  const data = JSON.stringify({ type: event.type, payload: event.payload, ts: event.ts });
  return `id: ${event.seq}\nevent: ${event.type}\ndata: ${data}\n\n`;
}

/**
 * Minimal SSE parser for provider responses (OpenAI-compatible `data: {...}`).
 * Yields decoded JSON objects, ignoring `[DONE]`.
 */
export async function* parseSseStream(body) {
  const decoder = new TextDecoder();
  let buffer = '';
  for await (const chunk of body) {
    buffer += decoder.decode(chunk, { stream: true });
    let idx;
    while ((idx = buffer.indexOf('\n\n')) !== -1) {
      const raw = buffer.slice(0, idx);
      buffer = buffer.slice(idx + 2);
      const dataLines = raw
        .split('\n')
        .filter((line) => line.startsWith('data:'))
        .map((line) => line.slice(5).trim());
      if (!dataLines.length) continue;
      const data = dataLines.join('\n');
      if (data === '[DONE]') return;
      try {
        yield JSON.parse(data);
      } catch {
        // Ignore keep-alive or malformed frames.
      }
    }
  }
}
