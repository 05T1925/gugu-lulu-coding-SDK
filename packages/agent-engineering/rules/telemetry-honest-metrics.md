---
id: telemetry-honest-metrics
level: must
description: 给服务加指标、看板、埋点时读：有效样本上限不是 SLO、无法分类只报 unclassified 不归 hit、命中率分母写清、两层调用不相加、p50 与 p95 都要看；做延迟/成功率/缓存命中率看板时适用。
defaultVisibility: visible
when:
  operations: [measure, code-change]
  surfaces: [http, llm]
  effects: [cpu]
phases: [design, implement, verify]
verification: [denominator-stated, unknown-not-zero, two-layer-not-summed, p50-p95-present]
metadata:
  activity: [measure, implement]
  platform: [server]
  stack: [any]
  concern: [performance, stability, telemetry]
  env: [production]
  purpose: [general]
---

# telemetry-honest-metrics：指标要经得起误读

**根因**：一个看着合理但口径模糊的指标，会让团队做出错误决策。典型误读：「把异常样本截断成上限」看起来延迟很低；「未知归成 hit」把命中率虚高；「两层 finished 相加」把调用量翻倍。

## Scope
- 延迟分位、成功率、失败率、缓存命中率、调用量的看板/埋点定义与实现。

## Required practices

**定义三件事**：
- 每个耗时指标写清起点、终点、有效样本规则。
- 时间点不互换：`record_start`（真正启动）≠ `asr_start`（接受尝试），中间有初始化。
- 有效样本上限是「超限返回 NULL」，不是截断成上限、不是补零；排查长尾另查原始值。

**未知不猜**：
- 无法分类的返回报 `unclassified`，绝不默认归 hit 或 success。
- 批量命令（MGET 等）按每个槽位分别分类；空容器算 miss 而非异常。
- 未登记的查询方法只报 unclassified，不推断命中。

**分母写清**：
- 命中率标明分子分母：是客户端缓存查询命中率，不是服务端 keyspace 命中率，也不是 SDK 成功率。
- 批量按元素、其余按命令，面板显示口径。
- 空数据不为 100%，保持空值。

**分层不混**：
- 调用层（model）和传输层（model.http）各自统计，不相加当总量。
- 成功率分母排除 cancelled/rejected（那些不是失败，是用户主动终止）。
- 同一张看板里口径不同的计数（不同标记、不同分母）不直接相减或相除；一个标记被多条过滤路径复用时，它的占比不是其中任何一条路径的过滤率（一次误读：把旧门槛标记的零值比例当成「这部分流量没走模型」）。

**分位**：
- p50 和 p95 都展示；只看平均会掩盖长尾。
- 标注数据窗口；不同窗口的数值不能直接比较。

## Forbidden practices
- 把超限样本截断成上限值而非置空。
- 把无法分类的结果归入 hit 或 success。
- 命中率无分母说明。
- 把调用层的 finished 和传输层的 finished 相加当总调用量。
- 空数据补 100%。

## Verification
- 看板标注清晰的分母定义。
- 一个故意无法分类的返回在指标里显示为 unclassified，不是 hit。
- p95 随长尾变化，且和 p50 同时展示。

## Exceptions
- 纯业务计数器（如「用户点击次数」）分母是自然存在的，不需要额外的有效样本规则。
