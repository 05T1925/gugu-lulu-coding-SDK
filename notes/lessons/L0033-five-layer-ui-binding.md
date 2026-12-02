---
id: L0033
title: 分层架构：UI 只消费 binding，五层各有唯一 owner，越界由工程手段阻断
date: "2026-11-30"
kind: pattern
tags: [frontend, architecture, rn, agent, ui]
source: 实习中的思考与整理（阅读内部 AI Chat 移动端分层治理架构文档）
---

## 背景

一个 React Native AI 问答页面，随着业务迭代，UI 组件开始直接 import Store、调 Bridge、
写业务状态——导致调试困难、UI 生码越界、权限和副作用耦合在视图里。团队引入五层架构 +
账号角色白名单 + ESLint + pre-commit 门禁来解决这个问题。

## 要点

- **五层各有唯一 owner**：model（决策类型）→ store（状态选择/转换）→ controller（语义 action +
  生命周期）→ adapter（API/Bridge 集成）→ ui（JSX + 样式 + 事件绑定）。
  每层只依赖右边（下游），UI 是最下游，只接收 props 和已有 action。
- **UI 层三件事都不能做**：不直接 import Store / slice / API / Bridge，不建立本地业务事实源
  （no useState 存业务状态），不调用 setXState 等实现细节。
- **Entry 是受保护的 Composition Root**：只连接 context、controller binding 和 UI Root，
  UI 角色不可写。
- **约束靠工程手段**：TypeScript AST import 边界 + ESLint overrides + pre-commit 路径校验；
  代码审查核实际 import，不靠 Spec presence 或名字规范。
- **actions 用事件语义**（`onRetry`），不暴露 `setLoading`；UI 缺能力时输出「待补充契约」（State / Action 的名称、类型、场景、边界），研发按 model → store → controller 补齐后交付并附验证命令。
- **全量类型检查**：pre-push 跑全部 bundle 的类型检查，「错误不在本次 diff」不是放行理由。
- **角色由账号白名单而非目录决定**：UI 账号进入任何目录仍是 UI 角色，只有进入正向白名单的
  Skill UI 路径才可写；研发不受路径限制但触达试点业务时执行五层检查。

## 证据

- 架构文档明确：ESLint overrides 和 `yarn governance:scan` 双层检查 direct bridge import；
  UI 路径白名单由 bundle-policy.js 机器执行，不靠口头约定。

## 怎么用

- 新建任何 UI-业务交互时，问「这个能力的 owner 是哪一层」，能力不存在就先建契约，不让 UI 越界补。
- 验收分层时，核实际 import 而非目录名或类名；`Service` / `Util` 命名不代表职责正确。
- 约束成本 < 破坏成本：提前在门禁里挡住比事后 review 高效得多。
- 个人前端项目可以用三层精简版：hooks（binding）/ services（IO）/ components（纯展示），用 `no-restricted-imports` 按目录强制。
- 规则化见 Rule `one-owner-layers`（agent-engineering 包）与 `ui-logic-layering`（frontend 包）。
