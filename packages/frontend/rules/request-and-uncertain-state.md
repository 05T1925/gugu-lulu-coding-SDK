---
id: request-and-uncertain-state
level: must
description: 前端发请求、处理提交/支付/下单这类关键动作或展示异步结果时读：统一请求封装、业务错误与网络错误分开、取消与过期响应、防重复提交、不确定状态要可恢复。
defaultVisibility: searchable
when:
  operations: [change-request, code-change]
  surfaces: [frontend, mobile]
phases: [design, implement, verify]
verification: [business-error, timeout, cancellation, duplicate-submit, uncertain-state]
metadata:
  activity: [design, implement, verify]
  platform: [web, android, ios]
  stack: [typescript, react-native, native-mobile]
  concern: [stability, api-contract]
  env: [any]
  purpose: [general]
---

# 请求契约与不确定状态

## Scope
- 前端/客户端的网络请求、提交类操作、异步结果展示。

## Required practices
- 复用项目的请求封装；处理业务错误、网络错误、超时、取消、过期响应（latest-wins：新请求发出后，旧请求的响应丢弃）。
- 提交类操作防重复：按钮置灰 + 幂等键；页面离开或组件卸载时取消进行中的请求。
- 关键动作（提交、支付）的结果有三态：成功 / 失败 / **未知**。未知时提供回查或重试路径，不当作失败也不当作成功。
- 加载、空、错误、未知四种状态都有界面。

## Forbidden practices
- 不新增绕过统一封装的裸请求。
- 不把 HTTP 成功当业务成功；不因前端状态直接假定下单/支付成功。
- 不隐藏不确定的结果。

## Verification
- 覆盖：成功、业务错误、超时、取消、重复点击、弱网、返回再进入、状态回查。

## Tool handoff
- 接口字段以后端契约为准；契约不清标 unresolved。

## Exceptions
无；例外必须说明依据和风险。
