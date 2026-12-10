import { test } from 'node:test';
import assert from 'node:assert/strict';
import { RUN_RESULT_SCHEMA_VERSION, createRunResult, finalizeRunResult } from '../src/core/run-result.mjs';

const base = () => createRunResult({ runId: 'run-1', task: { id: 'demo', title: '虚构任务' } });
const tests = { collected: 3, passed: 2, skipped: 1, failed: 0 };

test('createRunResult starts with a versioned, explicitly unknown verification', () => {
  const result = base();
  assert.equal(result.schemaVersion, RUN_RESULT_SCHEMA_VERSION);
  assert.equal(result.status, 'partial');
  assert.equal(result.verification.status, 'unknown');
  assert.deepEqual(result.tests, { collected: 0, passed: 0, skipped: 0, failed: 0 });
});

test('finalizeRunResult marks verified work success without counting skipped as passed', () => {
  const result = finalizeRunResult(base(), {
    commands: [{ command: 'node --test demo.test.mjs', exitCode: 0 }],
    tests,
    artifacts: [{ path: 'events.json' }],
    verification: { status: 'verified', evidence: [{ locator: 'events.json' }] },
    limitations: ['未验证外部服务'],
  });
  assert.equal(result.status, 'success');
  assert.equal(result.tests.skipped, 1);
  assert.equal(result.tests.passed, 2);
});

test('finalizeRunResult never turns failed commands or tests into success', () => {
  for (const override of [
    { commands: [{ command: 'false', exitCode: 1 }] },
    { tests: { collected: 1, passed: 0, skipped: 0, failed: 1 } },
    { verification: { status: 'failed', evidence: [] } },
  ]) {
    const result = finalizeRunResult(base(), {
      commands: [{ command: 'true', exitCode: 0 }], tests,
      verification: { status: 'verified', evidence: [{ locator: 'events.json' }] },
      ...override,
    });
    assert.equal(result.status, 'failed');
  }
});

test('finalizeRunResult keeps skipped or unknown verification partial', () => {
  for (const status of ['skipped', 'unknown']) {
    const result = finalizeRunResult(base(), {
      commands: [{ command: 'true', exitCode: 0 }], tests,
      verification: { status, evidence: [] }, limitations: ['需要人工确认'],
    });
    assert.equal(result.status, 'partial');
  }
});
