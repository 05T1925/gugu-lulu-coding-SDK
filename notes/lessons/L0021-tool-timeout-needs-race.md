---
id: L0021
title: 工具超时声明不等于超时执行——用 Promise.race 竞争
date: "2026-11-30"
kind: pitfall
tags: [agent, tool, timeout, contract]
source: 实习中的思考与整理（生产级 Agent 运行时代码阅读）
---

## 背景

给工具传了 `timeoutMs: 3000`，工具里也监听了 `signal`，但工具的某条分支忘记检查信号，整个 `execute` 卡住了 20 秒。

## 要点

- 工具**可以**忽略 `AbortSignal`（无论有意还是疏忽），超时就会失效
- 修法：在调用器层用 `Promise.race([tool.execute(...), abortRejectPromise])` 竞争；abort rejection 来自 `controller.signal`，这样超时是**外部切断**，不靠工具自觉
- 给工具传 signal 是对的，让它尽量快停；但不能以为传了就等于切断了

## 证据

- 本仓 `runtime/src/core/tools.mjs` 有 `Promise.race` 实现；`runtime/test/tools.test.mjs` 有「故意忽略 signal 的工具」断言它被切断的测试

## 怎么用

- 写调用器时：**先 race，再 signal**——race 是兜底，signal 是优化
- 审查别人的 Agent 框架时：找到工具超时的落点，如果只有 `signal` 没有 `race`，就是 finding
