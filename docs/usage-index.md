# 选用索引

我在做某件事，要读哪几条？按场景查，30 秒内找到。每行最多 4 项，只列真正用得上的。

- **每次都读，表里不再重复**：Rule `redlines`、`evidence-before-done`（`wskill rules` 每次都会选中）。表里再出现 `evidence-before-done`，是指到具体哪一条。
- **进实现后按实际改动再查一次**：修 bug 时改到了存储格式，就再看「改存储或序列化格式」那一行。第一次真实任务里「上线瞬间的存量会话」这个点，就是这样补上的。也可以直接 `wskill profile --diff` 让工具从改动反推该补哪些动作。
- **表里找不到、或一件事跨了好几行**：写任务画像跑 `wskill rules --profile 画像.json`，可选的词用 `wskill rules --vocab` 查。
- **去哪读**：Rule 在 `packages/<包>/rules/<id>.md`，Skill 在 `packages/<包>/skills/<id>/SKILL.md`，卡片在 `notes/lessons/`；`wskill search <id>` 直接给路径。按需包里的规则没启用，也可以直接读原文。
- **「实测」列**：R17 / R18 表示这一行至少有一项在那次真实任务里确实用上了。R17 是一次 Java 服务修 bug，R18 是一次 RN 前端验证，两次的画像和判定都在 `tests/selection_cases/` 里。空着的行按规则的选择条件和 Skill 的触发说明给出，还没在真实任务里验证过。

## 我在做…

### 修 bug、排查

| 场景 | 读什么 | 实测 |
|---|---|---|
| 有个 bug 要修 | Rule `fix-at-root`（修在根因、覆盖全部触发路径）、`minimal-necessary-change`（先复用再新增）；Skill `tdd`（先写复现测试）；L0135 | R17 R18 |
| 找不到根因 | Skill `systematic-debugging`、`debug-investigate`；L0092（先认在哪一层坏）；L0095（搜不到不等于没有） | |
| 线上出问题了 | Rule `issue-closure`（止损、修复、验收、根因分开证明）；Skill `debug-investigate` | |
| 大盘指标变了 | Skill `metric-change-attribution`；L0125（「前 N 条」样本有偏） | |
| 钩子或检查报错了 | L0147（先核对工具链版本、PATH）；Rule `fail-open-process`（报了失败不能跳过钩子） | R18 |

### 新增功能、加接口

| 场景 | 读什么 | 实测 |
|---|---|---|
| 要加个新功能 | Skill `brainstorm` → `write-plan`；Rule `config-and-flags`（先有开关再改代码）、`minimal-necessary-change` | |
| 要调外部接口 | Rule `external-calls`（超时、错误映射、重试）、`unknown-outcome-reconcile`（不能重复执行的写）；L0071（返回成功不等于生效） | |
| 要改写接口或回调 | Rule `state-and-idempotency`；L0138（判重命中和正常返回逐字段一样）；L0126（写回只改该改的部分） | |
| 要改接口字段或协议 | Rule `external-calls`（兼容）、`upstream-enum-governance`（上游枚举）；L0133（透传保留原始值） | |
| 要写消息或定时任务 | Rule `async-consistency`、`state-and-idempotency`（幂等消费） | |
| 涉及降级、兜底或上限 | L0146（超限先丢可选部分、丢弃要留日志）；Rule `observability`（降级记原因和次数）、`minimal-necessary-change`（不为假设的异常加兜底） | R17 R18 |

### 数据模型、加字段

| 场景 | 读什么 | 实测 |
|---|---|---|
| 要加字段或改表 | Rule `schema-migration`（只加不改、可回滚、分步发布）；L0116（字段语义以实测为准）；L0133 | |
| 要设计键或做一变多 | Rule `key-dimensions`（单活动→多活动、单租户→多租户）；L0113（在值不同的环境里验证） | |
| 要写 SQL 或扫描任务 | Rule `query-performance-budget`、`data-and-privacy` | |

### 缓存、存储格式

| 场景 | 读什么 | 实测 |
|---|---|---|
| 要改存储或序列化格式 | Rule `schema-migration`（存量数据上线瞬间怎么办）、`model-visible-logged`（存的是给模型的历史时：副本要能从源头算出）；L0138（写一个读回来的往返测试） | R17 |
| 要给接口加缓存 | Rule `key-dimensions`（键能唯一定位）；L0138（命中返回和正常返回逐字段一样）；L0053（主存与投影同步） | |

### Agent：动作、工具、上下文、评测

| 场景 | 读什么 | 实测 |
|---|---|---|
| Agent 要改业务状态 | Rule `action-compiler-boundary`、`human-in-the-loop`、`completion-judgment` | |
| 要给 Agent 加工具 | Rule `tool-contracts`、`schema-at-boundary`、`agent-capability-grant`；要执行代码时加 `sandbox-control-plane` | |
| 要改 Agent 主循环 | Skill `agent-runtime-loop`、`react-loop-settlement`；Rule `bounded-execution` | |
| 要改上下文或会话历史 | Rule `model-visible-logged`、`runtime-context-projection`；Skill `context-window-management`；L0146 | R17 |
| 要改 Prompt 或换模型 | Rule `prompt-assets`；Skill `llm-evaluation`（改完要评） | |
| 要做评测或新旧对比 | Rule `evaluation-freeze-and-isolate`、`scorer-integrity`；Skill `agent-eval-guardrails`；L0066（先量噪声） | |
| 代码会自动调模型 | Rule `llm-cost-guard`（调用次数与重试上限）、`bounded-execution` | |

### 测试、验证

| 场景 | 读什么 | 实测 |
|---|---|---|
| 要写或补测试 | Skill `tdd`（先看它失败）；L0006（mock 掉的没验过）；L0140（守卫要证明自己会拦） | R17 R18 |
| 准备说做完了 | Skill `verify-gate`（`wskill gate`）；L0112（先证明被测的是新东西） | R17 R18 |
| 只验了一部分 | Rule `evidence-before-done` 第 2 条（一端验证不能说需求完成）；Skill `acceptance-matrix` | R18 |
| 基线本来就有失败 | Rule `evidence-before-done` 第 5 条（同一组改动文件前后各跑一次，只比新增） | R17 R18 |
| 测试时好时坏 | Rule `evidence-before-done` 第 5 条（有差异的用例单独重跑，确认抖动才重试） | R17 R18 |
| 要跑很久的任务 | L0064（先跑同构探针） | |

### 发布、灰度、配置开关

| 场景 | 读什么 | 实测 |
|---|---|---|
| 要加开关或灰度 | Rule `config-and-flags`；L0074（灰度要写停止条件） | |
| 客户端要发版 | Rule `client-release-safety`（开关先行、运行时版本上限）；L0145（热更新包完整性） | |
| 要部署或改线上数据 | Skill `safe-ops`、`safe-batch-cleanup`（批量删或归档）；Rule `batch-external-writes`（批量对外写） | |
| 要加或调报警 | Rule `alert-governance`；L0074（报警到响应的映射） | |
| 要提交或推送 | Rule `protect-others-work`（只暂存本任务文件）、`no-secrets-in-git`；Skill `git-hygiene` | R17 R18 |

### 客户端、前端

| 场景 | 读什么 | 实测 |
|---|---|---|
| 改 RN 或前端页面 | Rule `ui-logic-layering`（状态放 controller，UI 只绑定事件）、`one-owner-layers`；Skill `frontend-agent-layering` | R18 |
| 客户端按远程配置展示 | Rule `client-release-safety`（未知值要兜底）、`client-security`（渲染动态内容）；L0146（降级留日志） | R18 |
| 前端发请求或提交 | Rule `request-and-uncertain-state`（防重复提交、不确定状态可恢复） | |
| 改桥、WebView 或深链 | Rule `client-security`；L0142（按消息自带的来源授权）；L0143（白名单每一条都是授权） | |

### 其他

| 场景 | 读什么 | 实测 |
|---|---|---|
| 要写 Skill 或 Rule | Skill `skill-authoring`、`experience-capture`；L0016（约束做成 schema、命令和门禁） | |
| 要做一次调研 | Skill `deep-research`；L0025（分开事实、推断、未知） | |

## 还没有的

两次真实任务里撞到、库里还没有对应条目的，查了也找不到：

- 远程图片或资源运行时加载失败时，整块回到原样式而不是只换图（R18，只有一个来源，没写）。最接近的是 L0146 的「丢弃要留日志」。
- 客户端的降级日志怎么打：Rule `observability` 只管服务端。
- 截屏防护、剪贴板读取：哪些页面必须开、什么时候能读，还缺规范依据。

## 这张表怎么对过

用两次真实任务的 20 个决策点逐个对照（R17 的 10 个里 1 个是业务仓自有规则，不计入）：

- 18 个从对应场景的那一行一次查到：打开本页 → 找到分节 → 找到行 → 打开条目，4 步。其中 R18「跨时间窗用假时钟验证」只算部分覆盖：`ui-logic-layering` 只要求成功、失败、空态、竞态都有实际验证，没提到时间窗边界和假时钟。
- 1 个要查两行：R17「上线瞬间的存量会话」，开工时只会查「有个 bug 要修」，进实现后按开头那条提示再查「改存储或序列化格式」，共 6 步。`wskill rules` 也一样：画像里不写 `change-storage-format` 就选不中。
- 1 个是已知空白：R18「远程资源加载失败整块回退」，列在上面「还没有的」里。

`tests/test_usage_index.py` 检查本页引用的 Rule、Skill、卡片都存在、每行不超过 4 项；改名或删卡后会失败。
