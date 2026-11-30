---
id: data-and-privacy
level: must
description: 查数据库、日志、链路数据，或代码会处理个人数据、导出数据时读：最小范围、只读、脱敏，以及不传播凭证和个人数据。
defaultVisibility: searchable
when:
  operations: [query-data, query-log, export-data]
phases: [understand, verify]
verification: [scope, masking]
metadata:
  activity: [lookup, troubleshoot, measure]
  platform: [server]
  stack: [any]
  concern: [security]
  env: [test-env, production]
  purpose: [general]
---

# 数据查询与隐私

## Scope
- 数据库、日志、链路、指标查询；处理或导出个人数据的代码。

## Required practices
- 先写清查询目的、范围（时间窗、对象）、需要的权限；只取回答问题所需的最小数据。
- 生产环境只读；查询带 LIMIT 和时间范围。
- 输出只保留最小必要证据，个人信息脱敏（手机号、身份证、地址、ID 部分打码）。

## Forbidden practices
- 不对生产执行写语句（除非走 `safe-ops` 并取得确认）。
- 不把凭证、Cookie、个人数据、未脱敏的业务数据写进仓库、日志、文档、聊天或公开报告。

## Verification
- 记录查询边界、结果摘要和数据处理方式。

## Tool handoff
- 脱敏可用 `wskill redact`。

## Exceptions
无。
