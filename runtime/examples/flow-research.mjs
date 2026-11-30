/**
 * Deep-research flow — runs offline with a deterministic fake model.
 *
 *   node examples/flow-research.mjs
 *
 * To use a real model, replace `runner` with makeAgentRunner(openaiProvider(...))
 * and `search`/`read` with your own search API + fetcher.
 */
import { deepResearch, FINDINGS_SCHEMA, VERDICT_SCHEMA, REPORT_SCHEMA, CRITIQUE_SCHEMA } from '../src/index.mjs';

// ── fake model: returns schema-shaped objects ────────────────────────────────
async function runner({ prompt, schema }) {
  if (schema === FINDINGS_SCHEMA) {
    const angle = prompt.match(/Your angle \(([^)]+)\)/)?.[1] ?? 'angle';
    return {
      findings: [
        {
          claim: `${angle}: stateless executors recover fast because state lives in the log`,
          evidence: 'run_event table with (run_id, seq); lease expiry triggers re-dispatch',
          source_url: 'https://example.com/event-sourcing',
          confidence: 'A',
          relevance_to_us: 'adopt the log-first design',
        },
      ],
      follow_ups: ['How do you bound log growth?'],
    };
  }
  if (schema === VERDICT_SCHEMA) return { verified: true, correction: '' };
  if (schema === REPORT_SCHEMA) {
    return {
      executive_summary: 'Event-sourced runs + stateless executors give cheap recovery and replayable UX.',
      per_question: [
        {
          key: 'architecture',
          summary: 'Persist facts, derive state.',
          key_findings: [
            { claim: 'State lives in an append-only log', source_url: 'https://example.com/event-sourcing', confidence: 'A' },
          ],
        },
      ],
      implications: ['Model runs as logs, not function calls', 'Expose a cursor for resumable streams'],
      contradictions: ['A single global log becomes a write hotspot'],
      open_questions: ['Compaction strategy for long runs'],
      bibliography: [{ title: 'Event sourcing basics', url: 'https://example.com/event-sourcing', grade: 'A' }],
    };
  }
  if (schema === CRITIQUE_SCHEMA) return { limitations: ['Only one source read per angle'] };
  return 'unexpected';
}

// ── fake search + read ──────────────────────────────────────────────────────
const search = async ({ query, limit }) =>
  Array.from({ length: Math.min(limit, 3) }, (_, i) => ({
    url: `https://example.com/${encodeURIComponent(query)}/${i}`,
    title: `Result ${i} for ${query}`,
    type: 'engineering blog',
    year: '2025',
  }));

const read = async ({ url }) => `Article at ${url}. It describes an append-only event log, lease-based recovery, and SSE replay by sequence number.`;

const result = await deepResearch({
  brief: 'Design a portable agent runtime that survives restarts and streams progress.',
  angles: [
    { key: 'architecture', question: 'How should runs be persisted and resumed?', hint: 'event sourcing, leases' },
    { key: 'transport', question: 'How do clients resume a stream?', hint: 'SSE cursor, afterSeq' },
  ],
  runner,
  search,
  read,
  depth: 1,
  reportPath: 'examples/out/research-report.md',
  onEvent: (type, payload) => {
    if (type === 'phase') console.log(`▶ phase: ${payload.phase}`);
    if (type === 'log') console.log(`  · ${payload.message}`);
  },
});

console.log('\n── stats ──────────────────────────────');
console.log(result.stats);
console.log(`\nReport written to: ${result.reportPath}\n`);
console.log(result.markdown.slice(0, 600));
