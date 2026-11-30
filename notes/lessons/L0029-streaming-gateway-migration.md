---
id: L0029
title: 流式网关迁移：unary 升 server-stream，首帧保兼容、token 按 slot 分流
date: "2026-11-30"
kind: pattern
tags: [streaming, grpc, migration, backend, agent]
source: 实习中的思考与整理（阅读内部 Agent 服务迁移技术方案）
---

## 背景

一个 AI 问答服务原来在 Java 侧直接调 LLM（`callStreaming` / `callBlocking`），
Plan 生成是串行 blocking，N 步一步步来，端到端 P50 在 4～5 秒。把它迁到 Python
Agent 服务后，同一条 gRPC 调用要从 unary 升级成 server-stream，同时不能把已有
Java 侧的 Function 链、骨架拼接、落库逻辑全部推翻。

## 要点

- **首帧保兼容**：server-stream 的第一帧就是原来 unary 的完整响应对象（含所有 attr /
  ctx），旧消费者拿到首帧行为不变。新增的 token 流作为**后续帧**追加在同一调用生命周期里。
- **按 slot 分流**：多个并发 LLM 产出（主答案、相关搜索、Plan 第 i 步）用带类型的
  slot 区分，下游「按 step_index 顺序」消费。**并行生成，顺序转发**——并发换的是延迟，
  顺序换的是确定性，两者不冲突。
- **谁迁谁不迁要写清**：只把 LLM 调用搬走；意图→Function 链决策、骨架生成、history 写入
  留在原处。迁移范围就是一张「动 / 不动」表，不靠口头约定。
- **删旧客户端**：旧 HTTP 直连 LLM 的 Client 和历史遗留的 Streaming Handler 在新链路接通后删除，
  不留两套并存的暗路。

## 证据

- 迁移方案明确写了 P50 从 4～5s 降到 1～1.5s，前提是 `asyncio.gather` 并行 + 下游顺序收；
  首帧透传原响应，"兼容成本近零"。
- 明确列出「保留不动」的 10 余个 Function 和 4 类 non-goal（会话服务端化、proto 瘦身等推迟）。

## 怎么用

- 流式迁移先问三件事：首帧能不能就是旧响应？token 怎么按角色分流？哪些旧逻辑必须留在原地？
- 并行只改「生成」这一段，不改「接收顺序」；下游永远看到有序的 step。
- 把「动 / 不动 / 删除」写成表，迁移评审对着表逐项核，而不是对着架构图想象。
