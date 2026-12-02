---
id: agent-capability-grant
level: must
description: 给 Skill、专家子 Agent、工作流或工具做能力装配与授权时读：能力声明解析失败或为空一律拒绝、不降级成「无限制」；召回结果不构成授权，召回后逐条回读权威源复核；可用性用枚举区分停用/配错/引用丢失；运行开始时固定能力版本；子 Agent 交回的事实用真实工具轨迹核验。
defaultVisibility: visible
when:
  operations: [code-change, design]
  surfaces: [server, llm]
  effects: [permission]
phases: [design, implement, review]
verification: [fail-closed-manifest, recall-is-not-grant, availability-enum, pinned-capability-version, evidence-backfilled]
metadata:
  activity: [design, implement, review]
  platform: [server]
  stack: [java, python, node, llm-agent]
  concern: [security, stability]
  env: [any]
  purpose: [general]
---

# agent-capability-grant：能力范围失败即关闭

**根因**：平台把 Skill 做成「可声明能力的业务单元」后（能调哪些接口、查哪些知识、跑哪些流程），
最危险的不是声明写错，而是**写错被当成没写**——一个只该查品牌的技能退化成全能力 Agent。
同类问题还有：检索索引滞后变成越权通道、运行到一半能力被新版本替换、子 Agent 说「查到了」其实是猜的。

本规则是 `schema-at-boundary`（声明的契约必须执行）在「能力装配」这一层的增量，与 `action-compiler-boundary`
（动作执行前校验）配合：本规则管**谁拿到什么能力**，那条管**拿到后每次动作能不能做**。

## Scope
- Skill / 专家子 Agent / 工作流 / RPC 工具的声明、解析、召回、装配、委派。
- 能力发现接口（按需求搜可用能力）与渐进式装配（先发现、再加载）。

## Required practices

**声明解析失败即拒绝**
- 能力清单（manifest）格式错误、引用不存在、归属校验不过：抛错并标 `MISCONFIGURED`，不当作「没绑定」。
- 声明了接口但一条都没解析出来：显式写成「拒绝全部」（例如 `[-1]`），不能是空列表。
- 没声明接口的知识型技能，不能因为被父任务委派就继承父任务的接口权限。
- `required` 表示「装配时必须解析到」，不表示「每次执行都要调用」。

**召回不构成授权**
- 检索/向量召回只产出候选；装配前逐条回读权威源复核**存在、对当前用户可见、已启用**。
- 授权信息不写进检索索引；索引滞后、相似度高都不能放行。
- 可执行性在候选阶段判定：含白名单外接口或写接口的工作流，在候选里就标不可用，不等模型选中再失败。

**可用性是枚举，不是一段话**
- 至少区分：`AVAILABLE / DISABLED / MISCONFIGURED / REF_MISSING / NOT_PERMITTED`。
  模型对「被停用」应换方案，对「配错了」「引用被删」应报给人修——混成一句中文，模型只能猜。

**运行期一致性**
- 运行开始时固定能力内容与版本（含清单哈希）；中途发布新版本不影响在跑的任务。
- trace 记录选了哪个能力、版本号**和**清单哈希（同版本号可能被原地改过）。
- 按需加载的专家数量有上限；加载后走与常驻能力**同一条**执行与审批路径，不复制一套语义。

**交回的事实要有轨迹证据**
- 子 Agent 结论用结构化格式（状态、摘要、事实列表、证据引用、缺失证据）。
- 运行时用真实工具调用记录回填每条事实的「证据是否成立」；对不上的「已确认」自动降级为「疑似」。

**召回排序用相对判定**
- 能力路由看第一名与第二名的差距，不用未经评测的固定向量阈值；专有名词命中走关键词通道。

**持续授权按完整规则保存**
- 用户给的「以后都允许」要按完整规则存（工具 + 命令或路径范围），不能按工具名缓存放行，否则「允许在 X 目录执行」会被放大成「允许这个工具做任何事」。
- 旧请求的事件不能用来确认新请求的授权或插话；会话中断后把仍在运行的任务标为「结果待确认」。

## Forbidden practices
- 「空 = 不限制」「解析失败 = 不限制」。
- 用相似度分数或召回排名代替权限判断。
- 为了让模型「能干活」临时放开白名单，且不留开关与记录。
- 模型自述「已查到」直接计入事实。

## Verification
- 单测：坏清单、空清单、引用被删、跨用户引用 → 均为拒绝且原因可区分。
- 单测：索引里有但权威源已停用的能力 → 不进入装配。
- 用例：运行中发布新版本，在跑任务的清单哈希不变。
- 用例：子 Agent 声称确认但轨迹里对应调用失败 → 降级为疑似。
- 用例：用户对「工具 + 目录 X」给了持续授权后，同一工具换到目录 Y 或换一条命令仍要再次授权；会话中断前的旧授权事件不能确认新请求。

## Tool handoff
- 能力路由/召回的阈值选择：Skill `progressive-skill-disclosure`。
- 动作执行前的顺序校验：Rule `action-compiler-boundary`。

## Exceptions
- 纯说明文档类技能（不装配任何能力）可跳过清单解析；须在描述里写明它不授予能力。
