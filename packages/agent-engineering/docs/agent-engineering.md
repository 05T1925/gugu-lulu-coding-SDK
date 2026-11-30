---
name: agent-engineering-overview
description: Agent 服务落地全景：网关迁移（unary→stream）、ReAct Loop 结算/中断语义、复跑评测冻结与隔离、指标口径（分母/未知/分位）、前端五层分层；本包与 llm-agent / agent-runtime 的分工说明。做 agent 服务端、对话链路迁移、评测平台、指标看板时读。
metadata:
  activity: [design, implement, review, measure]
  platform: [server, android, ios]
  stack: [llm-agent, python, java, react-native]
  concern: [stability, performance, code-quality]
  env: [any]
  purpose: [general]
---

# Agent 工程化：从能跑到可回归

`llm-agent` 管「怎么调模型」，`agent-runtime` 管「怎么搭运行时」。这一篇管第三件事：
**把 agent 能力落进真实后端，并在真实流量下可观测、可回归、可分层维护。**

它对应一个具体的演进：一个原本在业务代码里直接调 LLM 的问答服务，逐步拆成
「独立 agent 服务 + 流式网关 + 复跑评测 + 指标看板 + 分层前端」。每一步都有它自己的坑。

## 一条链路的五个断面

```text
① 网关迁移          ② Loop 语义         ③ 复跑评测        ④ 指标/观测       ⑤ 前端分层
unary→stream        结算/中断/预算        冻结/隔离/四门槛   分母/未知/分位      owner/binding/门禁
```

每一层都可能「看着能跑，实际不可靠」：

| 断面 | 看着能跑 | 实际不可靠的地方 |
|---|---|---|
| 网关迁移 | 首帧返回了 | 并行生成被下游顺序消费，暗路没删 |
| Loop 语义 | 模型回答了 | 工具执行了但没落库、交互态重跑兄弟工具 |
| 复跑评测 | 流水线退出 0 | observed 当基线、分支名当版本 |
| 指标 | 延迟数字很低 | 截断成上限、未知归 hit、空补 100% |
| 前端 | 页面能用 | UI 直连 store/bridge、无契约越界 |

## ① 网关迁移：先写「动 / 不动 / 删」

把 LLM 调用从语言 A 挪到语言 B，同时 unary 升 server-stream。三个纪律：

- **首帧保兼容**：第一帧就是旧的完整响应，旧消费者零改动。
- **并行生成、顺序转发**：并发换延迟，顺序换确定性。
- **范围是张表**：只迁 LLM 调用，决策链和落库不动，历史暗路迁完就删。

细节见 Skill `streaming-agent-gateway`、经验卡 L0029。

## ② Loop 语义：什么算一个可提交单元

ReAct 循环最容易被低估的是「结算」：工具执行了、历史写了、消息发了，三者不是一回事。
核心是定义「已结算的成对消息」——一个 assistant 提案加它的全部 tool 观察才是一个单元。
交互态（授权/澄清/回执）结束当次 run，而不是挂住等。预算收尾和正常完成分开统计。

细节见 Skill `react-loop-settlement`、经验卡 L0030。

## ③ 复跑评测：冻结才可比

「新版本比老版本好」是一个因果断言，前提是唯一变量。所以：冻结 SHA、同输入隔离、
observed 不当基线、四类通过条件分离。确定性录制管工程回归，真实模型管质量。

细节见 Skill `agent-replay-evaluation`、Rule `evaluation-freeze-and-isolate`、经验卡 L0031。

## ④ 指标与观测：经得起误读

指标的价值在于「不误导」。一条「看着低」的延迟如果没有说清有效样本规则，就是误导。
三件事写清：定义（起止点）、未知归类（不猜成 hit）、分母（是什么的比率）。

细节见 Rule `telemetry-honest-metrics`、经验卡 L0032。

## ⑤ 前端分层：一层一个 owner

UI 不应该拥有业务事实源。五层各有唯一 owner，越界靠 AST + ESLint + 门禁挡，
角色由账号判定而非目录。核实际 import，不核命名。

细节见 Skill `frontend-agent-layering`、Rule `one-owner-layers`、经验卡 L0033。

## 与另外两个包的关系

- `llm-agent`：模型调用逻辑、Prompt 资产、检索诚实、评测纪律、语音延迟——「模型怎么答」。
- `agent-runtime`：事件日志、有界执行、代码化编排、schema 在边界——「运行时怎么稳」。
- **`agent-engineering`**：网关迁移、Loop 结算、复跑评测、指标、分层——「服务怎么落地」。

三者可以独立安装，但当一个项目从 demo 走向线上，通常三个都会需要。

## 采用顺序（从最小可用到生产）

1. 先有 Loop 语义（Skill `react-loop-settlement`）——这是 correctness 的地基。
2. 再接入观测（Rule `telemetry-honest-metrics`）——没有数据无法判断改动好坏。
3. 然后做复跑评测（Skill `agent-replay-evaluation`）——有了观测才知道要测什么。
4. 网关迁移和前端分层按项目实际需要（是不是拆服务、有没有 UI 协作）。

不要跳过 1 直接做 3——没有正确的 Loop 语义，评测测的也是错的。
