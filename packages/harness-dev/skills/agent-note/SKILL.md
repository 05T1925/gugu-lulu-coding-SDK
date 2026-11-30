---
name: agent-note
description: 做出或提议一个会被人反复质疑的技术决定时使用：改架构、改接口或存储格式、引入或移除依赖、改流程和工具、删掉一个功能。按「问题 / 决定 / 备选方案 / 后果」写一份决策记录（ADR 的变体），必须写清放弃了什么，避免以后反复争论。
defaultVisibility: visible
metadata:
  activity: [design, document]
  platform: [any]
  stack: [any]
  concern: [code-quality]
  env: [any]
  purpose: [general]
---

# agent-note：把「为什么这样、放弃了什么」写下来

代码和文档能说明「是什么」，说不清「为什么」和「放弃了什么」。没记下放弃理由的决定，会被一次次重新争论。

## 什么时候必须写

非平凡的改动：改了行为、架构、跨文件或跨模块的契约、流程或工具、测试策略、磁盘/网络/配置格式，或任何维护者可能再次质疑的决定。纯机械、局部、不改变任何契约的修改除外。

已有记录覆盖这个决定时，**更新那一份**，不另写一份。

## 放在哪

```text
docs/decisions/<状态>/<类别>/<yyyy-mm-dd>-<主题>.md
```

- 状态：`proposed`（提议，未实现）/ `implemented`（已上线）/ `rejected`（否决）
- 类别：`feature` / `bug-fix` / `simplification` / `architecture` / `process` / `testing`
- 日期是**首次提出**的日期；状态变化时移动文件夹，同时改 Status 行

## 格式

```markdown
# Decision: <标题>

Status: proposed | implemented | rejected — <一句话否决理由>

## Problem
动机，单独读也能看懂，不预设解法。

## Proposal          ← proposed 用；可以写将来时、迁移步骤、未决问题
## Decision          ← implemented 用；现在时，描述已上线的事实

…（按需：接口、数据结构、拓扑等专题小节）…

## Alternatives considered     ← 必填
**<备选 A>**：为什么没选。
**<备选 B>**：为什么没选。

## Acceptance criteria         ← proposed：怎样算做完
## Risks                       ← proposed：可能出什么错，以及明知放弃了什么
## Consequences                ← implemented：这个取舍花了什么、换来了什么
```

## 规矩

- **备选方案必填**：每个真实考虑过的方案和它输掉的原因。没有备选的决定会被反复翻案。不许编造备选。
- **implemented 要跟着代码保持最新**：之后移动文件、改包名、改默认值时，在同一个改动里更新记录里的事实（路径、名字、结构）——但不改决定本身。
- **不把旧决定改成相反的决定**：被推翻时写一条新记录取代它，两条互相链接。
- 提议转为已实现：把 Proposal 改写成现在时的 Decision，把 Acceptance criteria 和 Risks 并进 Consequences，删掉计划性的内容。
- 否决的记录只在它能防止一个看起来很诱人的错误时保留，否则删掉。
- 只写可辩护的理由（证据、约束、数据），不写推理过程。

## 和决策账本的区别

| | 决策记录（本 Skill） | 决策账本（`wskill decide`） |
|---|---|---|
| 粒度 | 一个长期有效的技术决定 | 一次任务中的判断（审查结论、根因认定、范围取舍） |
| 位置 | 仓库 `docs/decisions/`，进 Git | 交付目录 `decisions.jsonl`，个人记录 |
| 生命周期 | 跟着代码更新 | 只追加，纠正用 supersedes |
