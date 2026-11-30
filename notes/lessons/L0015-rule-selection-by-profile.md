---
id: L0015
title: 规则按任务画像惰性选择，画像缺维度返回 unresolved
date: "2026-11-30"
kind: pattern
tags: [agent, rules, harness]
source: 实习中的思考与整理（业务仓库的规则路由）
---

## 背景

一个业务仓库有几十条规则（金额、幂等、消息、前端交互、数据隐私……），全量读既浪费上下文又会被忽略。

## 要点

- 每条规则声明 `when`：operations / languages / surfaces / effects 的组合（键之间「且」、同键多值「或」），以及 `requires`（依赖规则）和 `verification`（验证键）。
- 任务开始时 Agent 写一份 TaskProfile JSON → 选择器输出 `required` 规则 → 读完再动手。
- **画像里没写某个维度时，用到它的规则返回 unresolved，而不是当成不命中**——不确定就要补信息，不能默认安全。
- 理解加深后画像会变：进实现、提交前按实际 diff 重选一次。
- 红线类规则 `always: true`，每次都选。
- `verification` 汇总成 verify 阶段的检查清单，逐项给证据。

## 证据

- 已实现为本仓的 `wskill rules`，规则示例见 backend / frontend / llm-agent 包。

## 怎么用

- 写规则时顺手写 `when`；没有 `when` 的规则只能搜到，不会被自动选中。
- 画像维度在项目内统一（见 Doc `rule-template`）。
