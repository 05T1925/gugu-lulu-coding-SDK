---
id: L0025
title: 调研的结论要有出处——分开标注事实、推断、未知
date: "2026-11-30"
kind: pattern
tags: [research, evidence, documentation]
source: 实习中的思考与整理（生产级 Agent 运行时代码阅读）
---

## 背景

做完一次技术调研，写了一份报告，但里面有几处「xxx 系统这样做」没有给出代码行号或文档链接。过了两周，有人问「这个结论从哪来的」，答不上来。

## 要点

每条结论分三类：

| 类型 | 条件 | 怎么写 |
|---|---|---|
| 事实 (A) | 在源码或一手文档中直接验证 | 给出路径:行号或 URL |
| 有据推断 (B) | 多个间接证据一致，或设计文档说明了意图 | 写明依据来源 |
| 推断/未知 (C) | 单一来源或从行为推断 | 明确标注置信度，说未核验 |

- Limitations 章节如实写：没读到哪些来源、访问受限了什么
- 不编造来源，不声称「无法访问」的资料已被阅读

## 证据

- `runtime/src/research/deep-research.mjs` 的 `confidence: enum A|B|C`；`runtime/research/report.md` 的第 3 章「Verification」如实记录了降级和丢弃的 finding

## 怎么用

- 写调研结论时：先列 sources，再写 finding，不反过来
- review 别人的调研时：找到没有出处的「xxx 一定/总是/不支持」，就是一个待核验 finding
