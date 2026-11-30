# Agent 工程化与服务化

这个包管「把大模型能力落进真实后端服务、并在真实流量下可观测可回归」这件事。
它和另外两个包的分工：

| 包 | 管什么 | 什么时候看 |
|---|---|---|
| `llm-agent` | 调模型的应用层规则：工具契约、Prompt 资产、检索诚实、评测纪律、语音延迟 | 写 LLM 应用逻辑 |
| `agent-runtime` | 运行时 SDK 的做法：事件日志、有界执行、schema 在边界、代码化编排、调研 | 写/用运行时 |
| **`agent-engineering`** | **服务化与工程落地**：流式网关迁移、Loop 语义、复跑评测、评测护栏、指标口径、可观测性、稳定性治理、沙箱、前端分层 | 把 agent 接入真实服务、做回归、搭看板、拆 UI |

## 路由：我要做 X → 读哪个

| 我要做… | 读 |
|---|---|
| 把 Java/Python 里直接调 LLM 改成独立 agent 服务（unary → 流式） | Skill `streaming-agent-gateway` |
| 设计或审查一个工具循环的提交/重试/中断语义 | Skill `react-loop-settlement` |
| 给一条对话链路做「新版本 vs 老版本」回归评测 | Skill `agent-replay-evaluation` + Rule `evaluation-freeze-and-isolate` |
| 给 agent 服务加指标、看板、埋点 | Rule `telemetry-honest-metrics` |
| 拆一个 RN/前端 AI 页面，让 UI 不碰 store/bridge | Skill `frontend-agent-layering` + Rule `one-owner-layers` |
| 让每次 agent 运行都能事后复盘（trace、终态、重试关系） | 经验卡 L0021–L0023、L0030 |
| 上游服务加一个枚举，下游要改十几处 | Rule `upstream-enum-governance` + 经验卡 L0035 |
| 给一个业务 Agent 从零搭评测护栏、做上线准出 | Skill `agent-eval-guardrails` + Rule `scorer-integrity` |
| 写评分器、LLM 裁判、轨迹规则或 RL reward | Rule `scorer-integrity` + 经验卡 L0042 |
| Agent 工具要调不能重复执行的外部写操作、做中断恢复 | Rule `unknown-outcome-reconcile` + 经验卡 L0044 |
| 给 Agent 接 Shell/文件/脚本沙箱 | Rule `sandbox-control-plane` |
| 多租户运行时的限流、熔断、看门狗、探活 | Skill `runtime-stability-governor` + 经验卡 L0039–L0041 |

## 四条硬规则

1. **冻结才可比**：评测和对照，输入与版本都要先冻成不可变标识（L0031、Rule `evaluation-freeze-and-isolate`）。
2. **未知不猜成已知**：指标里无法分类的，报 `unclassified`，不归 hit、不补 100%（L0032、Rule `telemetry-honest-metrics`）；
   裁判故障不是低分，单独记状态（Rule `scorer-integrity`）。
3. **结果未知不重发**：没拿到回包不等于没执行；先落待核对标记、按业务键对账、旧代次写入一律拒绝
   （Rule `unknown-outcome-reconcile`）。
4. **一个 owner 一层**：UI 不拥有业务事实源，bridge/协议收敛在 adapter，越界由门禁挡（L0033、Rule `one-owner-layers`）。

## 一条跨服务规则

- **上游的词只翻译一次**：跨服务枚举渗进 N 个文件时，建唯一防腐层 + 枚举遍历契约测试 +
  未知值兜底 + 能力协商（Rule `upstream-enum-governance`、L0035）；规则还要写进 Agent 会读的
  规范并由门禁强制，否则 AI 会就近再造方言（L0036、L0037）。
