import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, resolve } from 'node:path';
import { EventLog, createRunResult, finalizeRunResult, phase, runFlow, script } from '../../runtime/src/index.mjs';

const args = process.argv.slice(2);
function option(name) {
  const index = args.indexOf(name);
  if (index < 0 || !args[index + 1]) throw new Error(`${name} 是必填参数`);
  return resolve(args[index + 1]);
}
const contextPath = option('--context');
const outputPath = option('--output');
const context = JSON.parse(readFileSync(contextPath, 'utf8'));
const command = context.taskContract.acceptanceCommands[0];
if (!command) throw new Error('任务契约没有验收命令；保持 unknown，不自动猜测试命令');
const projectRoot = context.projectRoot;
const runId = `context-${process.pid}`;
const events = new EventLog(runId);
const eventsPath = resolve(dirname(outputPath), `${basename(outputPath, '.json')}.events.json`);

let execution;
await runFlow(async () => {
  phase('execute-reviewed-contract');
  execution = await script('acceptance-command', async () => spawnSync(command, {
    cwd: projectRoot, shell: true, encoding: 'utf8', env: { ...process.env, NO_COLOR: '1' },
  }));
  phase('collect-result');
}, { onEvent: (type, payload) => events.append(type, payload) });

const output = `${execution.stdout}\n${execution.stderr}`;
const exitCode = execution.status ?? 1;
function tap(names) {
  for (const name of names) {
    const match = output.match(new RegExp(`^# ${name} (\\d+)$`, 'm'));
    if (match) return Number(match[1]);
  }
  return null;
}
let tests;
if (output.includes('TAP version')) {
  tests = {
    collected: tap(['tests']), passed: tap(['pass']),
    skipped: tap(['skipped', 'skip']), failed: tap(['fail']),
  };
} else {
  const collected = Number(output.match(/Ran (\d+) tests?/)?.[1] ?? 0);
  const skipped = Number(output.match(/skipped=(\d+)/)?.[1] ?? 0);
  const failures = Number(output.match(/failures=(\d+)/)?.[1] ?? 0);
  const errors = Number(output.match(/errors=(\d+)/)?.[1] ?? 0);
  const failed = failures + errors;
  tests = { collected, passed: collected - skipped - failed, skipped, failed };
}
if (tests.collected === 0) throw new Error('验收命令没有产生可识别的测试计数，不能声明 verified');
events.append('command_finished', { command, exitCode });
events.append('tests_collected', tests);
const verified = exitCode === 0 && tests.failed === 0;
const verification = {
  status: verified ? 'verified' : 'failed',
  evidence: [
    { locator: basename(contextPath), note: '项目上下文与人工任务契约' },
    { locator: basename(eventsPath), note: 'loom 事件与命令输出计数' },
  ],
};
events.append('verification_finished', { status: verification.status });
const limitations = [
  ...context.taskContract.humanApprovals,
  ...context.unknown.map((item) => `项目上下文未知：${item}`),
  '只执行已审查契约中的验收命令；未验证外部系统',
];
const language = context.inferred.languages[0] ?? 'unknown';
const result = finalizeRunResult(createRunResult({
  runId,
  task: { id: `context-${language}`, title: context.taskContract.goal },
}), {
  commands: [{ command, exitCode }], tests,
  artifacts: [
    { path: basename(contextPath), note: 'project-context v1' },
    { path: basename(eventsPath), note: '结构化事件' },
  ],
  verification, limitations,
});
writeFileSync(eventsPath, `${JSON.stringify(events.toJSON(), null, 2)}\n`);
writeFileSync(outputPath, `${JSON.stringify(result, null, 2)}\n`);
console.log(JSON.stringify(result, null, 2));
