---
name: delivery-log
description: 交付记录：开始一件有明确产出的工作（需求、修 Bug、调研、重构）、补充分支、MR、交付物或发现的问题、或者用户确认收口时使用。用 wskill delivery 记录做了什么、在哪、交付了什么，开工先搜再建，确认后收口。
defaultVisibility: visible
metadata:
  activity: [document]
  platform: [any]
  stack: [any]
  concern: [any]
  env: [local]
  purpose: [general]
---

# delivery-log：一件事一份记录

记录放在 `deliveries/<日期>-<slug>/manifest.json`（不进 Git，是你自己的工作台账）：wskill 管理的项目里在项目根；在别人的仓库里默认写到仓库外的 `~/.wskill/state/<仓库名>-<哈希>/`，不进对方的 Git 树（`--records 目录` 可另指定）。

## 哪些要建

- 需求、修 Bug、重构：建
- 调研、排障、优化：有明确产出、能说清「做完没有」就建
- 拿不准时问自己：月底回顾时，这件事值得占一行吗

## 开工：先搜再建

```bash
wskill delivery list --status in-progress 退款      # 先搜有没有在做的
wskill delivery create order-refund --title "订单详情加退款入口" --kind requirement
```

- slug 起一次，分支名、worktree 目录都用它
- 名字相近又拿不准是不是同一件事时，列出来问用户，不要自己合并

## 过程中：事实出现就补

```bash
echo '{"repos": [{"repo": "app", "branch": "me/feat/order-refund", "base": "origin/main"}]}' \
  | wskill delivery update 2026-11-30-order-refund
echo '{"mrs": ["https://.../merge_requests/12"]}' | wskill delivery update 2026-11-30-order-refund
echo '{"findings": ["老接口没有幂等键，重复点击会重复退款，已提 issue"]}' | wskill delivery update ...
echo '{"summary": "入口和接口完成，退款原因选择待产品确认"}' | wskill delivery update ...
```

列表字段（repos、mrs、artifacts、findings、tags）追加并去重；标量字段（title、kind、summary）覆盖。

目录里只放这件事本身的资料（需求文档、设计、录屏），不放会话记录和草稿，**永远不放业务代码**。

## 需要按阶段推进时：绑定工作流

需求、修 bug、重构、调研、线上问题各有一条阶段链（定义在 `spec/workflows.json`）：

```bash
wskill flow start 2026-11-30-order-refund --workflow feature   # brief → understand → design → implement → verify → closeout
wskill flow status 2026-11-30-order-refund                      # 当前阶段和阶段文件
wskill flow advance 2026-11-30-order-refund                     # 阶段文件填完才能推进
```

每个阶段在交付目录生成 `stages/NN-<阶段>.md`，列出这一阶段要写清的事实；还有「（待填写）」就不让推进，也不让收口。写不了的项写明原因。

设计、修复、验收这类高风险阶段是**人工门禁**（`wskill flow status` 会提示）：把阶段文件给用户看，
用户明确同意后才 `wskill flow advance <名字> --approved-by <用户>`。Agent 不能自己填放行人；
「继续」「好的」这类含糊回复不算对门禁的同意。

## 关键判断进决策账本

审查结论、根因认定、范围取舍、风险接受这类判断，追加到交付的 `decisions.jsonl`（只追加，纠正用 supersedes）：

```bash
echo '{"type":"root-cause","subject":"重复退款","action":"accept",
       "reason":"回调处理没有幂等键","evidence":[{"source":"code","fact":"RefundHandler.handle 直接 insert"}]}' \
  | wskill decide 2026-11-30-order-refund
wskill decisions 2026-11-30-order-refund
```

`reason` 只写可辩护的理由（证据、规则、阈值、人工确认），不写推理过程；动作执行**之前**先记，执行失败也不丢。

## 收口：用户确认才收

MR 合了、验证过了，都不等于收口。问一句：

> 实现、验证和 MR 已经到了阶段性完成，确认这件事收口吗？

确认了再：
```bash
wskill delivery close 2026-11-30-order-refund
```
requirement 至少要有一个 MR 或交付物，summary 不能为空，否则会提示缺什么。

## 用来干什么

- 周报、述职、简历素材：`wskill delivery list` 就是你的时间线
- 把记录里值得复用的经验，转 `experience-capture` 写成经验卡片
