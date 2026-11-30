---
id: scorer-integrity
level: must
description: 写或审评分器、LLM 裁判、Agent 评测规则、训练 reward 时读：判定用三值（通过/不通过/不可评估），裁判失败单独记状态并设覆盖率硬门，禁止随机兜底和把故障映射成语义标签，机评结果不可变、人工复检追加，量纲先归一再汇总。
defaultVisibility: visible
when:
  operations: [code-change, design]
  surfaces: [llm]
  effects: [none]
phases: [design, implement, verify]
verification: [three-valued-verdict, judge-failure-separate, coverage-gate, scorer-regression-cases]
metadata:
  activity: [measure, verify, design]
  platform: [server]
  stack: [python, java, llm-agent]
  concern: [code-quality, stability]
  env: [test-env]
  purpose: [general]
---

# scorer-integrity：评分器先别给自己送分

**根因**：评测分数里混进了「评分器自己的故障」。常见送分方式：
- 解析失败时随机选一个选项——四选一 / 二选一的题会白送 25%–50% 正确率；
- 裁判调用失败被映射成某个语义标签（如「不确定」），而这个标签在某些基准里恰好算对；
- 列表型主指标缺一项时静默跳过，权重悄悄变了；
- 「越低越好」的指标（如错误率）没换算方向和量纲就进了总榜。

本规则是 `telemetry-honest-metrics`（unknown 不归 hit）在评测/训练评分上的落地。

## Scope
- 离线评测评分器、LLM-as-judge、Agent 轨迹规则、RL reward 函数、评测平台的聚合层。

## Required practices

**三值判定**：
- 每条断言只产出 `PASS` / `FAIL` / `NOT_EVALUABLE`。
- 轨迹不完整时：命中调用足以证明「调用过」；没命中则判不可评估，不判「未调用」。
- 失败的调用只证明「尝试过」；要求成功时，状态未知不能因为「没报错」就推断成功。
- 模型自己声称的结果，永远不当作工具结果。

**故障与质量分开**：
- 区分三类失败：模型输出失败（合法低分）、裁判失败、基础设施失败。后两类记独立状态（如 `judge_failed`），不进质量分。
- 设覆盖率硬门：被剔除样本比例超过阈值（例如 5%）时，整个评测集判失败，而不是用剩下的样本出分。
- RL reward 同理：合法低分、故障（记 null）、不适用三者分开；不用 0 填故障。

**证据与版本**：
- 裁判基于冻结的完整证据评分；原始内容缺失时显式报错，不用预览/截断版兜底。
- 用例（事实 + 断言）与评分口径（Rubric、Judge、权重）分开版本化；改口径只重新打分，不重跑任务。
- 机评结果不可变；人工改判以追加事件记录，报告读「有效结果视图」。
- 用已保存的裁判返回重算公式 ≠ 重新调用裁判；后者是一次新评测，要重新校准。

**汇总**：
- 先把方向和量纲统一（越低越好的先换算），再加权；缺项时报缺失，不静默改权重。
- 外部模型裁判的结果和确定性指标分榜展示。

## Forbidden practices
- 解析失败时 `random.choice` 或默认选第一个。
- 把调用异常映射成任何可能被计分的标签。
- 剔除失败样本后只报通过率、不报剔除率。
- 后处理清洗规则只对部分模型生效，或替换掉官方口径（应单列为诊断口径）。

## Verification
- 每个评分器至少有四类回归用例：空输出、非法格式、解释文本里出现多个选项字母、裁判调用失败。
- 裁判失败用例断言结果为 `judge_failed` 且不进分母；剔除率超过阈值时整体判失败。
- 报告同时给出：样本总数、可评估数、各类失败数、剔除率。
