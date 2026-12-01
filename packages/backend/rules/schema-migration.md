---
id: schema-migration
level: must
description: 改数据库表结构、存储格式、序列化格式，或做数据迁移、配置迁移、旧结构到新结构的自动转换时读：只加不改的演进方式、可回滚、分步发布，不能直接改已发布迁移文件；结构转换用结构穷举与反向覆盖两把尺子审计。
defaultVisibility: searchable
when:
  operations: [schema-migration, change-storage-format, delete-data]
phases: [design, implement, verify, release]
verification: [backward-compat, rollback, data-volume, structure-exhaustion, reverse-coverage]
metadata:
  activity: [design, implement, release]
  platform: [server]
  stack: [sql, java, python, node, go]
  concern: [stability]
  env: [any]
  purpose: [general]
---

# 数据库与存储格式变更

**违反的后果**：数据丢失、无法回滚、新旧版本代码同时运行时互相写坏数据。

## Scope
- 表结构、索引、存储/序列化/磁盘格式、配置格式的变更，数据迁移和清理。

## Required practices
- **只加不改**：加表、加可空列、加索引是兼容变更；删列、改列类型、改含义是破坏性变更，换新列/新表/新版本号，旧的由旧代码继续用，确认无人使用后再删。
- 分步发布：先上兼容新旧两种格式的代码，再迁移数据，最后清理旧格式。
- 每一步都有回滚方式，并写进方案。
- 大表变更评估数据量和锁表时间，用在线变更工具或分批。
- 迁移脚本幂等，可以重复执行。

## Forbidden practices
- 不修改已经发布（合入主线或执行过）的迁移文件；只新增。
- 不在同一次发布里同时改代码读写方式和删除旧字段。
- 不在没有备份和确认的情况下删除数据。

## Verification
- 新代码读旧数据、旧代码读新数据都正常；迁移在有代表性数据量的环境演练过；回滚演练过或写明为什么不能。
- 旧结构转新结构（配置迁移、数据格式升级、字段映射）用两把尺子审计：逐层列出旧结构全部子键、值类型分布和被静默丢弃的条目数（丢弃率大于 0 必须解释）；新侧 key 全集能被旧转换精确生成，「无来源」的 key 为 0。端到端用例挑转换语义最复杂的那份，不挑最整齐的（见经验卡 L0121）。
- 同一类编译或校验错误第二次出现时，停止逐个试错，改做全量静态校验，扫描为 0 再提交。

## Tool handoff
- 执行迁移走 `safe-ops`；方案写成决策记录（`agent-note`）。

## Exceptions
无；例外必须说明依据、风险、回滚方式并取得人工确认。
