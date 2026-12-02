# Agent 工程化与服务化

这个包管「把大模型能力落进真实后端服务、并在真实流量下可观测可回归」这件事。
它和另外两个包的分工：

| 包 | 管什么 | 什么时候看 |
|---|---|---|
| `llm-agent` | 调模型的应用层规则：工具契约、Prompt 资产、检索诚实、评测纪律、语音延迟 | 写 LLM 应用逻辑 |
| `agent-runtime` | 运行时 SDK 的做法：事件日志、有界执行、schema 在边界、代码化编排、调研 | 写/用运行时 |
| **`agent-engineering`** | **服务化与工程落地**：流式网关迁移、Loop 语义、复跑评测、评测护栏、指标口径、可观测性、稳定性治理、沙箱、动作边界、前端分层 | 把 agent 接入真实服务、做回归、搭看板、拆 UI |

## 路由：常用入口

| 我要做… | 读 |
|---|---|
| 把直接调 LLM 改成独立 agent 服务（unary → 流式） | Skill `streaming-agent-gateway` |
| 设计或审查工具循环的提交/重试/中断语义 | Skill `react-loop-settlement` |
| 给业务 Agent 搭评测护栏、判断 harness 改动有没有用 | Skill `agent-eval-guardrails` + Rule `scorer-integrity` |
| 工具要调不能重复执行的外部写操作 | Rule `unknown-outcome-reconcile` |
| 让 Agent 改业务状态 / 做能力装配与委派 | Rule `action-compiler-boundary`、Rule `agent-capability-grant` |
| 自动调用模型、提示缓存、动态上下文注入 | Rule `llm-cost-guard`、Rule `runtime-context-projection`（llm-agent 包） |

其余 30 条路由（复跑评测、指标口径、沙箱、稳定性治理、分析 Agent、Prompt 调优、会话复盘、自测等）
见本包文档 `packages/agent-engineering/docs/routing.md`。

## 六条硬规则

1. **冻结才可比**：评测和对照，输入与版本都要先冻成不可变标识（Rule `evaluation-freeze-and-isolate`、Skill `agent-replay-evaluation`）。
2. **未知不猜成已知**：指标里无法分类的，报 `unclassified`，不归 hit、不补 100%（Rule `telemetry-honest-metrics`）；
   裁判故障不是低分，单独记状态（Rule `scorer-integrity`）。
3. **结果未知不重发**：没拿到回包不等于没执行；先落待核对标记、按业务键对账、旧代次写入一律拒绝
   （Rule `unknown-outcome-reconcile`）。
4. **模型只提议，命令层裁决**：模型输出结构化 Action，经确定性校验后才改业务状态；
   金额、处罚类动作只出草案（Rule `action-compiler-boundary`）。
5. **一个 owner 一层**：UI 不拥有业务事实源，bridge/协议收敛在 adapter，越界由门禁挡（L0033、Rule `one-owner-layers`）。
6. **能力范围失败即关闭**：能力声明解析失败或为空就拒绝，不降级成无限制；召回不构成授权
   （Rule `agent-capability-grant`、L0061）。

## 一条跨服务规则

- **上游的词只翻译一次**：跨服务枚举渗进 N 个文件时，建唯一防腐层 + 枚举遍历契约测试 +
  未知值兜底 + 能力协商（Rule `upstream-enum-governance`）；规则还要写进 Agent 会读的
  规范并由门禁强制，否则 AI 会就近再造方言（L0036、L0016）。
