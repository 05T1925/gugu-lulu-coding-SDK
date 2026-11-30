---
id: model-visible-logged
level: should
description: 设计 Agent 的上下文拼装、会话存储、历史裁剪或调试工具时读：模型看到的每一样输入都要能从日志重建，多份历史副本要有唯一事实源。
defaultVisibility: searchable
when:
  surfaces: [llm]
  operations: [code-change, change-storage-format]
phases: [design, implement]
verification: [replayable, single-history-source]
metadata:
  activity: [design, implement, troubleshoot]
  platform: [server, cli]
  stack: [llm-agent]
  concern: [stability, telemetry]
  env: [any]
  purpose: [general]
---

# 模型可见 ⟺ 可回放

## Scope
- 上下文拼装、会话与历史存储、记忆、调试与回放工具。

## Required practices
- 进入模型请求的每一样东西（System、历史、检索结果、工具结果、时间）都能从日志/事件里重建；新增一种模型可见输入就新增对应的日志事件。
- 会话历史有**唯一事实源**；其他副本（缓存、裁剪后的窗口、摘要）是它的投影，并能说清怎么从源头算出来。
- 回放/评测用的 dump 带序号和时间戳，能按顺序重放。
- 用户可见的回答和喂给模型的历史一致；被打断、被替换的回答要有明确状态，不会在下一轮「复活」。

## Forbidden practices
- 不在多个地方各自维护一份历史且靠「谁更完整」来合并。
- 日志里不记录用户原话的未脱敏副本到不受控的地方。

## Verification
- 拿一条真实会话（脱敏）回放，模型输入能逐字重建。

## Tool handoff
- 存储格式变更见后端包的 `schema-migration`。

## Exceptions
无。
