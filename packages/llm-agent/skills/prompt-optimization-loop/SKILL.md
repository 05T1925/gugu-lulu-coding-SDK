---
name: prompt-optimization-loop
description: 用失败样本驱动、可自动迭代地优化分类/审核/抽取类 Prompt 时使用：基线先评、失败样本归因、按固定改写手法生成候选、验证集选优、反思防过拟合与 Prompt 膨胀、留出集终评、每步可断点续跑、调用有预算、人工复核后才采纳。适用于「帮我调这个 Prompt 的准确率」「做一个 Prompt 自动调优」。离线评测体系本身见 Skill `llm-evaluation`，Prompt 的版本与哈希管理见 Rule `prompt-assets`。
defaultVisibility: visible
metadata:
  activity: [design, implement, measure]
  platform: [server, cli]
  stack: [python, llm-agent]
  concern: [experiment, code-quality]
  env: [local, test-env]
  purpose: [flow]
---

# prompt-optimization-loop：失败样本驱动的 Prompt 迭代

适合有明确标签、能算 P/R/F1 的任务（审核、分类、抽取、路由）。
开放式生成任务先把评价口径定下来（见 `llm-evaluation`），否则这个循环没有方向。

## 1. 数据切三份，切完冻结

| 集合 | 用途 | 规则 |
|---|---|---|
| train | 找失败样本、做归因 | 只有它可以被「看」 |
| validation | 每轮候选选优 | 不参与归因 |
| holdout | 最后一次性终评 | 迭代全程不看，只在结束时跑一次 |

切分按样本 ID 固定并记录版本。迭代中途不加数据；要加就开新任务。

## 2. 单轮流程

```text
① 评测当前基线（第 0 版永远保留，不被覆盖）
② 取失败样本（FP + FN）；没有失败样本就停
③ 挑有代表性的失败样本，控制分析规模
④ 归因：按语义把失败分组，参考跨任务的失败记忆
⑤ 为每组选改写手法（见下表），生成 N 个有差异的候选
⑥ 候选在 validation 上批量评测
⑦ 裁判对比候选与基线，选出 winner，或判定「没有提升」
⑧ 反思：对比历史 delta，判断过拟合 / 膨胀 / 收益递减 → stop / compress / continue
```

- 本轮没有采纳新版本 → 提前停止。
- 每一步落检查点，暂停后从未完成的步骤续跑，不重复花调用额度。
- 每轮的 delta 写进失败记忆（有效 / 无效的改法都记），下轮归因时参考。

**改写手法**（限定词表，便于追踪哪种改法有效）：

| 手法 | 用于 |
|---|---|
| clarify_boundary | 两类边界模糊、互相误判 |
| add_exemption | 某类合法情况被误伤（FP） |
| tighten_rule | 某类违规被放过（FN） |
| add_example | 规则写清了但模型仍理解偏 |
| reorder_priority | 多条规则冲突时优先级不对 |
| normalize_output | 输出格式不稳导致解析失败 |

## 3. 防过拟合和膨胀

- 只在 train 上归因，只在 validation 上选优，只在 holdout 上报最终数字。
- 每轮记录 Prompt 长度；长度涨了而指标几乎没动，判膨胀，触发压缩或停止。
- 连续两轮提升小于噪声（同一 Prompt 多跑几次的波动）就停。
- 改写尽量是**结构化增量**（改哪一条、加哪一条），保留逐行 diff，方便人工复核。

## 4. 工程约束

- **预算**：每个任务设模型调用次数和 token 上限，记账；超限进入暂停，不自动续费（见 Rule `llm-cost-guard`）。
- **并发**：任务级租约（lease token + 过期时间），多实例不会同时跑同一个任务；租约丢失立即让出。
- **隔离**：每个任务的样本、候选、评测结果、调用日志独立存储，不和线上 Prompt 共用表。
- **失败**：模型调用失败或超限 → 任务暂停或失败，保留已有结果，不影响其他任务。

## 5. 采纳

- 自动循环只产出候选，**人工复核后**才发布新版本：看 diff、看新增误判的样本、看 holdout 结果。
- 发布走 Prompt 资产的版本管理（Rule `prompt-assets`），保留回滚到上一版的能力。

## 检查清单
- [ ] 三份数据切分固定、有版本，holdout 迭代中未被使用
- [ ] 基线第 0 版保留
- [ ] 每轮记录手法、delta、Prompt 长度
- [ ] 有停止条件：无失败样本 / 本轮未采纳 / 提升小于噪声 / 判定膨胀 / 预算用完
- [ ] 采纳经过人工复核，有回滚
