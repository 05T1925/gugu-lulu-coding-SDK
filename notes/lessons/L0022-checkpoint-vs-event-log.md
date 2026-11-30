---
id: L0022
title: Checkpoint 和事件日志是两个不同的东西，不要混在一张表
date: "2026-11-30"
kind: pattern
tags: [agent, event-log, checkpoint, state]
source: 实习中的思考与整理（生产级 Agent 运行时代码阅读）
---

## 背景

设计 Agent 状态存储时，把「当前走到哪一步（checkpoint）」和「发生了什么（事件）」放在一起，导致重跑时不确定哪些事件是这次运行的。

## 要点

| | 事件日志 | Checkpoint |
|---|---|---|
| 用途 | 给 UI、审计、指标 | 给流程引擎续跑 |
| 写入时机 | 每个事件实时追加 | Step 完成后写一次 |
| 过期 | 按保留期归档 | 重跑时覆盖 |

- 两者都要有，但不要混；混了以后，重跑时旧事件污染新 UI
- 事件日志追加不可变；checkpoint 是幂等的 KV 写

## 证据

- `runtime/src/core/events.mjs`（事件日志）和 `runtime/src/flow/flow.mjs`（checkpoint）是两个独立模块，共用同一个 `runFlow` 参数，显式解耦

## 怎么用

- 新设计 Agent 状态时，第一步就问：「这是给人看的（→日志），还是给重跑用的（→checkpoint）」
