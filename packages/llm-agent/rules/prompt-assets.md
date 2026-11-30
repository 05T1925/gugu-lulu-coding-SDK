---
id: prompt-assets
level: should
description: 修改 System Prompt、Prompt 模板、模型参数或模型输入输出格式时读：Prompt 作为版本化资产管理、关键 Prompt 哈希锁、运行时内容放在用户消息、改动当作重大变更记录。
defaultVisibility: searchable
when:
  operations: [change-prompt, change-model]
phases: [implement, verify, release]
verification: [hash-updated, eval-rerun, changelog]
metadata:
  activity: [implement, verify]
  platform: [server, cli]
  stack: [llm-agent]
  concern: [stability, experiment]
  env: [any]
  purpose: [general]
---

# Prompt 与模型资产

## Scope
- System Prompt、Prompt 模板、few-shot 样例、模型名与参数、输入输出格式。

## Required practices
- Prompt 放独立文件，不在代码里拼长字符串；改动走代码审查。
- 必须逐字节一致的 Prompt（比如配套微调模型的）做哈希锁：SHA-256 写在代码/配置/测试里，运行时校验，不一致回退到安全基线。改 Prompt 时搜旧哈希，所有当前引用一起改。
- System 只放稳定指令；当前时间、检索结果、用户问题等运行时内容放在最后一条用户消息里。
- 改 Prompt、模型、参数视为重大变更：更新文档和变更记录（日期、范围、行为变化、回滚方式、验证结果）。
- 新 Prompt 默认只灰度一小部分流量（候选 serve/shadow 从 0 开始），对比后再放量。

## Forbidden practices
- 不在没有评测对比的情况下替换线上 Prompt 或模型。
- 不把凭证、内部地址、用户隐私写进 Prompt 文件。

## Verification
- 在固定评测集上对比新旧版本；记录新哈希和验证命令。

## Tool handoff
- 评测方法见 `llm-evaluation`。

## Exceptions
紧急回滚可以先回滚后补记录。
