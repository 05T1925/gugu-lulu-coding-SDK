---
name: dual-review
description: 高风险改动（涉及数据、金额、权限、对外接口、迁移、删除）或用户要求「严格审查」时使用：先定一份每项都能判 PASS/FAIL 的评分表，再让两个互不共享上下文的审查者独立审，两个都 PASS 才放行，FAIL 就修完换新的审查者重审，最多 3 轮。
defaultVisibility: searchable
metadata:
  activity: [review]
  platform: [any]
  stack: [any]
  concern: [stability, security, code-quality]
  env: [local]
  purpose: [general]
---

# dual-review：两个独立审查都通过才放行

一个审查者会有盲区，也会被自己的推理带偏。两个**不共享上下文**的审查者（不同模型，或同一模型的全新会话、只给材料不给对话历史）都通过，可信度高很多。

## 1. 定范围

优先用户指定的文件、diff 或描述；否则 `git diff --name-only $BASE_REF`。读全所有改动文件。

## 2. 定评分表（每项必须能客观判 PASS/FAIL）

| 维度 | 通过条件 |
|---|---|
| 正确性 | 逻辑对，覆盖边界情况，没有已知 bug |
| 安全 | 没有密钥、注入、越权、敏感数据泄露 |
| 错误处理 | 错误被显式处理，没有静默吞掉 |
| 完整性 | 需求每一条都实现了，没有遗漏的情况 |
| 一致性 | 文件之间、文档和代码之间没有矛盾 |
| 不回退 | 没有破坏已有行为（有测试或推理证据） |

按改动类型加专项（比如数据迁移加「可回滚」，接口改动加「老客户端兼容」）。

## 3. 并行独立审查

两个审查者各自拿到：完整评分表 + 所有改动文件内容 + 需求说明。**不给**主对话的推理过程。

各自返回：

```json
{"verdict": "PASS|FAIL",
 "checks": [{"criterion": "正确性", "result": "PASS|FAIL", "detail": "..."}],
 "critical_issues": ["文件:行 — 问题 — 证据"],
 "suggestions": ["..."]}
```

## 4. 判定

- 两个都 PASS → 放行。
- 任一 FAIL → 修掉**所有**被标的问题（两边的并集），提交，换**全新**的审查者重审（不复用上一轮的会话）。
- 最多 3 轮；第 3 轮还 FAIL，停下来把分歧点和证据交给用户裁决。

## 5. 留痕

每轮结论记进决策账本：`wskill decide <交付名>`，type 用 review，action 用 pass / block，evidence 写关键问题；推翻上一轮结论时用 supersedes。

## 注意

- 审查者只能用代码证据说话；「多数人觉得有问题」不是证据。
- 两个审查者意见相反时，看证据，不投票。
- 这不是每次都要用的流程——成本是普通审查的两倍以上。普通改动用 `self-review`。
