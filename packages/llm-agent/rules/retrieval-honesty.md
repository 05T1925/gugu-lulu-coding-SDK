---
id: retrieval-honesty
level: must
description: 设计或修改检索类功能（企业知识搜索、RAG、代码索引、文档问答）时读：空结果、鉴权失败、超时截断必须分开表达；不得把「检索不可用」说成「没有资料」；冲突时以更权威的来源为准并说明口径差异。
defaultVisibility: visible
when:
  operations: [code-change, design-data-model]
  surfaces: [llm, http]
phases: [design, implement, verify]
verification: [empty-vs-unavailable, sources-preserved]
metadata:
  activity: [lookup, design, implement]
  platform: [server]
  stack: [llm-agent, python, node, java]
  concern: [stability, api-contract]
  env: [any]
  purpose: [general]
---

# retrieval-honesty：检索不到，不等于没有

**根因**：把三种完全不同的情况合并成一个「没有结果」：① 真的检索为空；② 鉴权/限流/超时导致检索失败；③ 结果被截断只返回一半。前两种的结论相反，混在一起就会让模型自信地说「内部没有这个规定」。

## Scope
- 企业知识搜索、RAG 检索、代码索引查询、文档问答，以及任何「先查再答」的能力。

## Required practices
- **三种结果分开表达**：
  | 情况 | 返回 | 对用户怎么说 |
  |---|---|---|
  | 正常空结果 | `{ ok: true, items: [] }` | 「没有检索到」；可以继续查其他来源，但不得断言「不存在」 |
  | 检索不可用（鉴权/限流/超时） | `{ ok: false, reason }` | 「检索服务本次不可用」，并说明换用的来源 |
  | 部分结果（超时/截断） | `{ ok: true, partial: true }` | 可以使用，但必须说明可能不完整 |
- **来源保留**：返回结果带来源标识（标题/链接/路径），回答时保留；不虚构标题、链接或数字。
- **权威顺序**：内部权威源 > 公开网络；冲突时采用内部，并说明存在口径差异。
- **查询保真**：传用户原始问题或忠实改写，保留实体、时间、限定条件；不拼接多个无关问题。
- **工具边界**：走宿主提供的检索工具，不用 shell/HTTP 自己拼接口，不向用户索取凭证。

## Forbidden practices
- 检索失败时静默返回空列表，让上层以为是「没有资料」。
- 用固定账号或旧接口兜底，绕过宿主鉴权。
- 未执行检索却暗示回答来自内部证据。
- 把凭证、Token、原始错误栈暴露在回答里。

## Verification
- 鉴权失败时 `ok === false` 且 `reason` 可区分；空结果时 `ok === true, items.length === 0`。
- 截断时 `partial === true`，回答里出现「可能不完整」的说明。
- 内部与公开冲突的用例：回答引用内部来源并标注差异。

## Exceptions
无。
