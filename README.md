# wentao-skill

> **这是一套 AI 编程方法论工具包。**
>
> 解决两件事：写代码时，按任务把该读的规则选出来（`wskill rules`）；程序跑起来时，把同样的做法落成代码（`loom`：事件日志可回放、循环有上限、工具入参在运行时校验）。
>
> 两轮真实任务试用（一次 Java 后端修 bug、一次 RN 前端验证）：库里有对应经验的分别占 89% 和 68%。用第一轮的任务画像测，开工时默认选中率从 22% 提到 67%，不限包时选出的无关规则从 7 条降到 4 条。
>
> 按场景查该读什么：[`docs/usage-index.md`](docs/usage-index.md)。
>
> **第一次接手个人项目？** [从项目外只读接入](docs/portable-agent-kit.md)，再按任务授权逐条验收。Python 3.9+、Node 22（示例实测），示例构建另需 npm，不安装第三方包。
> 先用 `project-harness` 定位入口，`write-plan` 拆验收，`portable-agent-delivery` 跑完必需项再交付。只想接入代码，直接看 [SDK 调用](docs/sdk.md#project-context执行前的项目上下文与任务契约)。

对 AI 编程的思考与整理总结：一套**不依赖特定环境**、个人项目也能直接用的 Skill、SDK 和文档。

它由两层组成，管的是同一个命题的两个高度——**写代码的过程**和**程序跑起来的过程**：

```text
wskill（Python）                        loom（Node，runtime/）
规则选择 · 阶段状态机 · 门禁            事件日志 · turn 循环 · 代码化编排
证据 · 决策账本 · 经验卡片              工具受管 · 按需加载 Skill · 指标 · 调研
        └────────────────────┬────────────────────┘
              声明的东西必须在真实路径上被执行
```

```text
现场核实 → 选规则 → 定边界 → 测试先行的最小改动 → 分层验证 → 留痕交付
    ↑                                                        │
    └──────────── FINDING / 决策账本 / 经验卡片回流 ←──────────┘
```

## 里面有什么

| 目录 | 内容 |
|---|---|
| `packages/` | 8 个包，每个包是一组 Skill、Rule、Doc，可以按需安装 |
| [`specialized-skills/`](specialized-skills/README.md) | 显式选用的专项库：27 个独立离线检查技能、5 份固定版本公开参考；不进入默认安装 |
| `wskill/` | 过程层 SDK 和 `wskill` 命令，零依赖，Python 3.9+ |
| `runtime/` | 运行时层 SDK `loom`，零依赖，Node ≥18 ESM，91 个用例 |
| `spec/` | 标签词表 `tags.json`、工作流阶段 `workflows.json` |
| `docs/` | 方法论、Harness 模型、实践做法、工程模式、运行时模式、两层关系、两套 SDK 参考、个人工作流、经验沉淀 |
| `notes/lessons/` | 经验卡片 |
| `examples/` | 门禁配置、AGENTS.md 示例 |
| `tests/` | 过程层单测（现造物料，不依赖本仓 packages） |

### 包

| 包 | 内容 | 默认 |
|---|---|---|
| `core` | `dev-loop` 总入口、`verify-gate`、`git-hygiene`、`safe-ops`、`safe-batch-cleanup`（会自动删数据的维护任务）、`diff-driven-self-test`（从 diff 出发的接口自测）、`self-review`、`debug-investigate`、`acceptance-matrix`、`delivery-log`、`experience-capture`；规则：红线、用证据说完成、不覆盖他人工作、不外泄、单一事实源、过程不拦人、最小必要改动、问题闭环四件事、修在根因；防御性模式 | 装 |
| `methods` | `brainstorm`、`write-plan`、`tdd`（含测试反模式）、`systematic-debugging`、`dual-review`、`find-simplifications`、`metric-change-attribution`（大盘指标变化归因：结构占比 vs 自身比率） | 装 |
| `harness-dev` | `skill-authoring`、`project-harness`、`agent-note`、`workspace-onboarding`（多仓接入与 ready/partial/blocked 自检）、`agent-session-review`（复盘 AI 编码会话找卡点）、`learning-tutor`（一对一导师式学习新技术栈）；规则模板、知识时效 | 装 |
| `backend` | 按画像选中的规则：外部调用、状态与幂等、异步一致性、数据库变更、配置与开关、可观测、报警治理、批量外部写、在线查询性能预算、键的维度（缓存键与一变多改造）、数据与隐私、Java 服务 | 按需 |
| `frontend` | UI 与逻辑分层（含生命周期清理）、请求与不确定状态、客户端安全、客户端发布安全（运行时版本上限、开关先行、契约兼容）、编辑类页面状态完整性（自动保存、草稿与发布、AI 生成）；跨端学习路径文档 | 按需 |
| `llm-agent` | 工具契约必须执行、Prompt 资产、模型可见即可回放、检索诚实（空结果 ≠ 不可用）、RAG 知识生命周期（含入库准入）、模型调用成本护栏（自动调用上限、提示缓存）、运行时上下文投影；`llm-evaluation`、`realtime-voice-latency`（语音延迟预算）、`agentic-rl-training`（多轮 Agent RL）、`context-window-management`（上下文与外部记忆）、`analysis-skill-architecture`（分析类 Agent 省 token 架构）、`agent-cost-audit`（从运行轨迹找成本浪费并定位到代码）、`prompt-optimization-loop`（失败样本驱动的 Prompt 调优） | 按需 |
| `agent-runtime` | `agent-runtime-loop`、`workflow-as-code`、`progressive-skill-disclosure`、`deep-research`；规则：运行即事件日志、有界执行、schema 在边界执行、人在环不阻塞；长期运行研发 Agent 的设计判断 | 按需 |
| `agent-engineering` | `streaming-agent-gateway`（unary→stream 迁移）、`react-loop-settlement`（结算/中断语义）、`agent-replay-evaluation`（复跑评测）、`frontend-agent-layering`（五层分层）、`agent-eval-guardrails`（从零搭评测护栏）、`runtime-stability-governor`（运行时稳定性治理）；规则：evaluation-freeze-and-isolate、telemetry-honest-metrics、one-owner-layers、upstream-enum-governance、unknown-outcome-reconcile、scorer-integrity、sandbox-control-plane、action-compiler-boundary、agent-capability-grant、completion-judgment（三态完成判定） | 按需 |

### `wskill` 命令

| 类 | 命令 |
|---|---|
| 物料与安装 | `check`、`list`、`search`、`tags`、`apply`、`config`、`pref`、`scene`、`install` |
| 开发纪律 | `rules`（按任务画像选规则）、`profile`（从 diff 反推画像）、`scan`（密钥/本机路径/敏感词/大文件）、`gate`（按改动选检查）、`init` |
| 留痕 | `delivery`、`flow`（阶段状态机）、`decide` / `decisions`（决策账本）、`lesson` |
| 工具 | `fingerprint`、`redact` |

每个命令都支持 `--json`。退出码：0 ok，1 检查没通过，2 用法或环境错误。

### `loom` 运行时（`runtime/`）

| 模块 | 内容 |
|---|---|
| `core/events` | 追加式事件日志、`(streamId, seq)` 游标、SSE 帧与解析 |
| `core/schema` | 一个 JSON Schema 子集校验器 + 宽松 JSON 解析 + 指令格式化 |
| `core/tools` | 工具注册与执行：入参校验、超时**竞速**、abort 传播 |
| `core/provider` | OpenAI / Anthropic / mock，统一成五类事件 |
| `core/agent` | 显式 turn 循环、五个 hook、重试、结构化输出一次修复轮 |
| `core/skills` | `SKILL.md` 索引与懒加载（TTL 5 分钟） |
| `flow/flow` | `phase/agent/parallel/subflow/script/map` + 有界并发 + checkpoint |
| `observe/metrics` | counter / timer / funnel / 采样 / 可插拔 sink |
| `research/deep-research` | 递归搜读 → 去重均衡 → 对抗核验 → 带出处的报告 |

## 快速开始

```bash
cd wentao-skill

# 1. 自检（过程层 + 运行时层）
bin/wskill check && python3 -m unittest discover -s tests -t . -q
(cd runtime && npm test)

# 2. 投影 + 装到本机各 Agent（install 默认只打印计划，加 --apply 才执行）
bin/wskill apply
bin/wskill install --bin --host claude,codex,agents --apply

# 3. 按技术栈加装包
echo '{"harness":{"packages":{"backend":{"include":true},"agent-runtime":{"include":true}}}}' | wskill config set
wskill install --apply

# 4. 给任意一个个人项目接入
cd ~/code/my-project
wskill init --apply            # 只新增，不覆盖已有文件
wskill gate --dry-run

# 5. 打开本仓的提交 / 推送钩子（一条命令）
git config core.hooksPath .githooks
#    提交前：敏感信息扫描 + 轻量门禁（物料 / 投影 / 空白，约几秒）；推送前：逐提交扫描
#    绕过：git commit --no-verify 可用，但请在提交信息里写明原因

# 6. 运行时：两个示例都能离线跑
cd wentao-skill/runtime && node examples/quickstart.mjs && node examples/flow-research.mjs
```

`~/.local/bin` 需要在 PATH 里。

## 设计原则

1. **事实优先**：只认代码、Git 和真实运行结果；一个事实只在一处写全。
2. **边界优先**：每块代码有唯一 owner，依赖单向；有副作用的操作分级授权。
3. **证据定义完成**：每层证据只证明它那一层，没验的要说没验；阶段产物没写不推进。
4. **契约与运行时同构**：声明了 schema、超时、并发、权限，就有代码在执行路径上读它，并有测试证明。
5. **过程不拦人，底线不让步**：流程问题记成 FINDING 继续做；不覆盖别人的工作、不泄密、不越权。
6. **上下文是预算**：没装的不进上下文；规则按任务画像惰性选择；Skill 索引进 prompt、正文按需加载。
7. **约束靠工程手段**：schema + 命令 + 门禁，不靠提示词临场提醒。
8. **只建必要的工程**：每条规则都要说得出挡的是哪个真实问题；能整块删掉。

详见 [docs/methodology.md](docs/methodology.md)、[docs/harness-model.md](docs/harness-model.md)、[docs/practice-patterns.md](docs/practice-patterns.md)、[docs/two-layers.md](docs/two-layers.md)、[docs/agent-runtime.md](docs/agent-runtime.md)、[docs/workspace-and-knowledge.md](docs/workspace-and-knowledge.md)。

## 经验怎么沉淀进来

**只沉淀方法，不带走具体资产。** 流程见 [docs/experience-to-skill.md](docs/experience-to-skill.md)：

1. 在 `.wskill/denylist.local.txt` 里写上不想公开的名字（项目代号、私有系统名、人名等，这个文件不进 Git）
2. 用 `wskill lesson new` 记下经验，写成通用说法
3. `wskill scan --worktree` 0 命中后再提交
4. 同类经验出现两三次，就升级成 Rule、Skill 或门禁检查

## 致谢与出处

- `methods` 包的 `brainstorm`、`write-plan`、`tdd`、`systematic-debugging` 参照开源方法论 [Superpowers](https://github.com/obra/superpowers)（MIT）的思路用中文重写，并按本仓的规则做了调整。
- 防御性模式、决策记录格式、「模型可见即可回放」等工程规则参照了一个开源 Agent 框架的贡献规范，均已改写为通用说法。
- 其余内容是实习中的思考与整理总结。

## 维护本仓

```bash
wskill gate --all    # 两版 Python 单测、运行时单测、物料检查、投影可用、敏感信息与大文件扫描、空白检查
```

改 SDK 先补测试；改物料后跑 `wskill check` 和 `wskill apply`；新增 Skill 后重新 `wskill install --apply`；改 `runtime/` 后跑 `(cd runtime && npm test)`。
