---
id: external-calls
level: must
description: 新增或修改 HTTP/RPC/SDK 调用、对外协议或依赖时读：超时、错误映射、兼容、降级与重试的要求，主备切换只认可恢复的错误且最多一次、前提不满足时不静默扩大范围，以及哪些场景必须测。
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
- 只对**幂等**的操作自动重试，重试有次数上限和带随机抖动的退避；写操作重试前要有幂等键。
- 重试只在调用链的一层做：每层各重试几次会相乘（三层各三次就是数十倍），下游一慢，重试把它压得更慢。选定重试层（通常是任务层或最外层调用方）后，其余层只把可重试的错误分类透传上去，不各自叠加立即重试（见经验卡 L0070 的媒体入库方案）。
- 定义降级：下游不可用时返回什么、是否可接受；降级要可观测（日志/指标）。
- 切到备用下游只对「换一个能好」的错误（超时、下游故障、限流、额度耗尽）；参数错误、无权限、资源不存在不切。切换策略在请求或任务创建时冻结，最多切一次，主请求结果未知时不再重发主请求；结果里返回实际走了哪条路（见 Skill `runtime-stability-governor` 第 9 节）。
- 协议变更保持向后兼容：只加可选字段；删改字段先标废弃一个版本。

## Forbidden practices
- 不把 HTTP 200 / RPC 成功当成业务成功。
- 不对未知副作用的写操作自动重放。
- 不用空值、默认值伪装成功。
- 不在前提不满足时静默扩大范围：增量缺基线、过滤条件为空、选择器解析失败时报错，不回退成全量（见经验卡 L0134）。
- 不在配置的地址缺失或非法时静默改用旧地址；明确返回配置错误。
- 不在持有锁或数据库事务内做外部调用。

## Verification
- 覆盖：正常、空响应、业务错误码、超时、限流、下游不可用、新老版本兼容。
- 画出调用链，列出每一层的重试次数；对下游注入一次延迟，观察总请求量是否上升——上升说明重试已在放大。
- 有备用下游时再覆盖：主正常不切、主失败切备、备用也失败不循环、不可恢复的错误不切；断言实际调用顺序与次数。

## Tool handoff
- 契约变更同时更新接口文档或 schema；高风险用 `dual-review`。

## Exceptions
无；例外必须说明依据、风险、回滚方式并取得人工确认。
