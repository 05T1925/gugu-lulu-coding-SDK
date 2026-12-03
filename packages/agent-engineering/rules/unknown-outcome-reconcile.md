---
id: unknown-outcome-reconcile
level: must
description: Agent 或服务要调用「不能重复执行」的外部写操作（建任务、下发命令、扣资源、发消息、沙箱执行）时读：先落待核对标记再调用，结果未知不重发而是按业务键对账，幂等键要绑定输入摘要，没有「已停止」证明不释放资源，旧代次的迟到写入一律拒绝。
defaultVisibility: visible
when:
  operations: [call-external, write-api, callback, produce-message]
  effects: [data, money, user-facing, production, permission]
phases: [design, implement, review]
verification: [mark-before-call, reconcile-on-unknown, digest-bound-idempotency, fenced-late-write]
metadata:
  activity: [design, implement, review]
  platform: [server]
  stack: [java, python, node, llm-agent]
  concern: [stability]
  env: [any]
  purpose: [general]
---

# unknown-outcome-reconcile：结果未知是第三种状态

**根因**：把「没拿到回包」当成「没执行」。回包丢失、超时、断流时，请求可能已经生效；
直接重发会建出重复任务、重复下发命令；直接清理状态会让任务「看起来恢复了」，实际留下孤儿资源。

本规则是 `external-calls`（不自动重放未知副作用）和 `state-and-idempotency`（幂等键）的
Agent 运行时增量：它规定「结果未知之后具体怎么做」。

## Scope
- Agent 工具里有副作用的调用：创建外部任务、下发设备/沙箱命令、写业务数据、发消息、提交训练/推理作业。
- 运行时对执行器、沙箱、设备端的派发；长任务的挂起与恢复。

## Required practices

**调用前**：
- 先把状态写成 `pending_verify`（或等价的「待核对」），再发请求。这样进程崩溃后能知道「可能发过」。
- 每个写操作带幂等键（命令编号、`exec_id`），并在服务端存**输入摘要**（如命令体的 SHA-256）。

**调用后结果未知**：
- 不重发。按业务键（执行人 + 对象 + 日期 + 备注 + 时间窗）去目标系统列表里对账。
- 只有**唯一命中**才算建成；对账有上限（如 3 次），仍不唯一就转人工，不再提交。
- 回放已有结果前比对输入摘要：同一幂等键、不同输入，返回冲突（409），不能返回旧结果。

**重复投递**：
- 已受理的重复请求返回 `accepted=true`（附原结果或原状态）。返回 false 会让调用方以为没执行而重新排队。

**资源与代次**：
- 没拿到「执行已停止」的证明，不释放资源槽位、不自动重放。
- 每次重新分配递增 generation / fencing token；写入时校验，旧代次进程的迟到写入一律拒绝。
- 长任务挂起时释放许可和连接；恢复时新开 attempt，旧 attempt 的迟到回调不能释放新 attempt 的资源。

**恢复判断**：
- 恢复决策只读持久化的「已消费」事实（例如已完成的审批 ID 集合），不从对话历史反推。

## Forbidden practices
- 超时后对非幂等写操作自动重试。
- 用「清空状态、重新开始」处理结果未知。
- 幂等表只存键不存输入摘要，同键换输入也回放旧结果。
- 用对话记录或日志推断某个等待是否已完成。

## Verification
- 故障注入：请求已生效但回包丢失，断言只产生一个外部任务，状态先到 `pending_verify` 再到对账结论。
- 同幂等键不同输入返回 409；同键同输入返回原结果且 `accepted=true`。
- 旧 generation 的写入被拒绝；挂起再恢复后，旧 attempt 的回调不影响新 attempt。
- 故障注入要用真实存储和真实超时路径，不能只抛一个 TimeoutError 代替。

## Exceptions
- 目标操作天然幂等（按主键 upsert、只读查询）时，可以按 `external-calls` 的重试规则处理。
