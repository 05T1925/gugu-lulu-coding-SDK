---
id: tool-contracts
level: must
description: 给 Agent 定义或修改工具/Skill 契约（入参 schema、超时、并发、权限）或改工具调用器时读：声明的契约必须在调用路径上强制执行，并有测试证明。
defaultVisibility: searchable
when:
  surfaces: [llm]
  operations: [code-change, change-contract]
phases: [design, implement, verify]
verification: [schema-enforced, timeout-enforced, concurrency-enforced]
metadata:
  activity: [design, implement, verify]
  platform: [server, cli]
  stack: [llm-agent]
  concern: [stability, api-contract, security]
  env: [any]
  purpose: [general]
---

# 工具契约必须由运行时执行

**违反的后果**：声明了上限、超时、并发却没人执行，调用会悄悄越界（实际遇到过：声明 `top_k` 最大 100，两条编排流程传了 300，没有任何报错）。

## Scope
- Agent 工具、Skill、插件的契约定义，以及执行它们的调用器/运行时。

## Required practices
- 调用器统一执行：入参按 schema 校验（拒绝而不是静默截断）、单次调用超时、按工具维护并发上限。
- 整个请求一个总预算（deadline），子调用从总预算里扣，不各自另设更长的超时。
- 计划有界：工具调用轮数有上限，不允许模型无限循环。
- **模型的建议不授予权限**：工具能否调用、能访问什么，由运行时按白名单判定，不看模型输出。
- 失败分类返回：参数错误、超时、下游错误、权限拒绝分开，供上层决定是否重试。

## Forbidden practices
- 不只在文档或 frontmatter 里声明契约而不执行。
- 不把工具的原始异常和内部信息直接回给模型或用户。

## Verification
- 每个契约字段一条测试：越界入参被拒、超时被取消、并发超过上限时排队或拒绝。

## Tool handoff
- 契约设计写成决策记录（`agent-note`）。

## Exceptions
无。
