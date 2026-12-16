import { createHash, randomUUID } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, relative, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { createRunResult, EventLog, finalizeRunResult, runAcceptance, runFlow, script } from '../../runtime/src/index.mjs';

async function main() {
  const kinds = ['unittest', 'tap', 'check', 'skip-optional'];
  const { values, tokens } = parseArgs({ tokens: true, options: {
    context: { type: 'string' }, root: { type: 'string' }, output: { type: 'string' },
    'continue-on-failure': { type: 'boolean' },
    ...Object.fromEntries(kinds.map(k => [k, { type: 'string', multiple: true }])),
  } });
  if (!values.context || !values.output) throw new Error('需要 --context 和 --output');
  const context = JSON.parse(readFileSync(values.context, 'utf8'));
  const output = resolve(values.output);
  const eventsPath = resolve(dirname(output), `${basename(output, '.json')}.events.json`);
  if (existsSync(output) || existsSync(eventsPath)) throw new Error('结果路径已占用；每次运行请用新路径');
  const checks = tokens.filter(t => t.kind === 'option' && kinds.includes(t.name))
    .map(t => ({ kind: t.name, command: t.value }));
  const runId = randomUUID();
  const events = new EventLog(runId);
  const batch = await runFlow(() => script('acceptance', () => runAcceptance(context, {
    root: values.root, checks, continueOnFailure: values['continue-on-failure'],
  })), { onEvent: (type, data) => events.append(type, data) });
  const commands = [];
  const limitations = (context.unknown ?? []).map(key => `上下文未知：${key}`);
  const evidence = [{ locator: relative(dirname(output), resolve(values.context)), note: '任务契约' }];
  for (const step of batch.steps) {
    const event = events.append('acceptance_step', step);
    const detail = `#${step.index + 1} ${step.status} (${step.reason}) ${step.command}`;
    if (Number.isInteger(step.exitCode)) {
      commands.push({ command: step.command, exitCode: step.exitCode });
      evidence.push({ locator: `${basename(eventsPath)}#${event.seq}`, note: detail });
    }
    if (step.status !== 'passed') limitations.push(detail);
  }
  events.append('verification_finished', { status: batch.verification, reason: batch.reason });
  const write = (path, data) => writeFileSync(path, JSON.stringify(data, null, 2) + '\n', { flag: 'wx' });
  write(eventsPath, events.toJSON());
  if (!commands.length) {
    // v1 requires at least one actual exit. A pending plan is not an executed run.
    console.log(JSON.stringify(batch));
    return 2;
  }
  const id = createHash('sha256').update(JSON.stringify(context.taskContract)).digest('hex');
  const result = finalizeRunResult(createRunResult({ runId, task: { id, title: context.taskContract.goal } }), {
    commands, tests: batch.tests, artifacts: [{ path: basename(eventsPath), note: '按计划顺序的逐项结果' }],
    verification: { status: batch.verification, evidence },
    limitations: [...limitations, '仅核验本次授权项，未验证外部环境。'],
  });
  write(output, result);
  console.log(JSON.stringify(result));
  return result.status === 'success' ? 0 : 1;
}

try {
  process.exitCode = await main();
} catch (error) {
  console.error(error.message);
  process.exitCode = 2;
}
