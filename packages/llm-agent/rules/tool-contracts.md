---
id: tool-contracts
level: must
description: 给模型调用的工具设计入参和返回时读：程序已有的值不让模型填、参数名在所有工具里只有一种含义、改已有内容的工具返回原始来源；用「逐个入参问程序里有没有这个值」验证。声明的契约怎么在运行时执行见 schema-at-boundary。
defaultVisibility: searchable
when:
  surfaces: [llm]
  operations: [code-change, change-contract]
phases: [design, implement, verify]
verification: [model-filled-params-audited, param-name-unique]
metadata:
  activity: [design, implement, verify]
  platform: [server, cli]
  stack: [llm-agent]
  concern: [stability, api-contract]
  env: [any]
  purpose: [general]
---

# tool-contracts：工具接口是给模型用的

**违反的后果**：程序手里已经有的编号、原文、模板，交给模型抄一遍再填回来，会被抄错、改写或截断；同一个参数名在不同工具里指不同对象，模型会按上一次的含义填。

## Scope
- 给模型调用的工具、Skill、插件的入参设计和返回内容。
- 契约「声明了就执行」（schema 校验、未知参数报错、超时、并发、失败分类）见 Rule `schema-at-boundary`；轮数与总预算见 `bounded-execution`；模型输出能否变成业务动作、谁拿到什么能力，见 `action-compiler-boundary` 与 `agent-capability-grant`。

## Required practices
- 程序已持有的值（编号、原文、未渲染的模板、版本号）由程序直接传给下一步，不放进需要模型填写的入参。
- 改已有内容的工具返回原始来源，不返回渲染后的全文让模型重写。
- 一个参数名在所有工具里只有一种含义；编号类参数按对象命名（订单编号、任务编号分开），不共用 `id` 这类泛称；不得不接收外部泛称时，在入口处换成自己的类型。
- 模型只负责判断（做什么、选哪个），不负责搬运：需要模型给出编号时，让它从程序给出的候选列表里选，不让它自由填写。同名或近名的编号（例如评审号与构建号）最容易被拿错。
- 返回给模型的错误按经验卡 L0070 写：说明重试是否有用，保留下游原话与请求 ID。

## Forbidden practices
- 让模型复述程序已有的值再传回来。
- 用同一个泛称参数名指代不同对象。

## Verification
- 逐个列出需要模型填写的入参，对每一个回答「程序里是否已经有这个值」；已经有的，从入参中移除。
- 把全部工具的参数名汇总成表，同名参数的含义一致。

## Tool handoff
- 契约设计写成决策记录（`agent-note`）。

## Exceptions
无。
