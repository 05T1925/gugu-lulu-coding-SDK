---
id: schema-at-boundary
level: must
description: 给 Agent 定义或修改工具、Skill、API 的输入 schema，或改调用器代码时读：schema 只在一处声明，调用路径上的运行时校验紧跟其后，并有测试断言越界入参被拒绝。
defaultVisibility: visible
when:
  operations: [code-change, change-contract]
  surfaces: [llm, http, cli]
phases: [design, implement, verify]
verification: [schema-enforced, repair-turn-capped]
metadata:
  activity: [design, implement, verify]
  platform: [server, cli]
  stack: [llm-agent, node, python, java]
  concern: [stability, api-contract, security]
  env: [any]
  purpose: [general]
---

# schema-at-boundary：只声明不执行等于没有

**根因**：一个 Agent 服务用 frontmatter 声明了 `maximum: 100`、`timeout_ms: 3000`、`concurrency: 4`；调用器只按 entrypoint 调用 handler，没有读这些字段。有两条流程传了 `top_k=300`，没有任何报错，悄悄越界（来自 notes/lessons/L0003）。

## Scope
- Agent 工具、Skill、HTTP 接口的输入 schema，以及执行它们的调用器。

## Required practices
- **schema 只在一处声明**：JSON Schema 常量在专属文件（`schemas.ts`、`spec.py`、frontmatter）中定义；校验代码引用这个常量，不手写等价逻辑。
- **调用路径上紧跟校验**：收到参数后第一步就 `validate(args, schema)`；不通过时返回结构化错误（`{ ok: false, errors }`），不静默截断或使用默认值。
- **一个指令格式化函数**：`formatSchemaInstruction(schema)` 把 schema 注入 prompt；不在各处手写"请返回 JSON 对象……"。
- **一次修复轮上限**：模型输出不合法时，允许把错误摘要和 schema 再发一次；仍失败就返回 `{ value: null, error }`，不继续循环。
- **超时和并发也是 schema 的一部分**：声明了就执行；单工具超时 + 整请求预算双层。
- 失败分类：参数错误、超时、权限拒绝、下游失败，分开返回，让上层决定是否重试。

## Forbidden practices
- 在 frontmatter 或注释里声明约束而不在执行路径上读它。
- 把校验逻辑散落在多个调用点各写各的。
- 模型参数错误时静默替换成默认值后继续执行——下游看到的不是实际请求。
- 把工具的原始异常（含内部路径、堆栈）直接回给模型或用户。

## Verification
- 越界入参（`maximum` 超出）被拒绝，返回 `errors[]`，不执行 handler。
- 超时：工具无论是否监听 signal，都在 `timeoutMs` 后被切断（Promise.race）。
- 修复轮：一次失败后模型给了合法值成功；两次失败后 `structured.value === null`。

## Exceptions
- 只做内部纯函数调用（非 LLM 路径、非 HTTP 边界）时，校验可以是 TypeScript 类型而非运行时 schema。需要在设计记录里说明为什么这个边界不需要运行时校验。
