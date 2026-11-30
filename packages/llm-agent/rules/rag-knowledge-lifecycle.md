---
id: rag-knowledge-lifecycle
level: should
description: 设计 RAG 入库、切片、更新、召回融合或知识质量治理时读：只对叶块建向量、摘要路异步且按就绪标记过滤、多路召回用排名融合、父块按命中比例合并；文档更新做文档级替换而非 chunk 级 diff，并用新版本写入再原子切换；知识按草稿→发布→替代管理，单一写者，增量链路缺基线就失败。
defaultVisibility: visible
when:
  operations: [code-change, design-data-model]
  surfaces: [llm]
  effects: [none]
phases: [design, implement, review]
verification: [leaf-only-embedding, versioned-atomic-switch, status-gated-retrieval, incremental-never-fallback-full]
metadata:
  activity: [design, implement, review]
  platform: [server]
  stack: [python, java, llm-agent]
  concern: [stability, code-quality]
  env: [any]
  purpose: [general]
---

# rag-knowledge-lifecycle：知识库是有版本的数据，不是一堆向量

`retrieval-honesty` 管「检索结果怎么诚实地交给模型」；本规则管「知识怎么进库、怎么更新、怎么下线」。

## Scope
- 文档入库、切片、Embedding、更新、召回融合、知识审核与质量治理。

## Required practices

**切片与索引**：
- 层级切片（如父 2048 / 子 512 / 叶 128 token），**只对叶块建向量**，父块/子块只存原文，节省成本。
- 叶块太短、信息密度低，可异步生成摘要并建第二路向量；摘要未就绪的块用 `summary_ready` 过滤掉，
  原文路始终可用，入库不等摘要。
- 多路召回（原文/摘要、关键词/向量）用倒数排名融合（RRF），不直接比较不同路的分数。
- 父块合并：同一父块下命中叶块数 / 子块总数 ≥ 阈值（如 0.5）时返回父块全文，否则返回命中叶块原文。

**写入与更新**：
- 关系库同步写（强一致）、向量库异步写（最终一致），用任务表记录 `mysql_done` / `vector_done`
  之类的分段完成标记，支持断点补写。
- **不做 chunk 级增量更新**：切片是对全文的滑动窗口，改一段会让后续块的边界、父子关系、位置全部变化，
  chunk ID 无法对应。默认做文档级替换；结构化文档可以按章节（以标题为硬边界）替换。
- 替换时优先「新版本写入 → 原子切换 → 旧版本保留 N 天」，而不是「先删旧数据再写新数据」——
  后者在写入期间或失败时会出现文档整体缺失。
- 只有一个写者：生产知识的流程只产出数据行，由唯一的写入服务做校验、分批 upsert、返回回执。

**生命周期与质量**：
- 文档状态（草稿/审核中/已发布/已废弃）决定能否被检索；旧知识不物理删除，标失效并用「替代」关系串起版本链。
- 案例类知识先入草稿，验证后才转正；一次成功不自动升格为通用知识。
- 质量门：节点质量分（字段完整、向量与摘要一致、关联完整、来源可信）低于阈值不进线上召回；
  低置信关系、合规类规则进人工确认队列。
- 抽取关系时每条边必须带证据；依赖关系、溯源关系、外部系统 ID、版本链要显式存，模型无法自己内化这些。
- 每次模型调用记录所用知识条目的 ID / 版本 / 内容哈希，便于追溯回答依据。

## Forbidden practices
- 对父块、子块、叶块全部建向量。
- 声明为增量的任务缺少基线时静默放大为全量。
- 缓存有效性依赖不稳定的派生哈希；有效性只看冻结输入（提交号、契约版本）。
- 多个流程直接写同一个知识存储。

## Verification
- 修改文档中间一段后重新入库：检索结果中不出现新旧块混杂；写入失败时旧版本仍可检索。
- 草稿和已废弃知识不被召回。
- 增量任务缺基线时报错，且全量入口未被调用。
