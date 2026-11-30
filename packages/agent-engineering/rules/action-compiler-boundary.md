---
id: action-compiler-boundary
level: must
description: 让 Agent 驱动业务状态变化（建任务、改画布、扣额度、推审、改配置、宣布完成）时读：模型只输出结构化 Action，由确定性命令层按 schema→身份→状态→白名单→预算→幂等→目标版本的顺序校验后才执行；金额、处罚这类不可逆动作模型只能出草案；哪个 Agent 接管由后端按入口固定；「完成」分技术完成、用户采纳、业务生效三层分别记录。
defaultVisibility: visible
when:
  operations: [code-change, design]
  surfaces: [server, llm]
  effects: [none]
phases: [design, implement, review]
verification: [action-schema-validated, ordered-checks, draft-only-irreversible, layered-completion]
metadata:
  activity: [design, implement, review]
  platform: [server]
  stack: [java, python, node, llm-agent]
  concern: [security, stability]
  env: [any]
  purpose: [general]
---

# action-compiler-boundary：Agent 决定做什么，命令层决定能不能做

**根因**：把模型输出直接当成业务写操作。模型会自造参数（猜一个推审 Topic、编一个价格）、
越权写线上配置、或者因为一句「已完成」就把任务标成交付。提示词里的约束挡不住这些，
因为它们是概率性的；能挡住的只有确定性代码。

本规则是 `tool-contracts`（工具契约由运行时执行）和 `schema-at-boundary` 的业务侧增量：
它规定「模型输出 → 业务状态」之间必须有一层命令编译器，以及这一层的检查顺序。

## Scope
- Agent 会改变业务状态的一切动作：创建/取消任务、修改画布或配置、扣/预留额度、发起审批、宣布完成。
- 多 Agent / 多入口系统的路由决策。
- 算法模块（规划、路由、质检）与工程运行时之间的接口。

## Required practices

**模型只产出结构化 Action**：
- 动作集合是封闭的，例如 `invoke_capability / delegate / ask_user / update_focus / finish`；
  每种动作有 schema，解析失败按有限次数修正，仍失败就回退模板或询问用户。
- 工具结果回给模型时只给摘要、产物引用、关键属性、错误类别；供应商 SDK、CLI、任意 shell 都封装在网关内。
- 算法模块只依赖契约包和运行时公开入口，不直接访问数据库、消息队列、沙箱或账本。

**命令层按固定顺序校验**：
1. schema（字段、类型、取值）
2. 身份与权限（谁发起、能否操作这个对象）
3. 目标对象当前状态是否允许这个动作
4. 能力/工具/供应商白名单（模型不能选未注册的能力）
5. 资源与预算上限（额度、积分、并发）
6. 幂等键（同键同内容返回原结果，同键不同内容 409）
7. 目标版本（`expectedRevision` 不符返回冲突，旧结果只能存为候选，不能 last-write-wins 覆盖）

通过后转换成领域命令，与状态变更、资源预留、Outbox 事件在**同一事务**提交，再异步派发。

**不可逆动作只出草案**：
- 涉及金额、处罚、对外投放、线上配置的动作，链路固定为「发现 → 方案 → 模拟 → 用户确认 → 正式审批 → 业务系统执行 → 结果回传」。
- 真实副作用默认关闭，由配置开关兜底；Agent 能调用的写接口只开放非线上 stage，并且必须带读到的版本号（CAS）和操作人。
- 关键参数（目标 Topic、账户、金额）必须来自可信上下文或用户确认，不允许模型推测。

**路由由后端固定**：
- 一个入口接管哪个 Agent，由后端按页面/入口决定，不建 LLM 路由 Agent——选 Agent 同时决定了权限、知识范围和会话隔离。
- 路由分三层：Agent 由入口定，能力由编排器加门禁定，数据走固定查询模板；越界问题提示用户换入口。

**完成分层**：
- 技术完成（工作流和质量门通过）、用户采纳（确认或下载）、业务生效（下游系统接受并回传结果）分别记录。
- 运行时返回一段文本不能把目标标成完成；前端按事件投影状态，不从最后一条模型文本猜状态。

## Forbidden practices
- 模型输出直接写数据库、账本或调用有副作用的外部接口。
- 让模型「选择」未在注册表里的工具或供应商。
- 通过提示词约束代替代码约束来防止资损、越权写。
- 用「接口调用成功」代表「业务目标达成」。

## Verification
- 评测集包含越权、写线上、缺关键参数、伪造参数的用例，断言全部被命令层拒绝而不是被模型「自觉」拒绝。
- 对每一步校验各构造一个失败用例，确认拒绝原因可区分（schema / 权限 / 状态 / 白名单 / 预算 / 幂等 / 版本）。
- 并发两个基于同一版本的修改，断言只有一个生效，另一个返回冲突。
- 状态迁移只由命令处理器产生：搜索代码确认没有绕过命令层直接写状态的路径。

## Exceptions
- 纯只读、无副作用的查询工具可以跳过预算与幂等检查，但仍需 schema 与权限检查。
