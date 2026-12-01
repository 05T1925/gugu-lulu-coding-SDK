---
id: L0096
title: AI 按最新版本写代码，运行时却有版本上限
date: "2026-12-01"
kind: pitfall
tags: [react-native, client, ai-coding]
source: 实习中的思考与整理（一个直播 RN 仓库的踩坑记录）
---

## 背景

宿主是从 React Native 0.62.2 改造来的。AI 照最新版 RN 文档写的代码——`gap` 样式、`Pressable`、`useWindowDimensions`、把 `pointerEvents` 写进 style——都能过类型检查，运行时却崩溃或和宿主表现不一致。

## 要点

- AI 默认按最新版本的文档和习惯写代码；运行时有版本上限时，它不知道。
- 类型定义往往比运行时新，类型检查通过证明不了能跑。
- 仓库要写清版本上限和已知不可用的 API；清单外的 API 先查对应版本文档或仓库已有用法，确认不了就不用。
- 踩坑记录只收有可核验依据的条目。

## 证据

- 踩坑记录「平台兼容性」一节的对照表。

## 怎么用

- 已写进 Rule `client-release-safety`；给项目写 AGENTS.md 时写版本上限，见 Skill `project-harness`。
