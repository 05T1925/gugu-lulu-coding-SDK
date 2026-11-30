---
id: state-and-idempotency
level: must
description: 改写接口、状态流转、回调、并发写、重试或涉及金额/库存/权益时读：状态迁移、幂等键、版本条件和必须覆盖的重复、并发、乱序场景。
defaultVisibility: searchable
when:
  operations: [write-api, consume-message, concurrent-write, callback]
phases: [design, verify]
verification: [state-transition, idempotency, concurrency, retry-order]
metadata:
  activity: [design, implement, verify]
  platform: [server]
  stack: [any]
  concern: [stability]
  env: [any]
  purpose: [general]
---

# 状态与幂等

## Scope
- 写接口、状态字段的更新、回调处理、消息消费、重试、并发写；尤其是金额、库存、权益、订单/支付状态。

## Required practices
- 写清状态迁移图：哪些状态能到哪些状态，非法迁移怎么处理。
- 每个写入口有稳定的幂等键（业务单号、请求 ID），重复请求返回第一次的结果。
- 更新带条件（版本号或前置状态），并**检查影响行数**：0 行说明冲突或重复，要显式处理。
- 金额用整数最小单位或定点数；明确精度和舍入规则。

## Forbidden practices
- 不无条件覆盖状态、金额、库存或版本。
- 不只靠进程内锁保证并发安全（多实例下无效）。
- 不无限重放失败的消息或请求。

## Verification
- 覆盖：重复请求、并发写同一记录、乱序回调、版本过期、0 行更新、重启后重试、重试耗尽。

## Tool handoff
- 涉及金额/权益的改动用 `dual-review`；方案取舍记进决策账本。

## Exceptions
无；例外必须说明依据、风险、回滚方式并取得人工确认。
