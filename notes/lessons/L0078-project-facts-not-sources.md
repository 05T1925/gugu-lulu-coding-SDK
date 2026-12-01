---
id: L0078
title: 动态上下文只给模型事实，不给采集来源
date: "2026-12-01"
kind: pitfall
tags: [llm, prompt, context]
source: 实习中的思考与整理（一个对话 Agent 的运行时上下文设计）
---

## 背景

对话 Agent 的位置信息带着 `source=user_entered`、`precision=user_description` 一起发给模型，
全局规则里还写着「用户自填」。模型把它理解成个人资料，开始在回答里加无关的免责声明。

## 要点

- 只投影事实和可用状态（当前地点、unknown/unavailable）；采集来源、内部错误、实现细节留在宿主。
- diff 比较模型看到的投影：来源实现变了但事实没变，不追加。
- 动态事实用带类型的提醒块追加到用户消息，system 保持稳定，提示缓存才能命中。
- 图片原图不留在历史里，只留「该轮提供过图片」，免得模型以为还能看到。

## 证据

- 设计文档「位置事实与采集来源分离」一节及上线后的真实对话验收记录。

## 怎么用

- 对照 Rule `runtime-context-projection`。
