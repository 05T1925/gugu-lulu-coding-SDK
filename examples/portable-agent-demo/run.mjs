import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { basename, dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  EventLog, createRunResult, finalizeRunResult, phase, runFlow, script,
} from '../../runtime/src/index.mjs';

const exampleRoot = fileURLToPath(new URL('.', import.meta.url));
const args = process.argv.slice(2);
const outputIndex = args.indexOf('--output');
const outputPath = outputIndex >= 0
  ? resolve(args[outputIndex + 1])
  : fileURLToPath(new URL('./run-result.json', import.meta.url));
const eventsPath = resolve(dirname(outputPath), `${basename(outputPath, '.json')}.events.json`);
const command = 'node --test --test-reporter=tap test/greeting.test.mjs';
const runId = `demo-${process.pid}`;
const events = new EventLog(runId);

function tapCount(output, names) {
  for (const name of names) {
    const match = output.match(new RegExp(`^# ${name} (\\d+)$`, 'm'));
    if (match) return Number(match[1]);
  }
  throw new Error(`node:test TAP 输出缺少 ${names.join('/')} 计数`);
}

let execution;
await runFlow(async () => {
  phase('execute');
  execution = await script('run-example-tests', async () => spawnSync(
    process.execPath,
    ['--test', '--test-reporter=tap', 'test/greeting.test.mjs'],
    { cwd: exampleRoot, encoding: 'utf8', env: { ...process.env, NO_COLOR: '1' } },
  ));
  phase('verify');
}, { onEvent: (type, payload) => events.append(type, payload) });

const output = `${execution.stdout}\n${execution.stderr}`;
const exitCode = execution.status ?? 1;
const tests = {
  collected: tapCount(output, ['tests']),
  passed: tapCount(output, ['pass']),
  skipped: tapCount(output, ['skipped', 'skip']),
  failed: tapCount(output, ['fail']),
};
events.append('command_finished', { command, exitCode });
events.append('tests_collected', tests);

const verified = exitCode === 0 && tests.failed === 0;
const verification = {
  status: verified ? 'verified' : 'failed',
  evidence: [
    { locator: 'test/greeting.test.mjs', note: 'node:test 用例来源' },
    { locator: basename(eventsPath), note: 'loom 结构化事件与命令结果' },
  ],
};
events.append('verification_finished', { status: verification.status });
const result = finalizeRunResult(
  createRunResult({ runId, task: { id: 'fictional-greeting', title: '验证虚构的问候函数' } }),
  {
    commands: [{ command, exitCode }],
    tests,
    artifacts: [
      { path: 'src/greeting.mjs', note: '虚构示例实现' },
      { path: 'test/greeting.test.mjs', note: '虚构示例测试' },
      { path: basename(eventsPath), note: '结构化事件' },
    ],
    verification,
    limitations: [
      '1 个 skipped 用例需要人工确认是否补齐',
      '未调用真实模型或外部服务，未验证网络、权限和生产环境',
    ],
  },
);
mkdirSync(dirname(outputPath), { recursive: true });
writeFileSync(eventsPath, `${JSON.stringify(events.toJSON(), null, 2)}\n`);
writeFileSync(outputPath, `${JSON.stringify(result, null, 2)}\n`);
console.log(JSON.stringify(result, null, 2));
