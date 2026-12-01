---
id: batch-external-writes
level: must
description: 写「确认后批量对外部系统执行写操作」的功能（批量创建/撤销活动、批量托管、批量发布、批量下发配置、批量调用下游写接口）时读：确认即冻结执行范围，逐项记执行账本，只重试明确失败的项，成功的不重建，结果未知只回查或转人工；调用返回成功和独立回查确认生效是两个状态；全部项成功才显示整体成功；单项失败不拖垮整批但必须可见。
defaultVisibility: visible
when:
  operations: [write-api, batch-operation, call-external]
  effects: [data, money, user-facing]
phases: [design, implement, review]
verification: [frozen-scope, per-item-ledger, retry-failed-only, delivery-vs-confirmation, aggregate-gate]
metadata:
  activity: [design, implement, review]
  platform: [server]
  stack: [java, python, node, go]
  concern: [stability, api-contract]
  env: [test-env, production]
  purpose: [general]
---

# batch-external-writes：批量写外部系统，按项记账、按项重试

**为什么**：两个真实案例。
- 一个批量创建活动的任务，商品池里有几个商品已下架，查询返回空，代码没做兼容，
  **整批**产出失败；而且没有产出校验和报警，第二天才发现。
- 一个批量托管的设计把「下游接口返回成功」直接当成「已生效」；后来发现下游异步处理，
  有一部分其实没生效，界面却已经显示「托管中」。

## Scope
- 用户或系统确认一个范围后，对多个对象逐个调用外部写接口的功能。
- 不涵盖单次写调用（见 Rule `unknown-outcome-reconcile`）和自动删除类维护任务（见 Skill `safe-batch-cleanup`）。

## Required practices

**确认即冻结**
- 确认那一刻冻结：执行对象清单、使用的方案/配置版本、每项的参数。执行中不再重新计算范围。
- 执行后不允许「原地重新生成」整批；要改就发起新批次，旧批次历史保留。

**逐项账本**
- 每一项有独立的执行记录：请求、响应、时间、attempt 序号；每次调用或回查追加一行，不覆盖。
- 两个状态分开存：
  - `delivery`：调用的结果（成功受理 / 明确失败 / 结果未知）；
  - `confirmation`：独立回查得到的生效状态（已生效 / 未生效 / 待确认）。
  调用返回成功**不**自动标记已生效。
- 幂等键包含动作类型（如创建和撤销是两条记录），同一对象的不同动作不互相覆盖。

**重试与未知**
- 只重试明确失败的项；成功的项绝不再次创建。
- 结果未知的项只回查或转人工，不重发（细则见 Rule `unknown-outcome-reconcile`）。
- 单项查询失败、对象已失效（下架、删除）时局部跳过并记录原因，不阻断其他项。

**整体状态**
- 冻结范围内**全部**项确认生效，才显示整体「已生效」；否则显示「部分完成 N/M」并列出未完成项。
- 批量产出要有结果校验和报警（例如产出数为 0 或明显少于输入数）。

**事务与审计**
- 先在事务内落「批次 + 各项待执行」记录，事务提交后再异步执行远端调用（不在事务内调远端，见 Rule `external-calls`）。
- 写操作记审计；读详情、翻页、回查不写人工审计。

## Forbidden practices
- 整批失败后「全部重来」。
- 把受理成功当成生效。
- 一个对象异常让整批中断，且没有逐项结果可查。
- 执行过程中按最新数据重新计算范围。

## Verification
- 用例：部分项失败、部分项结果未知、某项对象中途失效、受理成功但回查未生效、重复点击重试。
- 断言：成功项只被创建一次；整体状态在未全部确认前不显示成功；账本能回答每一项发生了什么。

## Tool handoff
- 单次非幂等写：Rule `unknown-outcome-reconcile`。
- 状态迁移与幂等键：Rule `state-and-idempotency`。

## Exceptions
- 下游只提供同步强一致接口、且返回成功即已生效（有文档或回查证明）时，confirmation 可以和 delivery 合并，但要写明依据。
