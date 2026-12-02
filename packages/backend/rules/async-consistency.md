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
- **涉及资金、资源、外部容量的长任务分账记**：钱、内部资源计数、供应商在途数各记一本，任何一本不由另一本推出。流程是估算 → 用户确认上限 → 预留 → 执行 → 按实际结算 → 释放差额；预留、业务状态变更和待发事件（outbox）同一事务提交，外部请求不在事务内、不持锁调用。供应商结果未知时保持预留，直到查询或人工对账，不提前释放也不重扣。
- **取消顺序**：停止新派发 → 取消可取消的子任务 → 等不可取消的到终态 → 结算已消耗 → 释放剩余。准入拿不到名额时返回等待状态和重试时间，不排队占连接。
- 定时任务分批处理、有上限、可中断续跑；多实例下不重复执行。
- 关键节点打日志和指标：发送失败、消费失败、积压、死信。
- **增量同步的游标与水位**：续拉用的水位按处理时刻（或「该对象当前最大标记 + 1」）推进，不用事件自带的时间，否则积压后晚到的事件会落在客户端水位之前被永久漏掉；带过滤的分页用过滤前那一批的最后一条推进游标，整批被过滤也要前进；写明边界是 `>` 还是 `≥`，同一时间戳多条时用单调序号（见经验卡 L0111）。

## Forbidden practices
- 不吞掉消费失败；不无限扫描全表。
- 不用「异步成功」掩盖主业务不一致。
- 发送失败如果不影响主流程，可以只记日志，但必须可观测、可补偿。

## Verification
- 覆盖：重复消费、乱序、消费失败重试、进死信、补偿重放、批量边界。
- 有增量同步或分页时再覆盖：事件积压后晚到、整批被过滤、同一时间戳多条。

## Tool handoff
- 消费逻辑的幂等要求见 `state-and-idempotency`。

## Exceptions
无；例外必须说明依据、风险和回滚方式。
