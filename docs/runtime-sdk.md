# loom SDK 参考

零依赖，Node ≥18，ESM。代码在 `runtime/`，用 `import ... from './runtime/src/index.mjs'` 或按子路径导入。

## 约定

- 所有异步 API 接受 `{ signal }`（`AbortSignal`）；取消后已写入的事件和 checkpoint 保留。
- 失败分两类：**可恢复**（工具失败、结构化输出失败）以返回值表达；**不可恢复**（调用方式错误）抛 `TypeError` / `FlowError`。
- 所有上限都有默认值，但都可以显式传；不要依赖默认值上线。

## 事件

```js
import { EventLog, toSseFrame, parseSseStream } from './runtime/src/index.mjs';

const log = new EventLog('run-1');
log.append('turn_start', { turn: 1 });
log.since(0);                       // [{ seq, type, payload, ts }]
for await (const e of log.iterate({ afterSeq: 3, signal })) { /* … */ }
const unsub = log.subscribe((e) => {});
log.toJSON(); EventLog.fromJSON(json); // 持久化/恢复
toSseFrame(event);                  // 'id: 1\nevent: ...\ndata: ...\n\n'
```

| 方法 | 说明 |
|---|---|
| `append(type, payload?)` | 追加，返回事件；`seq` 单调递增 |
| `since(afterSeq)` | 取 `seq > afterSeq` 的事件，二分查找 |
| `iterate({ afterSeq, signal })` | 异步迭代，支持取消 |
| `subscribe(fn)` | 实时订阅，返回退订函数 |
| `lastSeq` / `size` | 最后一个序号 / 事件数 |

## Schema

```js
import { validate, assertValid, parseJsonLoose, formatSchemaInstruction } from './runtime/src/index.mjs';

validate(value, schema);        // { valid, errors: [{ path, message }] }
assertValid(value, schema, 'tool "x" arguments'); // 失败抛错，err.errors 带明细
parseJsonLoose('```json\n{"a":1,}\n```');         // 去围栏、去尾逗号、取最外层对象
formatSchemaInstruction('name', schema);          // 注入 prompt 的指令块
```

支持子集：`type`（含联合）、`properties`/`required`/`additionalProperties`、`items`、`enum`/`const`、数值与字符串边界、`pattern`、`minItems`/`maxItems`/`uniqueItems`、`allOf`/`anyOf`/`oneOf`/`not`。

## 工具

```js
import { defineTool, ToolRegistry } from './runtime/src/index.mjs';

const registry = new ToolRegistry([
  defineTool({
    name: 'read_file',
    description: '读一个文本文件',
    parameters: {
      type: 'object',
      properties: { path: { type: 'string' } },
      required: ['path'],
      additionalProperties: false,
    },
    execute: async ({ path }, { signal, context }) => fs.readFile(path, 'utf8'),
    timeoutMs: 5_000,
    durability: 'readOnly',       // readOnly | idempotent | sideEffecting
    executionMode: 'sequential',  // sequential | parallel
  }),
]);

const result = await registry.execute('read_file', { path: 'a.txt' });
// { ok: true, isError: false, content: '…', result: '…' }
// 失败：{ ok: false, isError: true, content: '…', errors?: [...] }
```

超时用 `Promise.race` 实现：**工具即使忽略 `signal` 也会被切断**。

## Provider

```js
import { openaiProvider, anthropicProvider, mockProvider } from './runtime/src/index.mjs';

openaiProvider({ baseUrl, apiKey, model, temperature, maxTokens });  // 兼容任意 OpenAI 协议端点
anthropicProvider({ apiKey, model, ... });
mockProvider(['第一轮文本', { toolCalls: [{ name: 'x', arguments: {} }] }]);
```

每个 provider 只产五类事件：`text_delta`、`thinking_delta`、`tool_call`、`usage`、`end`。

## Agent

```js
import { runAgent } from './runtime/src/index.mjs';

const out = await runAgent({
  provider, model,
  messages, system, tools,
  maxTurns: 20,
  hooks: [{
    transformContext: (ctx) => ctx,
    beforeToolCall: ({ name, args }) => ({ name, args }),
    afterToolCall: ({ name, result }) => result,
    shouldStopAfterTurn: ({ turn, text }) => false,
    beforeDone: ({ result }) => result,
  }],
  signal,
  retry: { attempts: 2, backoffMs: 150 },
  onEvent: (type, payload) => {},
  structured: { name: 'answer', schema: ANSWER_SCHEMA },
  context: { runId: 'r-1' },
});
// { messages, text, usage: {input, output}, stopReason, structured, structuredError }
```

`stopReason`：`stop`（模型自然结束）、`max_turns`（达到上限）、`aborted`（被取消）、`error`。

## 编排

```js
import { runFlow, defineFlow, phase, agent, parallel, subflow, script, map,
         memoryCheckpoint, fileCheckpoint } from './runtime/src/index.mjs';

const flow = defineFlow('report', async () => {
  phase('gather');
  const [a, b] = await parallel([
    () => agent('a', { prompt: 'A' }),
    () => agent('b', { prompt: 'B' }),
  ]);
  const extra = await subflow('deep', async () => agent('x', { prompt: 'X' }));
  return { a, b, extra };
});

await runFlow(flow, {
  runner: async ({ id, prompt, schema }) => callModel(prompt, schema),
  concurrency: 4,
  checkpoint: fileCheckpoint('.run.json'),
  timeoutMs: 15 * 60_000,
  retry: 1,
  onLog: (msg) => {},
  onEvent: (phase, event) => {},
});
```

| 原语 | 说明 |
|---|---|
| `agent(id, { prompt, schema })` | 调一次 runner；命中 checkpoint 直接返回 |
| `script(id, fn)` | 纯函数步骤，同样进 checkpoint |
| `parallel(thunks, { throwOnError=false })` | 受同一信号量约束；默认收集错误 |
| `subflow(id, fn)` | id 前缀隔离，深度上限 6 |
| `map(items, fn, { concurrency })` | 按分片执行 |
| `phase(name)` / `log(msg)` | 打阶段标签 / 记一条日志 |

## 指标

```js
import { Metrics, EventBus } from './runtime/src/index.mjs';

const m = new Metrics({ sink: { emit: (r) => process.stdout.write(JSON.stringify(r) + '\n') }, sampleRate: 1 });
m.count('tool.calls', 1, { tool: 'read_file' });
const stop = m.startTimer('turn');
stop();
m.gauge('queue.depth', 3);
m.funnel('checkout', ['cart', 'order', 'pay']);
m.snapshot();   // { counters, timers: { p50, p95, ... }, gauges, funnels }
m.flush();      // 交给 sink；sink 抛错会被吞掉，不影响业务
```

## 深度调研

```js
import { deepResearch, makeAgentRunner, renderMarkdown } from './runtime/src/index.mjs';

const { markdown, report, stats, path } = await deepResearch({
  brief: '要回答的问题与为什么',
  angles: [{ key: 'a', question: '子问题' }],
  runner: makeAgentRunner({ runAgent, provider, model }),
  search: async (q) => [{ url, title }],
  read: async (url) => '正文',
  depth: 1,
  sourcesPerAngle: 6,
  readTop: 4,
  maxFindingsVerify: 12,
  concurrency: 4,
  checkpoint: fileCheckpoint('.research.json'),
  reportPath: 'research-report.md',
});
// stats: { agents, sources, findings, verified, survived }
```

导出的 schema：`SOURCES_SCHEMA`、`FINDINGS_SCHEMA`、`VERDICT_SCHEMA`、`REPORT_SCHEMA`、`CRITIQUE_SCHEMA`；默认核验视角 `DEFAULT_LENSES`。

## 错误语义

| 情况 | 表现 |
|---|---|
| 参数缺失或类型错 | 抛 `TypeError` |
| 子流程超过深度上限 | 抛 `FlowError` |
| 工具失败/超时 | 返回 `{ ok:false }`，不抛 |
| 结构化输出两次失败 | `structured: null`，`structuredError` 有原因 |
| 被取消 | `stopReason: 'aborted'`，已写事件保留 |
