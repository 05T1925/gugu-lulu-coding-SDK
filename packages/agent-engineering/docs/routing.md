---
name: agent-engineering-routing
description: Agent 工程化的完整路由表：「我要做 X → 读哪份 Skill / Rule / 经验卡」，覆盖流式网关、Loop 语义、评测与裁判、指标口径、沙箱、动作边界、能力装配、成本、上下文、自测与会话复盘。包说明里只放常用几行，找不到对应入口时读这份。
defaultVisibility: visible
metadata:
  activity: [lookup]
  platform: [server]
  stack: [llm-agent]
  concern: [stability, code-quality]
  env: [any]
  purpose: [index]
---

# Agent 工程化路由表

| 我要做… | 读 |
|---|---|
| 把 Java/Python 里直接调 LLM 改成独立 agent 服务（unary → 流式） | Skill `streaming-agent-gateway` |
| 设计或审查一个工具循环的提交/重试/中断语义 | Skill `react-loop-settlement` |
| 给一条对话链路做「新版本 vs 老版本」回归评测 | Skill `agent-replay-evaluation` + Rule `evaluation-freeze-and-isolate` |
| 给 agent 服务加指标、看板、埋点 | Rule `telemetry-honest-metrics` |
| 拆一个 RN/前端 AI 页面，让 UI 不碰 store/bridge | Skill `frontend-agent-layering` + Rule `one-owner-layers` |
| 让每次 agent 运行都能事后复盘（trace、终态、重试关系） | Rule `event-log-as-truth`（agent-runtime 包）+ Skill `workflow-as-code`、`react-loop-settlement` |
| 上游服务加一个枚举，下游要改十几处 | Rule `upstream-enum-governance` |
| 给一个业务 Agent 从零搭评测护栏、做上线准出 | Skill `agent-eval-guardrails` + Rule `scorer-integrity` |
| 写评分器、LLM 裁判、轨迹规则或 RL reward | Rule `scorer-integrity` |
| Agent 工具要调不能重复执行的外部写操作、做中断恢复 | Rule `unknown-outcome-reconcile`、`human-in-the-loop`（agent-runtime 包） |
| 给 Agent 接 Shell/文件/脚本沙箱 | Rule `sandbox-control-plane` |
| 多租户运行时的限流、熔断、看门狗、探活 | Skill `runtime-stability-governor` |
| 让 Agent 改业务状态（建任务、扣额度、推审、改配置、宣布完成） | Rule `action-compiler-boundary` |
| 有计费/配额的 Agent 平台：积分预留结算、取消、多租户准入 | Rule `async-consistency`（backend 包）+ `unknown-outcome-reconcile` |
| 多实例 Agent 服务的会话单写、终态事件、先提交再派发 | Rule `event-log-as-truth`（agent-runtime 包）+ Skill `react-loop-settlement` |
| 流式接口的续接、去重、断线补洞 | Skill `streaming-agent-gateway` + 经验卡 L0054 |
| 写「没调用 X」「没出现 Y」这类否定断言 | Rule `scorer-integrity` |
| 意图模型分流、配置化路由、新旧实例混跑的配置变更 | Skill `runtime-stability-governor` 第 10 节 + Rule `config-and-flags`（backend 包） |
| 长会话的上下文压缩、外部记忆、业务多轮焦点 | Skill `context-window-management`（llm-agent 包） |
| 给 Skill / 专家子 Agent / 工作流做能力装配、发现与委派 | Rule `agent-capability-grant` |
| 自动调用模型的任务、提示缓存、token 账单 | Rule `llm-cost-guard`（llm-agent 包）+ Skill `agent-cost-audit` |
| 取数 + 判断 + 结论类的分析 Agent，单对象改批量 | Skill `analysis-skill-architecture`（llm-agent 包） |
| 多层超时、人工确认窗口、子 Agent 共享期限 | Rule `bounded-execution`（agent-runtime 包）的「预算成链」 |
| 判断某次 harness 改动到底有没有用 | Skill `agent-eval-guardrails` + 经验卡 L0066 |
| 带修复循环的链路怎么判稳定、评测集和裁判怎么维护、牵引指标怎么选 | Skill `agent-eval-guardrails`（后三节） |
| 给对话 Agent 注入时间、位置、当前内容等动态上下文 | Rule `runtime-context-projection`（llm-agent 包） |
| 调分类/审核/抽取类 Prompt 的准确率 | Skill `prompt-optimization-loop`（llm-agent 包） |
| 复盘 AI 编码会话，决定该补知识、规则还是检查项 | Skill `agent-session-review`（harness-dev 包） |
| 让 Agent 做接口自测、写测试 | Skill `diff-driven-self-test`（core 包） |
| Agent 工具的错误信息怎么写 | 经验卡 L0070 + Rule `tool-contracts` |
| 判断 Agent 任务是否真的完成、自动验收与放行 | Rule `completion-judgment` |
| 让 Agent 自动修 bug、审 AI 给的修复方案 | Rule `fix-at-root`（core 包） |
| Agent 账单超预期、做一次成本体检 | Skill `agent-cost-audit`（llm-agent 包） |
| Agent 宿主怎么保存「以后都允许」的授权 | Rule `agent-capability-grant` 的「持续授权按完整规则保存」 |
| 本机会话追踪、用量记录怎么存、能不能给模型看 | Rule `event-log-as-truth`（agent-runtime 包） |
| 搭 Skill 分发或市场：身份、冻结、原子发布 | Skill `skill-authoring` 的 references/skill-lifecycle.md 第 6 节 |
| Agent 总是「顺手改代码」、或自己起服务接管平台的事 | Rule `protect-others-work`（core 包） |
| 让 Agent 迭代 Skill 或 Prompt，怎么防它改评测标准 | Skill `prompt-optimization-loop`（llm-agent 包）的「改进者不碰评判标准」 |
| Agent 只读了长文档或输出的一部分就下结论 | Rule `evidence-before-done` 第 7 条 + 经验卡 L0095 |
| 给 Agent 积累的经验越来越多、开始误导它 | Skill `experience-capture` 的「修剪」 |
| 给自动化 Agent 新增自主动作 | 文档 `packages/agent-runtime/docs/long-running-dev-agent.md` |
