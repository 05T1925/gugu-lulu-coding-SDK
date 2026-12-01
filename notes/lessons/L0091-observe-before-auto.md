---
id: L0091
title: 自主动作按 off→observe→auto 逐级放开
date: "2026-12-01"
kind: pattern
tags: [agent, safety, automation]
source: 实习中的思考与整理（一篇长期运行研发 Agent 的设计解读）
---

## 背景

一个长期运行、自动响应 Issue/PR/CI 的研发 Agent，自主动作不是一次性放开的，而是每类动作走三档：
off（不做）→ observe（只记录准备执行的动作，人看）→ auto（自动执行）。

## 要点

- observe 阶段的记录就是证据：它准备做的事有多少是对的，再决定放不放到 auto。
- 区分四类：允许接入的来源、允许自动执行的动作、需要人确认的动作、只记录不执行的动作。
- 外部事件先进任务再进模型：来源、关联、价值、是否允许触发，由程序先过滤。
- Agent 越主动越要控制噪音：只在需要人行动或有结果时通知，默认安静。

## 证据

- 设计解读的「核心判断」与「取舍」两节。

## 怎么用

- 给自己的自动化加新动作时，先上 observe 跑一段时间。详见 agent-runtime 包文档 `long-running-dev-agent.md`。
