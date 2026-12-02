---
id: llm-cost-guard
level: must
description: 写任何会自动调用大模型的代码（定时扫描、异步任务、消息消费、Agent 循环、批量处理）或设计长上下文 Agent 时读：自动调用路径必须有调用次数与重试上限、只扫可推进的状态、调用量与 token 有指标和告警；system 前缀保持稳定以命中提示缓存，缓存命中率当核心指标；大块数据落盘只回引用。
defaultVisibility: visible
when:
  operations: [code-change, design]
  surfaces: [llm]
  effects: [money]
phases: [design, implement, review]
verification: [retry-capped, eligible-state-scan, usage-metrics-alarmed, stable-prefix, cache-hit-tracked]
metadata:
  activity: [design, implement, review, measure]
  platform: [server]
  stack: [java, python, node, llm-agent]
  concern: [performance, stability, telemetry]
  env: [any]
  purpose: [general]
---

# llm-cost-guard：每一次自动调用模型都要有上限、有账本

**根因（真实案例）**：一个知识库服务用定时任务扫描「摘要未生成」的分片去调模型；
某次写库失败让分片状态永远推进不了，任务每轮都把它扫出来再调一次模型——
没有重试上限、没有调用量指标，发现时调用量已远超预算，而且没有日志能实锤原因。

## Scope
- 所有不是用户当场触发、而是代码自动触发的模型调用。
- 多轮 Agent、长上下文任务的提示组织方式。

## Required practices

**自动调用有界**
- 每个对象有调用/重试计数，超过上限标 `FAILED` 并停止，不再被扫描。
- 扫描条件只取「可推进」的状态：过滤已删除、已失败、父对象不可用的记录。
- 状态更新失败要记日志并计数——「调用成功但写回失败」正是死循环的入口。
- 梳理系统里所有自动调用点，列清单；新增自动调用点要过评审。

**有账本、有告警**
- 按调用点记录调用次数、输入/输出 token、耗时；配大盘与阈值告警（日环比、单对象调用次数）。
- 成本指标与业务产出一起看：调用量涨而产出不涨就是异常。

**提示缓存（多轮 Agent 的第一大成本项）**
- 多轮任务每轮都会重发完整前缀；前缀稳定才能命中缓存。
- system prompt 分「稳定头部」与「动态尾部」，在边界处显式标注缓存断点；同一任务的多轮循环里，第二个断点打在最后一条用户消息上，复用长输入（文档、附件）；
  时间、trace ID、当前状态这类动态信息放进 user 消息，不进 system。
- 使用显式缓存协议的模型，要确认缓存标记在网关/代理链路上**真的透传**到了模型侧——
  兼容协议层可能把它丢掉，表现为命中率接近 0。
- 缓存命中率是核心监控指标；写入有溢价，只对「短时间内会被多次复用」的前缀打断点。
- 动态上下文怎么追加而不打掉前缀，见 Rule `runtime-context-projection`。

**系统提示有准入，不只做一次瘦身**
- 一个分析 Agent 的系统提示到了 200k+ token，首 token 耗时因此超标数倍；瘦身后一周内又被新增内容吃回去。
- 系统提示和工具定义的大小要有监控和增长预警；新增内容走评审，能按需加载的领域知识不常驻。
- 删冗余指令可以，领域知识（表结构、口径、规则）不能硬砍，改成按需加载。

**大块数据不进对话历史**
- 查询结果、清洗后的数据、工具大返回值写文件，对话里只留路径和摘要；
  否则后续每一轮都在为它重复付费。

## Forbidden practices
- 「失败了下轮再扫」而没有次数上限。
- 只在月底看账单。
- 在 system prompt 里拼时间戳、请求 ID 或每轮变化的状态。

## Verification
- 用例：模拟写回失败，同一对象的模型调用次数不超过上限，且状态终止。
- 指标：每个自动调用点在看板上有次数与 token 曲线和告警。
- 抽样检查实际发给模型的请求：前缀在多轮之间字节一致，缓存命中率非零。

## Tool handoff
- 上下文与外部记忆：Skill `context-window-management`。
- 分析类 Skill 的省 token 架构：Skill `analysis-skill-architecture`。
- 循环与超时上限：Rule `bounded-execution`。

## Exceptions
- 一次性离线评测脚本可以不接告警，但仍要有总调用上限。
