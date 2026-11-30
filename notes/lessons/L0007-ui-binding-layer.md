---
id: L0007
title: UI 层只消费 binding，不直连 store 和 bridge
date: "2026-11-30"
kind: pattern
tags: [frontend, architecture]
source: 实习中的思考与整理（某 React Native 聊天模块的分层规范）
---

## 背景

一个 RN 模块让设计同学（借助 AI）直接改 UI 代码，研发维护逻辑。为了不让 UI 改动破坏业务逻辑，做了严格分层。

## 要点

- 五层：model（只读类型）→ store（选择、转换）→ controller（对外只暴露 `useXxxBinding()`）→ adapter（原生桥、网络）→ ui
- UI 禁止：import store/slice/API/bridge、`useState`/`useReducer` 存业务状态、`setXState`、`eslint-disable` 绕过
- actions 用事件语义（`onRetry`），不暴露 `setLoading`
- UI 缺能力时输出「待补充契约」（State / Action 的名称、类型、场景、边界），研发按 model → store → controller 补齐后交付「已交付契约」并附验证命令
- 靠 ESLint overrides + 自写扫描脚本 + pre-commit 三层强制，而不是靠自觉
- pre-push 跑**全部 bundle** 的类型检查，「错误不在本次 diff」不是放行理由

## 证据

- 规范来自该模块的根 AGENTS.md 与 Skill 目录下的分层规则【架构已阅读，未亲自改过】

## 怎么用

- 个人前端项目可以照搬三层精简版：hooks（binding）/ services（IO）/ components（纯展示）
- 用 `no-restricted-imports` 按目录强制
