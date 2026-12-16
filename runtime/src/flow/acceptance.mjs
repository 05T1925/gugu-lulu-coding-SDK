import { spawnSync } from 'node:child_process';
import { realpathSync } from 'node:fs';

const zero = () => ({ collected: 0, passed: 0, skipped: 0, failed: 0 });
const kinds = ['unittest', 'tap', 'check', 'skip-optional'];

// Recognize one complete suite, not an arbitrary number buried in a log.
function counters(kind, output) {
  if (kind === 'check') return null;
  if (kind === 'tap') {
    const count = name => {
      const matches = [...output.matchAll(new RegExp(`^# ${name} (\\d+)\\s*$`, 'gm'))];
      return matches.length === 1 ? Number(matches[0][1]) : NaN;
    };
    const tests = { collected: count('tests'), passed: count('pass'), skipped: count('skipped'), failed: count('fail') };
    if (Object.values(tests).every(Number.isSafeInteger) && count('cancelled') === 0 && count('todo') === 0 &&
        tests.collected === tests.passed + tests.failed + tests.skipped) return tests;
    return null;
  }
  const totals = [...output.matchAll(/^Ran (\d+) tests? in [^\n]+$/gm)];
  const final = output.trimEnd().split('\n').at(-1);
  if (totals.length !== 1 || !/^(OK|FAILED)( \((?:skipped|failures|errors)=\d+(?:, (?:skipped|failures|errors)=\d+)*\))?$/.test(final)) return null;
  const counts = Object.fromEntries([...final.matchAll(/(\w+)=(\d+)/g)].map(m => [m[1], Number(m[2])]));
  const collected = Number(totals[0][1]);
  const failed = (counts.failures ?? 0) + (counts.errors ?? 0);
  const skipped = counts.skipped ?? 0;
  if (!Number.isSafeInteger(collected) || failed + skipped > collected || final.startsWith('FAILED') !== (failed > 0)) return null;
  return { collected, passed: collected - failed - skipped, skipped, failed };
}

function checkScope(context, root, checks, policy) {
  const task = context.taskContract;
  if (context.schemaVersion !== 1 || task.schemaVersion !== 1 || typeof task.goal !== 'string' || !task.goal.trim() ||
      !Array.isArray(task.scope) || !task.scope.length || !task.scope.every(s => typeof s === 'string' && s.trim())) return 'missing_scope';
  if (!Array.isArray(task.humanApprovals) || task.humanApprovals.length || task.unknown?.includes('humanApprovals') ||
      context.declared?.taskContract?.humanApprovals?.length) return 'approval_pending';
  if (!Array.isArray(task.forbiddenOperations) || task.unknown?.includes('forbiddenOperations')) return 'unknown_constraints';
  if (!task.acceptanceCommands.length) return 'missing_commands';
  if (!root || !context.projectRoot || realpathSync(root) !== realpathSync(context.projectRoot)) return 'root_mismatch';
  if (typeof policy !== 'boolean' || !Array.isArray(checks) || checks.length !== task.acceptanceCommands.length) return 'not_authorized';
  for (const [i, command] of task.acceptanceCommands.entries()) {
    const check = checks[i];
    if (!check || check.command !== command || !kinds.includes(check.kind)) return 'not_authorized';
    // Deliberately not a shell grammar. Use a reviewed project entry point for complex commands.
    if (typeof command !== 'string' || !/^[\w./:@=,+-]+(?: [\w./:@=,+-]+)*$/u.test(command)) return 'unsupported_argv';
    if (task.forbiddenOperations.includes(command)) return 'forbidden_command';
  }
  return null;
}

/** The caller supplies a separate, ordered allow-list. Never derive it from discovery. */
export function runAcceptance(context, { root, checks, continueOnFailure = false } = {}) {
  const planned = context?.taskContract?.acceptanceCommands;
  if (!Array.isArray(planned)) throw new TypeError('acceptanceCommands must be a list');
  let stop = checkScope(context, root, checks, continueOnFailure);
  const tests = zero();
  const steps = planned.map((command, index) => {
    const kind = checks?.[index]?.kind;
    const item = { index, command, kind: kind ?? null, exitCode: null, tests: null };
    if (stop) return { ...item, status: 'not_run', reason: stop };
    if (kind === 'skip-optional') return { ...item, status: 'skipped', reason: 'waived' };
    const [exe, ...argv] = command.split(' ');
    // A nested node:test suite otherwise returns 0 without starting a single test.
    const env = { ...process.env };
    delete env.NODE_TEST_CONTEXT;
    const run = spawnSync(exe, argv, { cwd: root, env, shell: false, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
    item.exitCode = run.status;
    const counts = !run.error && counters(kind, `${run.stdout}\n${run.stderr}`);
    if (counts) {
      item.tests = counts;
      for (const key of Object.keys(tests)) tests[key] += counts[key];
    }
    let status = 'passed', reason = kind === 'check' ? 'exit_only' : 'tests_passed';
    if (run.error || run.status === null) {
      status = 'unknown'; reason = run.error?.code ?? run.signal ?? 'no_exit';
    } else if (run.status !== 0 || counts?.failed) {
      status = 'failed'; reason = counts?.failed ? 'test_failure' : 'nonzero_exit';
    } else if (kind !== 'check' && !counts?.collected) {
      status = 'unknown'; reason = 'no_reliable_counts';
    } else if (counts && !counts.passed) {
      status = 'skipped'; reason = 'all_skipped';
    }
    if (status !== 'passed' && !continueOnFailure) stop = 'prior_incomplete';
    return { ...item, status, reason };
  });
  const required = steps.filter(s => s.reason !== 'waived');
  const verification = steps.some(s => s.status === 'failed') ? 'failed'
    : required.length && required.every(s => s.status === 'passed') ? 'verified'
      : required.length && required.every(s => s.status === 'skipped') ? 'skipped' : 'unknown';
  return { steps, tests, verification, reason: steps.length ? null : 'missing_commands' };
}
