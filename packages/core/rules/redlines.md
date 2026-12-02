---
id: redlines
level: must
description: 每个任务都适用的红线：生产写和破坏性操作要人工确认、副作用不明确不进入实现、输出分清事实与推断、变更必须真实验证。
defaultVisibility: visible
always: true
phases: [understand, design, implement, verify, release]
verification: [destructive-op-approved, facts-vs-inference-separated, change-really-verified]
metadata:
  activity: [any]
  platform: [any]
  stack: [any]
  concern: [security, stability]
  env: [any]
  purpose: [general]
---

# 全局红线

**违反的后果**：不可逆的数据损失、线上事故，或把没验证的东西当成已完成交出去。

## Scope
- 所有任务。

## Required practices
- 生产写、不可逆操作（删数据、补偿、迁移、force push、删分支）执行前取得明确的人工确认，确认范围精确到这一次的目标和参数。
- 副作用、状态来源、数据归属或失败语义不明确时，标记 `unresolved` 并说明缺什么；不进入实现、部署或提交。
- 输出区分**事实**（有出处）、**推断**（写明依据）、**风险**、**待确认动作**。
- 代码、配置、数据变更都要有真实验证；未验证的写明范围、原因、风险和人工验证方法。

## Forbidden practices
- 不绕过已有的权限、校验、幂等、状态机、审计或数据保护。
- 不把「命令没报错」「部署成功」「单测通过」当成「功能正确」。

## Verification
- 交付说明里有：改了什么、实际跑过的验证命令和结果、没验证的范围、风险。

## Tool handoff
- 有副作用的操作走 `safe-ops`；验证走 `verify-gate`。

## Exceptions
无。
