---
id: L0024
title: 编排写成代码时，step id 要稳定——不要用数组下标或时间戳
date: "2026-11-30"
kind: pitfall
tags: [agent, workflow, checkpoint, id]
source: 实习中的思考与整理（生产级 Agent 运行时代码阅读）
---

## 背景

流程写了 `map(items, fn)`，step id 用的是数组下标 `item-0`、`item-1`。后来 items 顺序变了，重跑时旧 checkpoint 命中了错误的步骤，第一条数据的结果被当成第三条用了。

## 要点

- Checkpoint 是 `id → result` 的 KV；id 变了就等于重跑
- **用内容 id**（文章 slug、url hash、任务编号），不用位置（下标、顺序）
- 时间戳同理：同一条数据下次跑 id 就变了

## 证据

- `runtime/src/flow/flow.mjs` 的 `agent(id, ...)` 中 id 是字符串，由调用方保证稳定；测试 `concurrent flows do not share checkpoints` 验证了前缀隔离

## 怎么用

- 写 `map(items, fn)` 时：`items` 里放 `{ id, ...data }`，fn 里用 `agent(item.id, ...)` 而不是外层计数器
- 重构流程步骤时：改了 id 就等于清空那个步骤的 checkpoint，要有意识地确认
