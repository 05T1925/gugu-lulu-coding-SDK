import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, existsSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import {
  deepResearch,
  renderMarkdown,
  FINDINGS_SCHEMA,
  VERDICT_SCHEMA,
  REPORT_SCHEMA,
  CRITIQUE_SCHEMA,
} from '../src/research/deep-research.mjs';

/** A deterministic stand-in for an LLM that returns schema-shaped objects. */
function fakeRunner(calls) {
  return async ({ prompt, schema }) => {
    calls.push(prompt);
    if (schema === FINDINGS_SCHEMA) {
      return {
        findings: [
          { claim: 'Claim A holds at scale', evidence: 'bench table 3', source_url: 'https://ex.com/a', confidence: 'A', relevance_to_us: 'adopt' },
          { claim: 'Claim B is overstated', evidence: 'single run', source_url: 'https://ex.com/b', confidence: 'C', relevance_to_us: 'avoid' },
        ],
        follow_ups: ['What about edge cases?'],
      };
    }
    if (schema === VERDICT_SCHEMA) return { verified: true, correction: '' };
    if (schema === REPORT_SCHEMA) {
      return {
        executive_summary: 'Net conclusion from verified findings.',
        per_question: [{ key: 'alpha', summary: 'Alpha summary', key_findings: [{ claim: 'Claim A holds', source_url: 'https://ex.com/a', confidence: 'A' }] }],
        implications: ['Adopt A'],
        contradictions: ['B contradicts the prior'],
        open_questions: ['Edge cases'],
        bibliography: [{ title: 'Source A', url: 'https://ex.com/a', grade: 'A' }],
      };
    }
    if (schema === CRITIQUE_SCHEMA) return { limitations: ['Only two sources read'] };
    return 'unexpected';
  };
}

const fakeSearch = async ({ query, limit }) =>
  Array.from({ length: Math.min(limit, 2) }, (_, i) => ({
    url: `https://ex.com/${encodeURIComponent(query)}/${i}`,
    title: `Source ${i} for ${query}`,
    type: 'paper',
    year: '2025',
  }));

const fakeRead = async ({ url }) => `Full text of ${url}. It reports benchmark numbers and a control group.`;

test('deepResearch produces a cited markdown report', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'loom-research-'));
  const reportPath = join(dir, 'report.md');
  const calls = [];
  const result = await deepResearch({
    brief: 'Evaluate whether pattern X is production-ready.',
    angles: [{ key: 'alpha', question: 'What is the state of the art for X?', hint: 'benchmarks' }],
    runner: fakeRunner(calls),
    search: fakeSearch,
    read: fakeRead,
    depth: 1,
    reportPath,
  });

  assert.ok(existsSync(reportPath), 'report file must be written');
  const md = readFileSync(reportPath, 'utf8');
  assert.match(md, /# Research Report/);
  assert.match(md, /Executive Summary/);
  assert.match(md, /Net conclusion from verified findings/);
  assert.match(md, /Actionable Implications/);
  assert.match(md, /Limitations/);
  assert.match(md, /Only two sources read/);
  assert.match(md, /\[source\]\(https:\/\/ex\.com\/a\)/);

  assert.ok(result.stats.agents >= 5, 'search/read/verify/synthesize/critique agents should run');
  assert.ok(result.stats.sources >= 2);
  assert.ok(result.stats.findings >= 2);
  assert.ok(result.stats.survived >= 2);
});

test('deepResearch fans out across angles and balances findings', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'loom-research-'));
  const result = await deepResearch({
    brief: 'brief',
    angles: [
      { key: 'a', question: 'qa' },
      { key: 'b', question: 'qb' },
      { key: 'c', question: 'qc' },
    ],
    runner: fakeRunner([]),
    search: fakeSearch,
    read: fakeRead,
    depth: 0,
    concurrency: 3,
    reportPath: join(dir, 'r.md'),
  });
  // 3 angles × 2 findings, deduped by claim text → 2 unique claims.
  assert.equal(result.stats.findings, 2);
  assert.ok(result.report.executive_summary);
});

test('deepResearch with no search results degrades gracefully', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'loom-research-'));
  const result = await deepResearch({
    brief: 'brief',
    angles: [{ key: 'x', question: 'q' }],
    runner: fakeRunner([]),
    search: async () => [],
    read: async () => '',
    depth: 0,
    reportPath: join(dir, 'r.md'),
  });
  assert.equal(result.stats.sources, 0);
  assert.equal(result.stats.findings, 0);
  assert.ok(result.markdown.includes('Executive Summary'));
});

test('deepResearch validates required inputs', async () => {
  await assert.rejects(() => deepResearch({ angles: [] }), /brief/);
  await assert.rejects(() => deepResearch({ brief: 'b', angles: [] }), /angle/);
  await assert.rejects(() => deepResearch({ brief: 'b', angles: [{ key: 'a', question: 'q' }] }), /runner/);
  await assert.rejects(() => deepResearch({ brief: 'b', angles: [{ key: 'a', question: 'q' }], runner: async () => ({}) }), /search/);
});

test('renderMarkdown handles an empty report', () => {
  const md = renderMarkdown({}, {});
  assert.match(md, /# Research Report/);
  assert.doesNotMatch(md, /## Sources/);
});
