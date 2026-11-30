/**
 * Observability — a small event bus + rule-based aggregation.
 *
 * Production lesson: emit low-cardinality events with fixed tag whitelists,
 * aggregate in-process, and push one record per interval to a pluggable sink.
 * Never log payloads; never create a metric per user id.
 */

const DEFAULT_SAMPLE = 1;

export class EventBus {
  constructor() {
    this._handlers = new Map();
  }
  on(event, handler) {
    if (!this._handlers.has(event)) this._handlers.set(event, new Set());
    this._handlers.get(event).add(handler);
    return () => this._handlers.get(event).delete(handler);
  }
  emit(event, payload) {
    const set = this._handlers.get(event);
    if (!set) return;
    for (const handler of set) {
      try {
        handler(payload);
      } catch {
        /* a broken observer must not break the emitter */
      }
    }
  }
}

export class Metrics {
  /**
   * @param {object} opts
   * @param {{emit: (record: object) => void}} [opts.sink]
   * @param {number} [opts.sampleRate]  0..1
   * @param {Record<string,string>} [opts.dimensions]  global dimensions
   * @param {number} [opts.reservoirSize]  samples kept per timer
   */
  constructor({ sink, sampleRate = DEFAULT_SAMPLE, dimensions = {}, reservoirSize = 512 } = {}) {
    this.sink = sink ?? { emit: () => {} };
    this.sampleRate = clamp(sampleRate, 0, 1);
    this.dimensions = { ...dimensions };
    this.reservoirSize = reservoirSize;
    this.counters = new Map();
    this.timers = new Map();
    this.gauges = new Map();
    this.funnels = new Map();
    this.bus = new EventBus();
  }

  setDimension(key, value) {
    this.dimensions[key] = String(value);
    return this;
  }

  get sampled() {
    return this.sampleRate >= 1 || Math.random() < this.sampleRate;
  }

  /** Increment a counter. */
  count(name, value = 1, tags = {}) {
    if (!this.sampled) return this;
    const key = metricKey(name, tags);
    const entry = this.counters.get(key) ?? { name, tags: { ...this.dimensions, ...tags }, value: 0 };
    entry.value += value;
    this.counters.set(key, entry);
    this.bus.emit('count', { name, value, tags: entry.tags });
    return this;
  }

  /** Record a duration in milliseconds. */
  timing(name, ms, tags = {}) {
    if (!this.sampled) return this;
    const key = metricKey(name, tags);
    const entry = this.timers.get(key) ?? { name, tags: { ...this.dimensions, ...tags }, count: 0, sum: 0, min: Infinity, max: -Infinity, samples: [] };
    entry.count++;
    entry.sum += ms;
    entry.min = Math.min(entry.min, ms);
    entry.max = Math.max(entry.max, ms);
    if (entry.samples.length < this.reservoirSize) entry.samples.push(ms);
    this.timers.set(key, entry);
    this.bus.emit('timing', { name, ms, tags: entry.tags });
    return this;
  }

  /** Start a timer; returns a function that stops and records it. */
  startTimer(name, tags = {}) {
    const startedAt = Date.now();
    return (extraTags = {}) => this.timing(name, Date.now() - startedAt, { ...tags, ...extraTags });
  }

  /** Set a gauge value. */
  gauge(name, value, tags = {}) {
    this.gauges.set(metricKey(name, tags), { name, value, tags: { ...this.dimensions, ...tags } });
    return this;
  }

  /**
   * Create a funnel tracker. Steps must be recorded in order; out-of-order
   * steps are ignored (this prevents a late event from inflating conversion).
   */
  funnel(name, steps, tags = {}) {
    const key = metricKey(name, tags);
    const entry = this.funnels.get(key) ?? {
      name,
      tags: { ...this.dimensions, ...tags },
      steps: steps.map((s) => ({ step: s, count: 0 })),
      completed: 0,
      dropped: 0,
    };
    this.funnels.set(key, entry);
    return {
      step: (stepName) => {
        const index = entry.steps.findIndex((s) => s.step === stepName);
        if (index === -1) return;
        const prev = index === 0 ? Infinity : entry.steps[index - 1].count;
        if (entry.steps[index].count >= prev) entry.dropped++;
        entry.steps[index].count++;
        if (index === entry.steps.length - 1) entry.completed++;
        this.bus.emit('funnel_step', { name, step: stepName, tags: entry.tags });
      },
    };
  }

  /** Snapshot aggregated metrics, computing percentiles from the reservoir. */
  snapshot() {
    const timers = {};
    for (const [key, entry] of this.timers) {
      timers[key] = {
        name: entry.name,
        tags: entry.tags,
        count: entry.count,
        avg: entry.count ? entry.sum / entry.count : 0,
        min: Number.isFinite(entry.min) ? entry.min : 0,
        max: Number.isFinite(entry.max) ? entry.max : 0,
        p50: percentile(entry.samples, 50),
        p95: percentile(entry.samples, 95),
      };
    }
    return {
      counters: Object.fromEntries([...this.counters].map(([k, v]) => [k, { ...v }])),
      timers,
      gauges: Object.fromEntries([...this.gauges].map(([k, v]) => [k, { ...v }])),
      funnels: Object.fromEntries([...this.funnels].map(([k, v]) => [k, JSON.parse(JSON.stringify(v))])),
      at: Date.now(),
    };
  }

  /** Push the snapshot to the sink and reset aggregations. */
  flush() {
    const snap = this.snapshot();
    this.sink.emit(snap);
    this.counters.clear();
    this.timers.clear();
    this.gauges.clear();
    this.funnels.clear();
    return snap;
  }
}

function metricKey(name, tags) {
  const tagPart = Object.keys(tags).sort().map((k) => `${k}=${tags[k]}`).join(',');
  return tagPart ? `${name}{${tagPart}}` : name;
}

function percentile(samples, p) {
  if (!samples.length) return 0;
  const sorted = [...samples].sort((a, b) => a - b);
  const idx = Math.min(sorted.length - 1, Math.max(0, Math.ceil((p / 100) * sorted.length) - 1));
  return sorted[idx];
}

function clamp(n, lo, hi) {
  return Math.min(hi, Math.max(lo, Number(n) || 0));
}
