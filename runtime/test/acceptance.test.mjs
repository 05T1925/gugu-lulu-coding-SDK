import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, writeFileSync, unlinkSync, rmdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { runAcceptance } from '../src/index.mjs';

const root = process.cwd();
function context(commands, overrides = {}) {
  return { schemaVersion: 1, projectRoot: root, unknown: [], taskContract: {
    schemaVersion: 1, goal: '验证计数', scope: ['src'], humanApprovals: [], forbiddenOperations: [],
    acceptanceCommands: commands, ...overrides,
  } };
}
const ok = 'node --version';
const bad = 'node --not-a-real-option';
const check = command => ({ command, kind: 'check' });
const states = batch => batch.steps.map(s => s.status);

test('refuses a discovered command, different root, changed list and incomplete approvals before starting', () => {
  const plan = context([ok, bad]);
  const checks = [check(ok), check(bad)];
  for (const opts of [{}, { root, checks: checks.slice(0, 1) }, { root: tmpdir(), checks },
    { root, checks: checks.slice().reverse() }, { root, checks: [check(ok), { command: bad, kind: 'typo' }] }]) {
    const batch = runAcceptance(plan, opts);
    assert.deepEqual(states(batch), ['not_run', 'not_run']);
    assert.equal(batch.verification, 'unknown');
  }
  const pending = context([ok], { humanApprovals: ['人工核准'] });
  assert.deepEqual(states(runAcceptance(pending, { root, checks: [check(ok)] })), ['not_run']);
  assert.deepEqual(states(runAcceptance(context([ok], { scope: [] }), { root, checks: [check(ok)] })), ['not_run']);
  assert.equal(runAcceptance(context([]), {}).verification, 'unknown');
});

test('a late mismatch, prohibition or pending approval cannot dispatch even the first item', t => {
  const cwd = mkdtempSync(join(tmpdir(), 'review-'));
  const marker = join(cwd, 'started');
  t.after(() => {
    try { unlinkSync(marker); } catch (error) { if (error.code !== 'ENOENT') throw error; }
    unlinkSync(join(cwd, 'mark.cjs'));
    rmdirSync(cwd);
  });
  writeFileSync(join(cwd, 'mark.cjs'), "require('node:fs').writeFileSync('started', 'started');");
  const first = 'node mark.cjs';
  for (const [patch, second] of [[{}, bad], [{ humanApprovals: ['wait'] }, ok],
    [{ forbiddenOperations: [ok] }, ok], [{ unknown: ['humanApprovals'] }, ok]]) {
    const request = { ...context([first, ok], patch), projectRoot: cwd };
    const batch = runAcceptance(request, { root: cwd, checks: [check(first), check(second)] });
    assert.deepEqual(states(batch), ['not_run', 'not_run']);
    assert.equal(existsSync(marker), false);
  }
});

test('failed first stops by default; continuing does not hide the failure', () => {
  const commands = [bad, ok];
  const opts = { root, checks: commands.map(check) };
  const stopped = runAcceptance(context(commands), opts);
  assert.deepEqual(states(stopped), ['failed', 'not_run']);
  assert.equal(stopped.steps[1].exitCode, null);
  const both = runAcceptance(context(commands), { ...opts, continueOnFailure: true });
  assert.deepEqual(states(both), ['failed', 'passed']);
  assert.equal(both.verification, 'failed');
});

test('a successful check has no test counts; only an explicitly optional item may be waived', () => {
  const skip = { command: bad, kind: 'skip-optional' };
  const batch = runAcceptance(context([ok, bad]), { root, checks: [check(ok), skip] });
  assert.deepEqual(states(batch), ['passed', 'skipped']);
  assert.equal(batch.verification, 'verified');
  assert.equal(batch.steps[0].tests, null);
  assert.equal(batch.tests.collected, 0);
  assert.notEqual(runAcceptance(context([bad]), { root, checks: [skip] }).verification, 'verified');
});

test('missing executable and unreadable test counters are unknown, not zero-exit passes', () => {
  for (const command of [ok, 'missing-acceptance-binary-314159']) {
    const batch = runAcceptance(context([command]), { root, checks: [{ command, kind: 'tap' }] });
    assert.deepEqual(states(batch), ['unknown']);
    assert.equal(batch.steps[0].exitCode, command === ok ? 0 : null);
    assert.equal(batch.verification, 'unknown');
  }
});

test('all skipped is not verified even when the runner exits zero', t => {
  const cwd = mkdtempSync(join(tmpdir(), 'only-skips-'));
  t.after(() => { unlinkSync(join(cwd, 'skip.mjs')); rmdirSync(cwd); });
  const command = 'node --test --test-reporter=tap skip.mjs';
  writeFileSync(join(cwd, 'skip.mjs'), "import test from 'node:test'; test.skip('later', () => {});\n");
  const result = runAcceptance({ ...context([command]), projectRoot: cwd }, {
    root: cwd, checks: [{ command, kind: 'tap' }],
  });
  assert.equal(result.verification, 'skipped');
  assert.deepEqual(states(result), ['skipped']);
  assert.deepEqual(result.tests, { collected: 1, passed: 0, skipped: 1, failed: 0 });
});
