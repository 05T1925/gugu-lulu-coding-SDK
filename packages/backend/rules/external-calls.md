---
id: external-calls
level: must
description: 新增或修改 HTTP/RPC/SDK 调用、对外协议或依赖时读：超时、错误映射、兼容、降级与重试的要求，以及哪些场景必须测。
defaultVisibility: searchable
when:
  operations: [call-external, change-contract, add-dependency]
phases: [design, implement, verify]
verification: [timeout, error-mapping, fallback, compatibility]
metadata:
  activity: [design, implement, verify]
  platform: [server]
  stack: [any]
  concern: [stability, api-contract]
  env: [any]
  purpose: [general]
---

# 外部调用与容错

## Scope
- 新增或修改 HTTP、RPC、SDK、消息协议、第三方依赖调用。

## Required practices
- 每个外部调用都有明确的超时（连接 + 读取），并且小于调用方自身的超时预算。
- 区分传输成功和业务成功：校验业务码和返回数据，再当作成功。
- 定义错误映射：下游的哪些错误转成什么、对上游暴露什么；不透传下游原始异常和内部信息。
- 只对**幂等**的操作自动重试，重试有次数上限和退避；写操作重试前要有幂等键。
- 定义降级：下游不可用时返回什么、是否可接受；降级要可观测（日志/指标）。
- 协议变更保持向后兼容：只加可选字段；删改字段先标废弃一个版本。

## Forbidden practices
- 不把 HTTP 200 / RPC 成功当成业务成功。
- 不对未知副作用的写操作自动重放。
- 不用空值、默认值伪装成功。
- 不在持有锁或数据库事务内做外部调用。

## Verification
- 覆盖：正常、空响应、业务错误码、超时、限流、下游不可用、新老版本兼容。

## Tool handoff
- 契约变更同时更新接口文档或 schema；高风险用 `dual-review`。

## Exceptions
无；例外必须说明依据、风险、回滚方式并取得人工确认。
