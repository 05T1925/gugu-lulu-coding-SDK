---
name: agent-runtime-loop
description: 写或改 Agent 主循环、工具调用、多轮对话、流式输出、结构化输出时使用：显式 turn 循环、五类流事件、工具结果必回消息、失败分类与重试、单独一次修复轮。配合 rules/schema-at-boundary、bounded-execution。
defaultVisibility: visible
metadata:
  activity: [design, implement, verify]
  platform: [server, cli]
  stack: [llm-agent, node, python]
  concern: [stability, api-contract]
  env: [local, test-env]
  purpose: [general]
---

# agent-runtime-loop：主循环是两行逻辑，不是框架

## 形状

```text
for turn in 1..maxTurns:
    stream = model.chat(messages, tools, signal)
    收集 text / thinking / toolCall / usage / end
    若没有 toolCall：结束
    对每个 toolCall:
        参数按 schema 校验 → 执行（超时、并发、权限）→ 结果转成 tool 消息
        tool 消息必须 append 回 messages，哪怕是错误、空、被拒绝
        再次发起模型调用时，tool_call 与 tool 结果必须成对出现
```

要点：

- **显式循环**：不要用隐式递归或框架黑盒。每一轮对应一次模型调用，输出可预测、可加 hook。
- **五类事件**：`text_delta`、`thinking_delta`、`tool_call`、`usage`、`end`。所有供应商（OpenAI、Anthropic、本地推理、mock）都映射到这套；业务代码只认这套。
- **工具结果一定回到消息**：失败也回。返回 `{ ok, isError, content }` 统一结构，把错误原文压成一句话，不回堆栈、不回内部路径。
- **hooking 点要少而稳定**：`transformContext`、`beforeToolCall`、`afterToolCall`、`shouldStopAfterTurn`、`beforeDone` 这五个就够；加新行为时优先用 hook，不要改循环。
- **重试只重试可重试的**：网络 / 限流 / 5xx 退避重试；参数错误、权限拒绝、业务失败不重试。重试次数和总时间都要有上限。

## 结构化输出

- 一个 schema，一个 `formatSchemaInstruction(schema)`，一个 `validate(value, schema)`。
- 第一次解析失败时，允许**一次**修复轮：把错误摘要和要求原样回给模型，再校验一次；再失败就返回 `{ value: null, error }`，不要第三次。
- 拒绝裸 `JSON.parse`：先 `parseJsonLoose` 去掉代码围栏、前后散文、尾逗号，再取最外层对象再校验。

## 失败处理

| 情况 | 处理 |
|---|---|
| 工具参数不合法 | 返回校验错误给模型，不计为工具失败；模型会自己改 |
| 工具超时 | 中止该工具、回错误消息；不中断整个 run（除非属于同一预算的硬截止） |
| 模型返回非法结构化输出 | 一次修复轮；仍失败 → 返回错误，不编造默认值 |
| 轮数耗尽 | 以「达到上限」结束，返回最后状态，不假装完成 |
| 用户取消 | 传播 `AbortSignal`；保留已有事件；不清理已写入的事实 |

## 反模式

- 工具结果丢了不回、或只回成功不回失败 → 模型下一步行为不可解释。
- 在循环里 `while (true)` 且没有轮数上限 → 计费和延迟都无法收口。
- 把供应商原始事件直接透给业务层 → 每换一个模型就要改一遍业务。
- 用 try/catch 把工具错误吞掉、只记日志 → 调用方以为成功。

## 验证

- 零消息调用、工具返回 `undefined`、工具返回超大 payload、工具忽略 abort、连续两轮工具调用、达到 `maxTurns`：每种一条测试。
- 结构化输出：非法 JSON、缺字段、越界值、修复轮成功、修复轮仍失败。
