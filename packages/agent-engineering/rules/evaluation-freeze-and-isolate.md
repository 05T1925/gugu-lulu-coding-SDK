---
id: evaluation-freeze-and-isolate
level: must
description: 做任何「新版本 vs 老版本」的评测、A/B 对照、模型或链路回归时读：输入与版本先冻成不可变标识，base/candidate 同输入隔离执行，observed 回答不当 baseline，四种通过条件分开报。
defaultVisibility: visible
when:
  operations: [measure, verify, design]
  surfaces: [llm, http]
  effects: [money]
phases: [design, verify]
verification: [sha-frozen, isolated-execution, observed-vs-baseline, four-gates-separated]
metadata:
  activity: [measure, verify]
  platform: [server]
  stack: [llm-agent]
  concern: [code-quality, stability]
  env: [test-env]
  purpose: [general]
---

# evaluation-freeze-and-isolate：没冻结就没法比

**根因**：评测得出的「变好了 / 变差了」如果没有冻结输入和版本，就不可复现。最常见的三种坏局：用分支名代替 SHA（分支会移动）、把线上历史回答当基线（依赖已经变了）、把流水线跑通当质量通过。

## Scope
- 新版本 vs 老版本的链路回归、模型替换、Prompt 改动、多仓联合变更的对照。

## Required practices

**冻结**：
- 所有相关仓的分支解析成完整 commit SHA，结果页展示实际 SHA。
- 数据集/采样版本带校验和；多轮顺序保留。
- 模型身份、参数、配置版本冻结在 run 记录里。

**隔离**：
- base/candidate 从同一初始状态进入两套独立环境，不写生产统计。
- 提交幂等（同一 submission 返回同一 run）；环境被占用明确失败，不覆盖。
- 每次重试留新 attempt，不盲目重发状态未知的任务。

**诚实对照**：
- 历史线上回答标为 `observed`，不当作 baseline。
- 外部依赖（检索、时间、价格）变化在报告中注明或固定。

**分开报告**：
- 流水线退出 / 协议完成 / 回答完整 / 质量通过，四个通过条件分别统计。
- 多轮「自生成历史」和「固定历史」两种模式分列。
- 录制流（工程回归）与真实模型（质量比较）分开。

## Forbidden practices
- 用分支名或 tag 当版本标识。
- 把 observed 回答直接当 candidate 的对照基线。
- 只看平均分不给逐条差异和证据。
- 用模拟完成状态代替真实执行结果。

## Verification
- 结果页能看到 base/candidate 的完整 SHA 且不同。
- 重复提交同一评测返回同一个 run id。
- 报告里有独立的四类通过条件和两种多轮模式。

## Exceptions
- 纯单元测试不需要冻结 SHA 和隔离环境——它们本来就不依赖外部状态。
