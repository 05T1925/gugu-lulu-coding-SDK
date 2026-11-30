---
id: L0019
title: 决策记录必须写备选方案和为什么没选
date: "2026-11-30"
kind: rule
tags: [design, documentation]
source: 实习中的思考与整理（开源 Agent 框架的 Agent Note 规范、决策账本做法）
---

## 背景

代码和文档说得清「是什么」，说不清「为什么」和「放弃了什么」。没记下放弃理由的决定，会被一次次重新争论；Agent 尤其容易提出「我们为什么不换成 X」。

## 要点

- 决策记录（ADR 变体）必有：Problem、Decision（或 Proposal）、**Alternatives considered**、Consequences。备选只记真实考虑过的，不编造。
- 路径编码状态和类别：`{proposed|implemented|rejected}/{feature|bug-fix|simplification|architecture|process|testing}/日期-主题.md`。
- implemented 的记录随代码保持最新（路径、名字等事实），但**不把旧决定改成相反的决定**——被推翻就新写一条，互相链接。
- 任务中的小判断用追加式的决策账本：一行一条、只追加、纠正用 supersedes；reason 只写可辩护的理由，不写推理过程；动作执行前先落盘。

## 证据

- 本仓 Skill `agent-note` 和 `wskill decide` 分别实现两种粒度。

## 怎么用

- 写方案时，备选方案那一节先写——写不出来说明还没认真比较过。
