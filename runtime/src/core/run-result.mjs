/**
 * Portable run-result contract (schemaVersion=1).
 *
 * loom records execution facts; wskill is the trust boundary that validates the
 * resulting JSON. This builder deliberately does not claim semantic correctness.
 */

export const RUN_RESULT_SCHEMA_VERSION = 1;

export function createRunResult({ runId, task } = {}) {
  if (typeof runId !== 'string' || !runId.trim()) throw new TypeError('runId must be a non-empty string');
  if (!task || typeof task.id !== 'string' || !task.id.trim() || typeof task.title !== 'string' || !task.title.trim()) {
    throw new TypeError('task.id and task.title must be non-empty strings');
  }
  return {
    schemaVersion: RUN_RESULT_SCHEMA_VERSION,
    runId,
    task: { id: task.id, title: task.title },
    status: 'partial',
    commands: [],
    tests: { collected: 0, passed: 0, skipped: 0, failed: 0 },
    artifacts: [],
    verification: { status: 'unknown', evidence: [] },
    limitations: [],
  };
}

export function finalizeRunResult(result, {
  commands = [],
  tests = { collected: 0, passed: 0, skipped: 0, failed: 0 },
  artifacts = [],
  verification = { status: 'unknown', evidence: [] },
  limitations = [],
} = {}) {
  const failed = commands.some((item) => item.exitCode !== 0)
    || tests.failed > 0
    || verification.status === 'failed';
  return {
    ...result,
    status: failed ? 'failed' : verification.status === 'verified' ? 'success' : 'partial',
    commands,
    tests,
    artifacts,
    verification,
    limitations,
  };
}
