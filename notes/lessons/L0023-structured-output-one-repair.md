---
id: L0023
title: 结构化输出：修复轮最多一次，失败就返回 null 而不是编造
date: "2026-11-30"
kind: pitfall
tags: [agent, structured-output, schema, llm]
source: 实习中的思考与整理（生产级 Agent 运行时代码阅读）
---

## 背景

模型第一次输出的 JSON 缺少一个必填字段，循环给了它三次机会，每次都有微小变化，最后还是不合法——但调用方等了三倍时间和三倍费用。

## 要点

- 修复轮的价值递减非常快：第一次大概率修好，第二次以后多半还是同样的错误（模型已经有了固定思路）
- 一次修复轮上限：失败摘要 + schema 重发；再失败就返回 `{ value: null, error }`，不继续循环
- `parseJsonLoose` 先处理模型常见的输出习惯（代码围栏、尾逗号、前后散文），减少需要修复的概率

## 证据

- `runtime/src/core/agent.mjs` 的 `MAX_REPAIR_ATTEMPTS = 1`；`runtime/test/agent.test.mjs` 有「修复轮成功」和「修复轮仍失败返回 null」两条测试

## 怎么用

- 设计结构化输出时：先想 schema 能不能更宽松（少 required，多 nullable）来减少修复需求；再想失败时调用方能接受什么（null？默认值？报错？）
