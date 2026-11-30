---
id: L0004
title: 有副作用的操作用 plan/execute/resume 加计划指纹
date: "2026-11-30"
kind: pattern
tags: [safety, ops, agent]
source: 实习中的思考与整理（研发平台的统一操作协议）
---

## 背景

让 Agent 操作研发平台（建 MR、部署、建测试环境）时，用一套统一协议防止误操作和重复提交。

## 要点

- plan：只读，核对身份、能力、目标、远端状态、参数，生成计划和指纹
- execute：执行前把以上项**全部重核一遍**，指纹一致才写，且**最多写一次**
- resume：只拿已有的资源 ID 去读，绝不重提交
- 状态只用六个值：ready / verified / submitted / uncertain / blocked / failed；没有回验证据不能叫 verified
- uncertain 之后不自动重试，先查资源是否已存在（「断线先查账」）
- 生产、force、cancel、retry 是提升操作，每次都要新的、精确到参数的授权；不自动合并 MR
- 一条能力只走一条登记过的路径，失败就报失败，不换 curl 加 Cookie 去绕

## 证据

- 已实现为本仓 `wskill/evidence.py`，测试见 `tests/test_evidence.py`

## 怎么用

- 写任何会改远端状态的脚本时，用 `wskill.evidence` 的 `plan` / `execute` / `resume`
- 让 Agent 做这类操作时，要求它先给出 plan 再等确认
