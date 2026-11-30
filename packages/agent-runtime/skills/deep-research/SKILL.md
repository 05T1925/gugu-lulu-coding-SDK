---
name: deep-research
description: 需要对一个问题产出有出处、经过核验的调研结论时使用：递归搜索与阅读、去重均衡采样、四个对抗视角核验、综合与批判、Markdown 报告。区分事实（有出处）、推断（写明依据）、未知（如实标注）。
defaultVisibility: visible
metadata:
  activity: [lookup, design, measure]
  platform: [any]
  stack: [llm-agent]
  concern: [stability, code-quality]
  env: [any]
  purpose: [general]
---

# deep-research：有出处的调研结论

## 什么时候不用

- 只是查一个现成的事实 → 用 `lookup` 或代码定位工具
- 只需要列大纲、头脑风暴 → 用 `brainstorm`

**deep-research 的前置条件**：能明确写出「要回答的问题」和「怎样算回答了」。

## 阶段

```
plan     → 把 brief 分解成 N 个角度（key + 一个问题）
gather   → 每个角度：search() → dedupe → balanceByRoot → read top-K → extract findings
            follow-up 递归（breadth 减半，depth 封顶）
verify   → 对至多 maxFindingsVerify 条 finding 做四个对抗视角核验：
           ① 反例是否存在；② 证据强度（一手/二手/推断）；
           ③ 时效（来源是否过时）；④ 利益冲突（来源是否有立场）
           多数通过才标记 verified=true
synthesize → 分角度写结论，标明置信度
critique   → 质疑综合结论：有没有遗漏的反驳？有没有把相关性当因果？
render     → Markdown 报告：executive summary、per-question findings、implications、
             contradictions、open questions、sources、limitations
```

## 关键数字（有理由才改默认值）

| 参数 | 默认 | 含义 |
|---|---|---|
| `depth` | 1 | follow-up 递归层数；每层 breadth 减半 |
| `sourcesPerAngle` | 6 | 每个角度最多读几个源 |
| `readTop` | 4 | 每次 search 读前几个 |
| `maxFindingsVerify` | 12 | 最多核验几条；超出的降级为「未核验」 |
| `concurrency` | 4 | 并发读源的最大数 |

## `balanceByRoot` — 防止来源垄断

```text
sources 按域名分桶 → 轮询取 readTop 个
目的：防止 Wikipedia / 单一站点占满预算
```

## 报告质量标准

- 每条结论至少有一条 `source`（URL + title）。
- 结论用 A/B/C 分级：A = 多来源直接验证；B = 有据可查的设计意图；C = 单一来源或推断。
- limitations 章节如实写：没读到哪些来源、访问受限了什么、哪些结论没有经过核验。
- 不编造来源，不声称"无法访问"的资料已被阅读。

## 结合 `workflow-as-code`

每个 `agent()` step 对应一次模型调用，有 checkpoint 保护；crash 重跑时已完成的角度不重跑，不重复付费。

## 验证

- 空 `read()` 不崩溃；`renderMarkdown` 对残缺字段给出合法报告；`balanceByRoot` 均衡分布；`maxFindingsVerify` 被真正遵守（不多于 N 条进入核验阶段）。
