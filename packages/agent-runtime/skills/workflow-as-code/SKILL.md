---
name: workflow-as-code
description: 需要把多个 Agent / 工具步骤串成流程（顺序、并行扇出、子流程、按数据分片、断点续跑）时使用：用代码而不是 YAML 写编排，显式 phase、有界并发、稳定 id、checkpoint 续跑。做多步 Agent、批处理、长流程任务时读。
defaultVisibility: visible
metadata:
  activity: [design, implement, verify]
  platform: [server, cli]
  stack: [llm-agent, node, python]
  concern: [stability, performance]
  env: [local, test-env]
  purpose: [general]
---

# workflow-as-code：编排写成代码，元数据只做数据

## 为什么不是 YAML

- 需要按上一步的结果决定下一步：YAML 表达不了数据依赖的扇出。
- 需要按结果重试、降级、跳过：写成配置会变成一个小解释器。
- 需要子流程隔离、命名空间、深度上限：代码里一个函数就够。

YAML 适合**声明**（阶段名、负责人、产物路径），不适合**执行**。

## 原语

| 原语 | 作用 |
|---|---|
| `phase(name)` | 给后面的步骤打阶段标签，日志和指标按它聚合 |
| `agent(id, { prompt, schema })` | 调一次模型（可以带结构化输出），返回结果 |
| `script(id, fn)` | 跑一段纯函数（不调模型），结果同样写 checkpoint |
| `parallel(thunks, { throwOnError })` | 同时跑多个分支；明确失败是中断全部还是收集错误继续 |
| `subflow(id, fn)` | 子流程，结果键带前缀，避免两处同名 `result` 串数据 |
| `map(items, fn, { concurrency })` | 按数据分片，受同一个并发池约束 |

## 三条硬约束

1. **每个 step 有稳定 id**。id 决定 checkpoint 键；同一个流程重跑，命中键就跳过。id 不要用数组下标或时间戳。
2. **有界并发**：`parallel` / `map` 共用一个信号量，上限显式传，不靠默认无限。并发上限、单 step 超时、总预算三者都要有。
3. **子流程深度上限**：`subflow` 前缀隔离 + 深度上限（比如 6），防止递归爆炸；超限直接报错，不静默截断。

## 续跑（checkpoint）

- 每个 step 成功后把 `{ id: result }` 写入 checkpoint（内存或文件）；重跑时先查 checkpoint。
- 有副作用的 step 和只读 step 要区分：只读可以随便重跑，有副作用的重跑前要确认「上一次到底写没写成功」（见 Skill `safe-ops` 的指纹法）。
- checkpoint 只存结果，不存中间上下文；上下文从事件日志或输入重建。
- 并发跑两个流程实例时，checkpoint 不能共享键；用 `runId` 或前缀隔离（有测试证明两个实例互不覆盖）。

## 与事件日志的关系

- 流程**推进**靠 checkpoint；流程**发生了什么**靠事件日志（见 Rule `event-log-as-truth`）。
- 两者不要混：checkpoint 是计算缓存，事件日志是事实记录；UI 回放读事件，续跑读 checkpoint。

## 验证

- 同一 checkpoint 二次运行不重复调模型；并发两个实例不串结果；空 `parallel` 返回 `[]`；子流程超深报错；单个 step 超时被中止。
