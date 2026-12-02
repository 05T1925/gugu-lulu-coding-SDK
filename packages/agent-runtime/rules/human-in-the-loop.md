---
id: human-in-the-loop
level: must
description: Agent 流程里需要等待人工确认、审批或输入，或给工作流设人工门禁时读：HITL 应是持久化资源而不是阻塞调用；run 挂起时状态必须存入日志，可以在任意实例上恢复；放行只能由人做、记下放行人。
defaultVisibility: visible
when:
  operations: [code-change, design-data-model]
  effects: [user-facing, production]
phases: [design, implement]
verification: [hitl-durable, resume-on-any-instance]
metadata:
  activity: [design, implement]
  platform: [server]
  stack: [llm-agent, java, python, node]
  concern: [stability, security]
  env: [any]
  purpose: [general]
---

# human-in-the-loop：等人，不阻塞进程

**根因**：Agent 需要等用户批准一笔退款。常见错误做法：在工具里 `await userApproval()` 挂起协程。结果：进程重启后挂起状态消失，用户操作被丢弃；水平扩容时第二个实例不知道这个等待；超时后没有安全的失败路径。

## Scope
- 需要等人工确认、审批、补充输入或二次验证的 Agent 工具和编排节点。

## Required practices
- **挂起是状态，不是阻塞**：工具调用「需要人工」时，创建一条持久化记录（数据库行、checkpoint 条目），把 run 状态更新为 `suspended`，立即返回。不让当前线程/协程挂起等待。
- **持久化记录包含**：run id、工具调用的入参快照、期望的确认类型、创建时间、超时时间。
- **可在任意实例恢复**：用户完成确认后，任何进程实例都能拿着 run id 和确认结果继续；不靠进程局部内存。
- **超时有安全路径**：等待超时后以明确的失败原因关闭 run（不是悄悄继续、不是无限等待）；超时事件写进事件日志。
- **确认结果注入为工具输出**：恢复时把人工输入包装成标准工具结果消息，插回消息序列；模型下一轮可以看到。系统合成的回写消息明确标注「这不是用户输入」，否则模型可能把「审批已通过」理解成用户又同意了别的事；回写放在执行终态之后，走用户输入路径时补「会话属于该用户」的鉴权（由原 L0063 并入）。
- **工作流的人工门禁同理**：门禁阶段只能由人放行，Agent 不得自己填放行人；每次推进追加到只追加的历史并记下放行人；旧数据迁移时历史门禁标为「未知」，不伪造批准；模板占位没替换的不算阶段产物。本仓 `wskill flow` 的 `human_gates` 与 `--approved-by` 按此实现（由原 L0087 并入）。
- 权限：生成 HITL 请求的代码只能发请求，不能帮人批准；审批权限由运行时按白名单判定。
- **恢复只认持久化的「已消费」事实**：对话历史可能被截断、压缩或丢消息，不从历史反推哪些确认已处理；读取前后核对代次与尝试号，防止并发恢复读到旧状态。
- 恢复前逐字段核对原运行身份（Agent、操作人、会话、消息、环境），不一致就拒绝；挂起时的会话保存必须成功，否则显式终止（普通会话保存可以尽力而为）。

## Forbidden practices
- 在工具 `execute` 里做任何形式的 `await` 等待用户输入。
- 把 HITL 状态存在进程内存（Map、全局变量）而不持久化。
- 用户操作超时后静默继续或静默丢弃——两种情况都要明确记录。
- 模型建议「跳过审批」时接受——审批路径由运行时配置决定，模型无权修改。

## 实现模式（伪代码）

```js
// 工具 execute
async function requestApproval(args, { context }) {
  await db.create({ runId: context.runId, type: 'approval', ...args, expiresAt: now() + TTL });
  await db.updateRunStatus(context.runId, 'suspended');
  return { status: 'pending', message: '已发送审批请求，等待人工确认' };
}

// 恢复（来自 webhook / 轮询）
async function resumeAfterApproval(runId, decision) {
  const run = await db.getRunWithMessages(runId);
  const toolResultMsg = { role: 'tool', content: JSON.stringify(decision) };
  await runAgent({ ...run, messages: [...run.messages, toolResultMsg] });
}
```

## Verification
- run 挂起后进程重启，确认到来后能在新实例上恢复；等待超时后 run 以失败状态关闭，原因写进事件日志。
- 人工门禁阶段不带放行人时推进被拒绝；历史文件里每次推进都有放行人。
