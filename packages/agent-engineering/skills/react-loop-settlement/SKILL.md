---
name: react-loop-settlement
description: 设计或审查一个 Agent 工具循环时使用：已结算成对消息的追加语义、交互态（授权/澄清/客户端回执）结束当次 run、预算收尾与正常完成分开统计、重试最多一次、工具已执行但写入失败不伪造成功；做 ReAct loop、工具调用架构、agent 后端时读。
defaultVisibility: visible
metadata:
  activity: [design, implement, review]
  platform: [server, cli]
  stack: [llm-agent, python, node]
  concern: [stability, code-quality]
  env: [any]
  purpose: [general]
---

# react-loop-settlement：Loop 的结算与中断语义

## 什么是「已结算的成对消息」

只有当一个 assistant 工具提案和它的**全部** tool 观察都齐了，才作为一整块追加进历史。

```
✓ 合法追加：[assistant: tool_calls=[a, b]] + [tool: id=a, result=...] + [tool: id=b, result=...]
✗ 不追加：  只有 assistant 提案、缺少某个 tool 结果、结果 id 不匹配
```

结果缺失/重复/错配时，保留此前已结算的历史，本批次不写。

## 提交先于交付

```
on_step(新消息块) → 成功提交 → 发消息事件给宿主
```

工具已执行但 `on_step` 提交失败时：
- 不伪造成功交付
- 不自动重放外部写入
- 记录失败原因，结束本次 run

## 交互态 = 结束当次 run，不是暂停

| 状态 | 触发 | 下一步 |
|---|---|---|
| `awaiting_client` | 需要客户端回执 | 客户端带回执起新 run |
| `needs_approval` | 需要用户授权 | 批准后起新 run，执行原参数（保存在签名里） |
| `needs_input` | 需要用户澄清 | 用户回复起新 run |

**新 run 重新计数**：每次 run 的 turns/tool_calls 都从 0 开始；
**不恢复旧批次**：批准后先执行签名里保存的原参数，不重跑兄弟工具。

## 重试规则

- 一次 run 最多 1 次重试（模型输出截断 / 流中断）
- 重试前先检查取消信号和总时限
- 重试使用独立 `model_call_id`，失败草稿留在 Trace，不进入历史

## 预算收尾 ≠ 正常完成

```
completion_mode=normal        → 模型给出合法 stop 正文
completion_mode=budget_finalize → 到达 max_turns，收尾步用现有信息写正文
```

两种模式的正文质量要**分开评估**，不能混进同一个成功率；`budget_finalize` 需要
单独衡量「给出了有效正文」的比例。

`max_turns` 把重试和收尾步都算在内。收尾步清空 tools，只让模型依据已有信息写正文，并说明哪些部分没有确认。

## 验证切片

```
maxTurns=2 时第三轮不发起模型调用
交互返回后新 run 中 turns 从 0 计数
工具已执行 + on_step 失败 → 不发消息事件、Trace 记录失败
completion_mode 在 Trace 里可查
```

## 反模式

- `awaiting_client` 时阻塞 event loop 等回执 → 应结束 run，让宿主管状态
- 批准后重播整个工具批次 → 可能重复副作用
- 把 `budget_finalize` 和 `normal` 合并成一个成功率 → 掩盖了质量差异
