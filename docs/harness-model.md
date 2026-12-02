# Harness 模型：包、选择、投影、场景、偏好

这一版来自实习中对 AI 工作台包化改造的思考：从「按分支组织能力」改为「一条主线 + 包 + 个人安装」。核心问题是**上下文预算**：能力越攒越多，全量塞给 Agent 只会让它更难找到对的那条；没装的东西就不该进它的上下文。

## 一张图

```text
packages/<包>/ (源文件，进 Git)                  个人选择 ~/.wskill/personal.json
  ├─ package-info.json                              仓库默认 wskill.config.json
  ├─ AGENTS.md   包说明                                       │
  ├─ preferences.json                                         ▼
  ├─ skills/<名>/SKILL.md      ──┐               ┌─ 合并：include + visibility
  ├─ rules/*.md                  ├─ wskill apply ─┤
  └─ docs/*.md                 ──┘               └─ 指纹没变就不重投
                                                          │
                                                          ▼
                         投影（生成物，不进 Git，带「wskill 生成」标记）
                         .agents/skills/<名>/   AGENTS.gen.md   RULES.gen.md   DOCS.gen.md
                         .claude/skills → .agents/skills    .codex/skills → .agents/skills
                                                          │
                                       wskill install ──► ~/.claude/skills 等（软链，全局可用）
```

## 包

一个包 = 一个领域（职能或技术栈）。本仓的包：

| 包 | 内容 | 默认 |
|---|---|---|
| `core` | dev-loop、verify-gate、git-hygiene、safe-ops、safe-batch-cleanup、diff-driven-self-test、self-review、debug-investigate、delivery-log、experience-capture、acceptance-matrix；红线、最小必要改动、问题闭环、修在根因等 9 条规则；防御性模式 | 装 |
| `methods` | brainstorm、write-plan、tdd、systematic-debugging、dual-review、find-simplifications、metric-change-attribution | 装 |
| `harness-dev` | skill-authoring、project-harness、agent-note、workspace-onboarding、agent-session-review、learning-tutor；规则模板、知识时效 | 装 |
| `backend` | 外部调用、状态与幂等、异步一致性、数据库变更、配置与开关、可观测、报警治理、批量外部写、在线查询性能预算、键的维度、数据与隐私、Java 服务（按画像选中） | 按需 |
| `frontend` | UI 与逻辑分层、请求与不确定状态、客户端安全、客户端发布安全、编辑类页面状态完整性；跨端学习路径 | 按需 |
| `llm-agent` | 工具契约必须执行、Prompt 资产、模型可见即可回放、检索诚实、RAG 知识生命周期、模型调用成本护栏、运行时上下文投影；llm-evaluation、agentic-rl-training、context-window-management、analysis-skill-architecture、agent-cost-audit、prompt-optimization-loop | 按需 |
| `agent-runtime` | 主循环、代码化编排、渐进式 Skill、深度调研；运行即事件日志、有界执行、schema 在边界执行、人在环不阻塞；长期运行研发 Agent 文档 | 按需 |
| `agent-engineering` | 流式网关迁移、ReAct Loop 结算/中断、复跑评测冻结与隔离、指标口径（分母/未知/分位）、前端五层分层、评测护栏、运行时稳定性治理；结果未知对账、评分器完整性、沙箱控制面、Agent 动作边界、能力装配失败即关闭、三态完成判定等规则 | 按需 |

## 选择（include + visibility）

| visibility | 效果 |
|---|---|
| `visible` | Skill 投影进 `.agents/skills/`（宿主自动发现）；Rule/Doc 进 `RULES.gen.md`/`DOCS.gen.md` 索引 |
| `searchable` | 不进入口和索引，`wskill search` 能搜到（默认值） |
| `hidden` | 都不出现 |

合并规则：

1. 两层（仓库默认 `wskill.config.json`、个人 `~/.wskill/personal.json`）**逐项**合并，个人层写了就用个人层。
2. 单项 include 优先于包级 include；都没写就是不选。
3. visibility 两层都没写，用源文件的 `defaultVisibility`，再没有是 `searchable`。

```bash
wskill list --all                     # 每份物料装没装、可见性
wskill config get                     # 两层原文
echo '{"harness":{"packages":{"backend":{"include":true}}}}' | wskill config set   # 整体替换个人层
```

`config set` 是**整体替换**个人层的 harness，不是合并补丁：先 `config get` 拿到原值，在上面改。

## 投影的安全规则

- 生成物带 `<!-- wskill 生成` 标记，只更新和删除带标记的东西。
- 目标位置有 Git 跟踪的文件、你自己的 Skill 目录或软链时，跳过并报诊断，**不覆盖**。
- 同名 Skill：`check` 报 error；投影时按包 ID 取第一份并 warning——一个包出错不让别的包的 Skill 消失。
- 指纹只算投影读到的输入；`apply --if-changed` 没变就不动，`apply --check` 只看不做。
- `--target <项目>` 可以投影到任意项目目录，索引里的链接按相对路径算。
- 软链只删指向本工具所管源的那些；写入用临时文件加 rename，失败时换回旧文件；内容没变不写，保持修改时间和指纹稳定；输出格式变了改一个 seed，让旧检出也重新生成。

## 场景

一组存好的选择，按任务切换：

| 场景 | 效果 |
|---|---|
| `default` | 清掉个人选择，回到仓库默认 |
| `zero` | 零注入：不改选择，但 Skill 只能手动调用（写 `disable-model-invocation: true` 和 Codex 的 `allow_implicit_invocation: false`），不生成三份 `.gen.md` |
| `all` | 每个包整包选中 |
| 个人场景 | `wskill scene save backend-day --name 后端日常` |

切换前先看差异（`--dry-run`），确认加 `--yes`。当前选择没存成场景时切走会丢，命令会提醒先 save。

## 偏好

包在 `preferences.json` 声明「因人而异」的行为，只支持 `boolean` 和 `enum`（enum 每个选项写含义）。使用者存个人值：

```bash
wskill pref list
wskill pref set core/git.autoPush true
wskill pref get core/verify.tdd
```

Skill 里要读偏好再决定行为；读失败按安全默认继续并记 FINDING，调用方不另存默认值。

## 约束靠工程手段落实

能让机器检查的约束，不写进提示词等 Agent 自觉，而是做成三层：

| 层 | 本仓 | 作用 |
|---|---|---|
| 协议 | `spec/tags.json`、`spec/workflows.json`、物料头部字段 | 格式和取值只在一处定义 |
| 执行 | `wskill check / apply / rules / gate / scan` | 按协议读、检查、生成；结构化输出 |
| 把关 | `.wskill/gate.json` + pre-commit | 合入前拦下，而不是在对话里临场提醒 |

检查分级：能做到**不漏、不误伤**的进 error（拦）；会漏或要靠判断的只做 warning（提示）。新增检查先问会不会误伤，会就先做 warning，观察一段时间再升级。检查要查全：词表、schema、检查代码一改，没动过的旧物料也要重过，按改动筛会漏掉它们；一份物料不合规只跳过它自己并报诊断，结果不完整时 `diagnostics` 不为空，调用方必须看。
