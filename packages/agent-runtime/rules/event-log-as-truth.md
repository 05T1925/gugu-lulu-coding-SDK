---
id: event-log-as-truth
level: must
description: 设计 Agent 运行状态存储、UI 回放、断线重连、多消费者读取、或审计日志时读：运行的每个事件追加到不可变日志，消费方按游标独立读取，恢复靠游标不靠进程内存。
defaultVisibility: visible
when:
  operations: [code-change, design-data-model]
  effects: [data, long-running]
phases: [design, implement]
verification: [replay-verified, cursor-not-state]
metadata:
  activity: [design, implement]
  platform: [server]
  stack: [llm-agent, node, java, python]
  concern: [stability, telemetry]
  env: [any]
  purpose: [general]
---

# event-log-as-truth：追加日志，游标恢复，不靠进程内存

**根因**：Agent 运行时的三个常见坏局：① 进程崩了，UI 不知道 run 到了哪一步；② 两个 UI 同时订阅一个 SSE 流，第二个连晚了，漏掉前面的事件；③ run 完了要做审计，发现没有事实来源。这三个问题的根因都是「状态活在进程内存里」。

## Scope
- Agent Run 的状态管理、SSE 推送、UI 订阅、断线重连、审计。

## Required practices
- **追加不可变**：每个事件带 `(streamId, seq)`，seq 单调递增；事件写入后不修改、不删除。
- **游标即恢复**：客户端断线重连时带 `afterSeq`，从断点继续；不重新发起 run，不要求客户端自己跟踪状态。
- **多消费者独立游标**：UI、metrics、审计系统各自维护游标，互不阻塞；新消费者从 `seq=0` 拉取历史。
- **进程死了不丢状态**：事件日志持久化（至少 append-only 文件；生产用数据库）；进程启动时从日志恢复游标，不靠内存。
- **SSE 帧格式固定**：`id: <seq>\nevent: <type>\ndata: <json>\n\n`；`id` 字段让浏览器原生支持 `Last-Event-ID` 重连。
- **单写者**：同一会话同时只允许一个执行者，用数据库条件写抢租约并定期续租；续租失败立即中止且不再回写历史，实例崩溃不迁移进行中的回合。
- **终态恰好一次**：成功、失败、中断都写且只写一条终态事件（用「缺失才补」的兜底）；终态载荷规范化（键递归排序）后算摘要，之后到达的不同载荷返回冲突，旧实例不能覆盖。
- **先提交再派发**：数据库提交之后才发消息或触发下游，重复触发靠可重入的状态机去重。
- 读事件用 `.since(afterSeq)` 或异步迭代 `.iterate({ afterSeq, signal })`；不直接 grep 日志文件。
- **本机观测库（会话追踪、用量记录）**：原始事件只插入不修改；加工在事务外计算、在同一事务写事实并标记已加工，加工失败也保留原事件；
  单条超限时丢可选附加数据、保留核心事件；按天数保留而不是按库大小提前删，清理前先加工完待处理事件；
  保留天数等配置读取失败时不清理；读取命令只读打开，不建库、不触发加工和上传。
- **观测原文不回灌给模型**：会话原文只给本机页面和人看，钩子和 Skill 不把它放进 Agent 上下文，也不引导 Agent 去调用读取命令。

## Forbidden practices
- 把运行中间状态（已调用哪些工具、模型回了什么）只存在变量里，不写日志。
- SSE 只 push 新事件、不提供历史重放接口：晚连的客户端永远补不回来。
- 用 `seq = Date.now()` 作为事件 id：时钟回拨会导致游标混乱；用单调整数。
- 把 checkpoint（计算缓存）和事件日志（事实记录）混在同一张表：两者的读写频率、保留策略不同。

## 与 checkpoint 的关系

| | 事件日志 | checkpoint |
|---|---|---|
| 用途 | 发生了什么（给 UI、审计） | 算了什么（给续跑） |
| 写入时机 | 每个事件实时追加 | step 完成后写一次 |
| 读取方 | UI、metrics、审计 | 流程引擎 |
| 过期策略 | 按保留期归档 | step 重跑时覆盖 |

## Verification
- 10 k 条 append 后 `.since(9990)` 返回正确 10 条（二分查找）；已取消的 signal 迭代立即结束；新消费者从 0 拉到与原消费者相同的结果。
- 回合执行器的异常、超时、中止三条路径各一个用例，断言终态事件恰好一条；两个实例同时执行同一会话，只有持租约的一方写入历史，租约丢失的一方续租失败后不再回写。
