# Agent 运行时的十个模式

整理自多个生产级 Agent 系统的代码与设计文档，只保留**去掉特定平台的基础设施后仍然成立**的部分。每条都给出：它挡住什么失败、怎么做、在 `runtime/` 里的落点。

---

## 1. 运行即事件日志，SSE 游标就是序号

**挡住**：进程崩了 UI 不知道跑到哪；晚连的客户端补不回历史；要审计时没有事实来源。

**做法**：每个事件追加到 `(streamId, seq)` 单调序列；客户端带 `afterSeq` 重连；SSE 帧的 `id` 用 seq，浏览器原生支持 `Last-Event-ID`。

**落点**：`runtime/src/core/events.mjs`（`append/since/iterate/toSseFrame`，since 用二分查找）。

**反例**：只 push 新事件、没有历史重放接口。晚连 3 秒，用户永远缺那 3 秒。

---

## 2. 执行器无状态，状态在日志里

**挡住**：有状态进程无法安全重启；扩容后新旧实例状态不一致。

**做法**：执行器只读输入、写事件、写 checkpoint；恢复 = 读日志 + 跳过已完成的 step。

**落点**：`runtime/src/flow/flow.mjs` 的 `checkpoint`（memory / file）。同一 checkpoint 二次运行不重复调模型。

---

## 3. 主循环显式，hook 只有五个

**挡住**：框架黑盒导致无法插入治理（脱敏、审计、限流）；换框架就要重写业务。

**做法**：`for turn in 1..maxTurns`，每轮一次模型调用；五个 hook：`transformContext`、`beforeToolCall`、`afterToolCall`、`shouldStopAfterTurn`、`beforeDone`。加行为用 hook，不改循环。

**落点**：`runtime/src/core/agent.mjs`。

---

## 4. 供应商契约收敛成五类事件

**挡住**：每换一个模型适配器就要改一遍业务代码。

**做法**：`text_delta`、`thinking_delta`、`tool_call`、`usage`、`end`。任何供应商（OpenAI、Anthropic、本地推理、mock）映射到这套；业务只认这套。

**落点**：`runtime/src/core/provider.mjs`。

---

## 5. 结构化输出：一个 schema、一个格式化函数、一个校验器、一次修复

**挡住**：schema 散落在调用点，静默漂移；模型返回半个 JSON 就崩。

**做法**：schema 常量集中；`formatSchemaInstruction` 注入 prompt；`parseJsonLoose` 去掉围栏与尾逗号；校验失败允许**一次**修复轮，再失败返回 `{ value: null, error }`。

**落点**：`runtime/src/core/schema.mjs`，`runAgent({ structured })`。

---

## 6. 工具超时要竞速，不信任协作式取消

**挡住**：工具忽略 `AbortSignal`，超时形同虚设，请求永久挂住。

**做法**：`Promise.race([tool.execute(...), abortPromise])`；abort 来自两层——单工具超时和整请求取消。参数先校验再执行；失败分类（参数/超时/下游/权限）返回。

**落点**：`runtime/src/core/tools.mjs`。

**这是最好的一条教训**：声明了超时不等于有超时，要有一条测试专门写一个「故意忽略 signal」的工具。

---

## 7. 编排是代码，元数据只是数据

**挡住**：YAML 写不清「按上一步结果扇出」；配置演化成一个小解释器。

**做法**：`phase/agent/parallel/subflow/script/map` 六个原语；step id 稳定用于 checkpoint；子流程前缀隔离 + 深度上限 6；并发共用信号量。

**落点**：`runtime/src/flow/flow.mjs`。

---

## 8. Skill 索引进 prompt，正文按需加载

**挡住**：Skill 多了以后上下文被撑爆，模型找不到该用哪个。

**做法**：系统提示只放 `name + description + tags`；模型调 `load_skill` 取正文（TTL 5 分钟）；`run_skill` 懒加载本地 handler。

**落点**：`runtime/src/core/skills.mjs`。

---

## 9. 封顶核验下按来源均衡采样

**挡住**：调研被单一站点垄断；结论只来自一个来源；无上限读取导致成本爆炸。

**做法**：`balanceByRoot` 按域名轮询取 top-K；`maxFindingsVerify` 封顶；超出的结论标注「未核验」而不是省略。

**落点**：`runtime/src/research/deep-research.mjs`。

---

## 10. 指标在进程内聚合，sink 可换

**挡住**：为了观测引入重 SDK；上报失败拖垮业务；换观测厂商要改业务代码。

**做法**：counter / timer（p50/p95 蓄水池）/ funnel / gauge；采样率显式；`sink` 是一个函数，默认 stdout，失败静默。

**落点**：`runtime/src/observe/metrics.mjs`。

---

## 四个反直觉结论

1. **Skill 系统不需要重插件框架**。目录 + `SKILL.md` + 可选 handler 就够了；复杂度在加载和缓存，不在清单格式。
2. **编排不适合 YAML**。两个成熟引擎最后都回到了代码；YAML 表达不了数据依赖的扇出。
3. **可观测不等于上报事件**。生产 SDK 先在本地聚合成一条，再上传；真正要抽象的只是 sink。
4. **schema 不自动保护你**。只有执行路径上读了它才算；见过声明了 `timeout_ms` 而没人读的契约。

---

## 如果你想抄，抄这个顺序

1. `events` + `agent`：先让 run 有记录、能重放。
2. `schema`：让输出有类型。
3. `flow`：把多步逻辑从手写编排里拿出来。
4. `skills`：把重复能力做成包。
5. `metrics`：有值得度量的东西之后再上。
6. `research`：需要带出处的报告时再上。

具体的权衡与跳过项见 `docs/patterns.md`；API 见 `docs/runtime-sdk.md`；代码在 `runtime/`。
