# loom · Agent 运行时

零依赖，Node ≥18，ESM。解决的是「一个 Agent 应用怎么跑得住」：运行可回放、步骤可续跑、工具受管、编排是代码、技能按需加载、效果可度量。

和仓库根目录的 `wskill` 是两层东西：

| | `wskill`（Python） | `loom`（Node） |
|---|---|---|
| 管什么 | 研发过程：规则、阶段、门禁、证据、决策 | 运行过程：事件、循环、工具、编排、指标 |
| 什么时候用 | 写代码、评审、交付 | 程序运行时、跑 Agent、做调研 |
| 共同点 | 声明的东西必须在真实路径上被执行 | 同左 |

## 快速开始

```bash
cd runtime
npm test                 # 91 个用例
node examples/quickstart.mjs      # 离线跑一个带工具的 agent
node examples/flow-research.mjs   # 离线跑一遍深度调研流程
```

接真实模型：

```js
import { runAgent, openaiProvider, defineTool, ToolRegistry } from './src/index.mjs';

const tools = new ToolRegistry([
  defineTool({
    name: 'now',
    description: '返回当前时间',
    parameters: { type: 'object', properties: {}, additionalProperties: false },
    execute: () => new Date().toISOString(),
  }),
]);

const result = await runAgent({
  provider: openaiProvider({
    baseUrl: 'https://api.openai.com/v1',
    apiKey: process.env.OPENAI_API_KEY,
    model: 'gpt-4.1-mini',
  }),
  tools,
  messages: [{ role: 'user', content: '现在几点？' }],
  maxTurns: 6,
});

console.log(result.text);
```

## 模块

| 模块 | 职责 | 关键约束 |
|---|---|---|
| `core/events` | 追加式事件日志；`(streamId, seq)` 游标；SSE 帧与解析 | 二进制查找回放；订阅可退订 |
| `core/schema` | 一个 JSON Schema 子集校验器 + 宽松 JSON 解析 | 失败返回结构化错误，不抛裸异常 |
| `core/tools` | 工具注册与执行 | 入参校验、超时**竞速**、abort 传播 |
| `core/provider` | OpenAI / Anthropic / mock 适配 | 统一成 5 类事件 |
| `core/agent` | turn 循环 + hooks + 重试 + 结构化输出修复轮 | 上限显式；工具结果一定回到消息里 |
| `core/skills` | `SKILL.md` 解析、索引、懒加载、本地 handler | 索引只含 name/description/tags |
| `flow/flow` | `phase/agent/parallel/subflow/script/map` | 有界并发；checkpoint 续跑；子流程前缀隔离 |
| `observe/metrics` | counter / timer / funnel / 采样 / sink | 默认不联网；换 sink 不改业务 |
| `research/deep-research` | 递归搜读 → 去重 → 均衡采样 → 对抗核验 → 报告 | 每条结论带出处；批处理有上限 |

## 三条设计约束

1. **状态只在两处**：事件日志（给人看、给 UI 回放）和 checkpoint（给进程续跑）。进程内存里没有必须保护的东西。
2. **上限一律显式**：`maxTurns`、`timeoutMs`、`concurrency`、`depth`、`sourcesPerAngle`、`maxFindingsVerify`。每个都有测试断言它生效。
3. **依赖单向**：`core` 不依赖 `flow`；`flow` 不依赖 `core`（runner 由外部注入）；`research` 是唯一组合层；`observe` 只通过钩子接入。

## 目录

```text
runtime/
├─ src/core/       事件、schema、工具、provider、agent 循环、技能
├─ src/flow/       代码化编排与 checkpoint
├─ src/observe/    进程内指标
├─ src/research/   深度调研流程
├─ types/          TypeScript 声明
├─ test/           node:test，91 个用例
└─ examples/       两个离线可跑的示例
```

设计取舍与做法见仓库 `docs/agent-runtime.md`、`docs/runtime-sdk.md`；两层 SDK 的关系见 `docs/two-layers.md`。
