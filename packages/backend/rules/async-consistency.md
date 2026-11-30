---
id: async-consistency
level: should
description: 生产或消费消息、写定时任务、做补偿或数据同步时读：投递语义、幂等消费、重试与死信、补偿和可观测的要求。
defaultVisibility: searchable
when:
  operations: [produce-message, consume-message, scheduled-job, data-sync, compensate]
requires: [state-and-idempotency]
phases: [design, verify]
verification: [duplicate-consume, retry, dead-letter, replay]
metadata:
  activity: [design, implement, verify]
  platform: [server]
  stack: [any]
  concern: [stability]
  env: [any]
  purpose: [general]
---

# 消息与异步一致性

## Scope
- 消息生产/消费、定时任务、补偿、数据同步、最终一致性流程。

## Required practices
- 按「至少一次」投递设计：消费者幂等（唯一键或去重表）。
- 写清触发条件、重试策略（次数、间隔）、死信去向和人工处理方式。
- 主业务和发消息的一致性要有方案（本地消息表、事务消息或可接受的补偿）。
- 消息体带版本号或时间戳，乱序时能判断新旧。
- 定时任务分批处理、有上限、可中断续跑；多实例下不重复执行。
- 关键节点打日志和指标：发送失败、消费失败、积压、死信。

## Forbidden practices
- 不吞掉消费失败；不无限扫描全表。
- 不用「异步成功」掩盖主业务不一致。
- 发送失败如果不影响主流程，可以只记日志，但必须可观测、可补偿。

## Verification
- 覆盖：重复消费、乱序、消费失败重试、进死信、补偿重放、批量边界。

## Tool handoff
- 消费逻辑的幂等要求见 `state-and-idempotency`。

## Exceptions
无；例外必须说明依据、风险和回滚方式。
