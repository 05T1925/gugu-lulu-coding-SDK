# 方法论：5 个立场、18 条规则

这些规律来自两个方向：读过几个成规模的 AI 开发工作台（几百个 Skill、几十条规则、上百个仓库、多端门禁脚本）和一个开源 Agent 框架的工程规范；也读过几个生产级 Agent 运行时的代码。只保留**通用、个人项目也能用的部分**。具体做法的整理见 `practice-patterns.md`，Harness 机制见 `harness-model.md`，运行时见 `agent-runtime.md`。

## 5 个立场

| 立场 | 含义 |
|---|---|
| 事实优先 | 只认现场事实（代码、Git、真实运行结果），文档、记忆和推理都不算；一个事实只在一处写全 |
| 边界优先 | 每块代码、每份资产、每个写操作都有唯一 owner，依赖单向 |
| 证据定义完成 | 做完的标准是拿到对应层级的验证证据；没验的就说没验 |
| 契约与运行时同构 | 声明了 schema、超时、并发、权限，就必须有代码在执行路径上读它，并有测试证明它生效 |
| 流程不拦人，安全不放水 | 流程性检查只记 FINDING、不停任务；资产安全、凭证和授权的边界不能越过 |

一句话：**过程 fail-open，结论 fail-closed；声明 fail-loud。**

## 16 条规则

| # | 规则 | 落在哪 |
|---|---|---|
| R1 | 先核实现场（仓库、分支、HEAD、真实入口），再下结论；代码和文档冲突时以代码为准；查不到就写「未知」 | `dev-loop` 第 1 步 |
| R2 | 一个事实只有一个权威位置；生成物不手改；废弃的删掉 | 规则 `single-source-of-truth` |
| R3 | 过程不拦人，结论不放水 | 规则 `fail-open-process`、`evidence-before-done` |
| R4 | 写操作分级授权：plan（只读）→ execute（重核 + 指纹 + 最多写一次）→ resume（只读）；危险操作每次单独授权；不确定不重试；不走后门 | `safe-ops`、`wskill.evidence` |
| R5 | 每块代码有唯一 owner，依赖单向；改动前说清入口、owner、文件、方向和验证切片 | `dev-loop` 第 2 步、规则 `ui-logic-layering` |
| R6 | 全局分析，局部落地；同一处要加第二个补丁时升级为抽模型或写方案 | `dev-loop` 第 2～3 步 |
| R7 | Git 现场卫生：不 stash/reset/force；开工取基线，集成前重取；一个 commit 一件事 | `git-hygiene`、规则 `protect-others-work` |
| R8 | 凭证、隐私、本机路径、大文件不进 Git；连接信息不进代码 | 规则 `no-secrets-in-git`、`config-and-flags`，`wskill scan` |
| R9 | 能力先做成命令，输出结构化（ok / diagnostics / 退出码）；约束做成 schema + CLI + 门禁，不靠提示词临场提醒 | `wskill` 全部子命令、`harness-model.md` |
| R10 | 可演进：字段只加不改，改含义就换版本；新开关默认关；关键资产加哈希锁 | 规则 `schema-migration`、`prompt-assets` |
| R11 | 验证分层：每层只证明它那一层；跳过要说出来；连续三次失败就停 | `verify-gate`、`wskill gate`、`acceptance-matrix` |
| R12 | 在使用过程中留痕，并且能读回来：交付记录、阶段文件、决策账本、经验卡片 | `delivery-log`、`wskill flow/decide`、`experience-capture` |
| R13 | **上下文是预算**：没装的不进上下文；规则按任务画像惰性选择；包说明只写别处没有的 | `wskill apply`、`wskill rules` |
| R14 | **先失败的测试，再实现；先根因，再修复** —— 识别「这次可以跳过」的念头就是要走流程的信号 | `tdd`、`systematic-debugging` |
| R15 | **计划不留占位**：每步 2～5 分钟、精确路径、完整代码、精确命令和预期输出 | `write-plan` |
| R16 | **决策写下放弃了什么**：备选方案必填；被推翻就新写一条，不改旧的 | `agent-note`、`wskill decide` |
| R17 | **声明的上限，在运行时执行**：轮数、超时、并发、深度、预算都有显式值，且每个上限有一条测试证明它生效 | 规则 `bounded-execution`、`schema-at-boundary` |
| R18 | **运行即日志，恢复靠游标**：一次运行的外部可见事件可回放；断线用序号续传，崩溃用 checkpoint 续跑，不靠进程内存 | 规则 `event-log-as-truth`、`human-in-the-loop` |

## 一次任务的完整形态

```text
接到任务
  ├─ 分流：线上故障 → debug-investigate；有副作用 → safe-ops；想法不清 → brainstorm；普通开发 → dev-loop
  ├─ 核实现场：git status / HEAD / AGENTS.md / 真实入口 / 事实源，记 BASE_REF
  ├─ 选规则：wskill rules --profile 画像 → 读 required，补 unresolved
  ├─ 建交付：wskill delivery create + wskill flow start（阶段文件逐个填）
  ├─ 定边界：入口 → owner → 文件 → 方向 → 验证切片；复杂的先 write-plan
  ├─ 实现：tdd 红-绿-重构；不顺手重构，不碰别人的 WIP，新开关默认关
  ├─ 分层验证：wskill gate；acceptance-matrix；没验的写明
  ├─ 自审：self-review（高风险用 dual-review），关键结论 wskill decide
  └─ 留痕交付：git-hygiene 提交 / flow advance 走完 / delivery close（先问用户）/ experience-capture
```

如果这次任务是在**写一个 Agent 应用**（而不是普通业务代码），在第 3 步之前加一段：

```text
  ├─ 定运行时契约：状态存哪（事件日志）、一步完成的判定（工具结果/结构化输出）、
  │               上限（轮数/超时/并发/预算）——这三项没有就不进入实现
  ├─ 编排写成代码：phase/agent/parallel/subflow，step id 稳定、checkpoint 可续跑
  └─ 验证加一条：每个声明过的上限，都有一条测试证明它在执行路径上生效
```

## 为什么这样设计

- **Agent 最大的风险不是写错代码，而是在错误的现场、基于错误的事实写代码**，所以 R1 放在第一位。
- **Agent 很擅长生成「看起来完成了」的输出**，所以完成必须由外部证据定义（R3、R11），阶段产物没写就不让推进（R12）。
- **Agent 会被流程卡住，也会为了绕过流程做出危险动作**，所以流程问题一律放行并记录，危险动作一律不放（R3、R4、R7）。
- **Agent 读命令输出比读网页、看截图可靠得多**，所以能力要做成结构化的命令（R9）。
- **上下文越多越难找到对的那条**，所以安装、可见性、按画像选规则都是为了少注入（R13）。
- **Agent 最会找「这次可以跳过」的理由**，所以方法论写成铁律 + 借口表 + 红旗清单（R14、R15）。
- **模型进步比工程快**：只为补当前模型短板而加的流程，要能整块删掉；每条规则都要说得出它挡住的真实问题。
