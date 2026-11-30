---
id: L0003
title: 声明式契约必须由运行时执行
date: "2026-11-30"
kind: pitfall
tags: [agent, skill, contract]
source: 实习中的思考与整理（阅读某 Agent 服务源码）
---

## 背景

一个 Agent 服务用 SKILL.md 的 frontmatter 声明每个工具的 `input_schema`（含 `maximum: 100`）、`timeout_ms`、`concurrency`。

## 要点

- 读调用器源码发现：它只按 entrypoint 调用 handler，**没有**做 schema 校验、超时取消和并发限流
- 结果：有两条编排流程给 `top_k` 传了 300，超过声明的上限，没有任何报错
- 声明只是注释，除非有代码在调用路径上强制执行它
- 修法：调用器统一做三件事——`jsonschema` 校验入参，`asyncio.wait_for` 套超时，按工具名维护 `Semaphore` 限并发；再加一个测试，断言越界入参会被拒绝

## 证据

- 当时读到的调用器只有几十行，没有 jsonschema / timeout / semaphore 相关代码；两条 workflow 的参数值与声明不符（已逐行核对）

## 怎么用

- 设计任何「声明式配置」（schema、限流、超时、权限）时，同时写出**执行它的代码**和**证明它生效的测试**
- 审查别人的声明式系统时，先找执行点，找不到就是一个 finding
