---
id: query-performance-budget
level: should
description: 新增或修改在线接口、SQL、列表页数据、后台扫描或回填任务时读：在线查询限制 SQL 次数、扫描行数和返回量；过滤和分页在数据库侧做；禁止 N+1、无界读取、拉全量后在应用层筛选分页；大范围统计走预计算或限并发后台任务；影响关键页面或大表时，合入前用接近生产规模和分布的数据，在相同输入和并发下对比耗时、SQL 次数、扫描行数并看 EXPLAIN，覆盖冷缓存和后台任务并行；表结构以线上实际为准。
defaultVisibility: visible
when:
  operations: [code-change, query-data, scheduled-job, schema-migration]
  surfaces: [server]
phases: [design, implement, review, release]
verification: [sql-count, rows-examined, explain-index, prod-like-data, cold-cache, background-parallel]
metadata:
  activity: [design, implement, review, measure]
  platform: [server]
  stack: [java, python, node, go, sql]
  concern: [performance, stability]
  env: [local, test-env, production]
  purpose: [general]
---

# query-performance-budget：在线查询要有预算，验证要用接近生产的数据

**为什么**：一个管理平台把「网站性能」写成了强制约束：功能在开发库上跑得飞快，
上线后遇到真实数据量和分布，同一个列表接口发几十条 SQL、扫几十万行。
另一个仓库专门写了一条：判断字段是否存在、SQL 是否兼容，要先对线上数据源做只读的
`SHOW COLUMNS` 或带 `LIMIT` 的样例查询——代码实体、mapper 和迁移脚本推断出来的表结构经常和线上不一致。

## Scope
- 在线接口、列表与详情页的数据获取、SQL 与 ORM 查询、缓存读取。
- 后台扫描、统计、回填、迁移任务，以及它们和在线流量的并行影响。

## Required practices
- **首屏只取必要数据**：详情和非当前页签按需加载；复用请求，避免无效轮询。
- **在线查询有预算**：限制一次请求的 SQL 次数、扫描行数、返回行数和字段；
  列表在数据库侧过滤和分页，只读需要的字段。
- **大范围计算离线化**：大范围统计、全表扫描和回填优先用预计算，或限并发、可续跑的后台任务（见 Skill `safe-batch-cleanup` 的分批与续跑做法）。
- **按真实规模验证**：改动影响关键页面或大表查询时，合入前用接近生产规模和分布的数据验证实际入口：
  相同输入、相同数据量和并发下，对比改动前后的请求耗时；有数据库开销时同时对比 SQL 次数、扫描行数，
  检查关键 SQL 的 `EXPLAIN` 与索引命中；覆盖冷缓存；后台任务变更还要验证和前台并行时的影响。
- **连接池显式配置上限**：池大小、等待队列上限和取连接超时都写在配置里，不沿用框架默认值；等待队列不设上限时，突发请求会在池前无限排队，而慢查询日志一条都看不到。与线程池不用无界队列是同一条（见 Rule `java-service`）。
- **表结构以线上为准**：对字段、索引、类型有疑问时，用只读查询看线上实际结构再下结论。
- 上线后复核页面与接口耗时、数据库负载和慢查询。

## Forbidden practices
- N+1 查询；无界读取（没有 `LIMIT`、没有分页、按用户输入决定扫描范围）。
- 拉全量到应用层再筛选、排序或分页。
- 只在开发库或几十行测试数据上验证，就宣称「性能没问题」。
- 关键场景没验证或已确认性能退化时，标记为可上线。
- 只凭代码里的实体类或迁移脚本断言线上表结构。

## Verification
- 评审时列出：新增/改动的 SQL 清单、每个请求的 SQL 次数、关键 SQL 的 `EXPLAIN` 结果。
- 性能对比给出数据规模、并发、缓存状态（冷 / 热）和前后数值；缺哪项写明是证据缺口。

## Tool handoff
- 慢查询或线上性能问题排查走 Skill `debug-investigate`；接口超时与重试见 Rule `external-calls`。
- 改表结构见 Rule `schema-migration`；Java 服务的线程与超时见 Rule `java-service`。

## Exceptions
- 只在运维后台、调用频率极低且数据量有明确上限的查询，可以简化验证，但要在方案里写明上限依据。
