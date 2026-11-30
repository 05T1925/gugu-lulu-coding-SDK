---
id: L0014
title: 上下文是预算：按包安装加可见性，没装的不进上下文
date: "2026-11-30"
kind: pattern
tags: [agent, context, harness]
source: 实习中的思考与整理（AI 工作台的包化改造）
---

## 背景

一个 AI 工作台的第一版按分组建分支组织能力：每个组一条分支，组的 Skill、文档、规则都在自己的分支上。组越多分支越碎，同一份能力在几条分支上各改各的；而且只能控制 Skill 可见性，文档和规则会全量进上下文。

## 要点

- 改成**一条主线 + 包**：底座管机制，包管内容；「在哪条分支上」变成「装了哪些包」。
- 每份物料两个选择：include（装不装）+ visibility（visible 进入口和索引 / searchable 只能搜到 / hidden 都不出现）。
- 项目默认层 + 个人覆盖层，逐项合并；单项优先于包级。
- 生成 Agent 实际读的文件（Skill 副本、规则索引、包说明拼接），而不是让 Agent 自己去翻目录。
- 「零注入」场景：不改选择，但 Skill 只能手动调用、不生成索引——想让 Agent 安静一点时用。

## 证据

- 已实现为本仓的 `wskill apply / config / scene`，测试见 `tests/test_config_projection.py`。

## 怎么用

- 物料超过二三十份时，默认 searchable，只有每次都需要的才 visible。
- 包说明只写别处没有的几条约定，越短越好——它进每一个会话。
