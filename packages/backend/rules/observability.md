---
id: observability
level: should
description: 写或改服务端业务逻辑时读：日志要能把一条请求串起来、异常要带堆栈、指标统一封装、日志里不出现敏感信息。
defaultVisibility: searchable
when:
  operations: [code-change]
  platforms: [server]
phases: [implement, verify]
verification: [log-chain, error-log]
metadata:
  activity: [implement]
  platform: [server]
  stack: [any]
  concern: [telemetry]
  env: [any]
  purpose: [general]
---

# 日志与可观测

## Scope
- 服务端业务代码的新增和修改。

## Required practices
- 入口记录关键入参（脱敏），出口记录结果；外部调用记录发起和结果、耗时，两条能对上。
- 日志格式：`[级别] 模块.方法 - 动作: key=value`，带请求 ID / trace ID。
- catch 块记录完整异常和堆栈（`log.error("...", e)`），说明上下文。
- 指标（耗时、成功率、错误数）通过统一的工具类上报，命名空间集中定义，不在业务代码里散写。
- 重试、降级、熔断触发时记录原因和次数。

## Forbidden practices
- 不打印凭证、token、完整用户信息、完整业务对象。
- 不在高频循环里逐条打日志（记录总数）。
- 不用 `print` / `System.out` 代替日志框架。
- 不写空的 catch；确需忽略时注释写明吞掉了什么、为什么没有别的路径会受影响。

## Verification
- 本地或测试环境跑一次关键路径，日志能把请求从入口串到出口。

## Tool handoff
- 日志格式细节见 `dev-loop` 的 references/logging.md。

## Exceptions
无。
