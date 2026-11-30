# 工作区与知识：让「现在的系统是什么样」可以被查、被验、被更新

一个成熟的 AI 开发工作区，真正值钱的不是 Skill 数量，而是三件事：**规则只有一个源**、**就绪有一个可计算的状态**、**知识绑定了源码基线**。这份文档整理的是这三件事的通用做法。

## 1. 工作区是载体，不是仓库集合

```text
workspace/
├─ README.md            # 规则唯一源；AGENTS.md / CLAUDE.md 是指向它的软链
├─ repo-register.json   # 仓库清单：名字、路径、业务域、用途
├─ docs/                # 知识层 + 活动层 + 资产索引
├─ skills/              # Skill 唯一实现目录
├─ agents/              # 子 Agent 定义（每个有明确职责和输入输出）
├─ repos/               # 业务源码
├─ setup.sh             # 幂等接入
└─ workspace doctor     # 自检
```

三条硬约定：

1. **单一规则源**。多宿主（Claude / Codex / Cursor / …）只放软链，不放副本；副本一定会漂移，漂移之后 Agent 会按旧规则干活。
2. **Skill 只有一个实现目录**。`.agents/skills/<名>` 是指向 `skills/<名>` 的相对软链；禁止写转发版 `SKILL.md`。
3. **接入只新增**。已有个人配置、软链冲突、被 Git 跟踪的文件一律跳过并报告，不覆盖。

## 2. 就绪是一个状态，不是一句话

```text
ready    核心仓库、必要 Skill 都在，origin 无冲突
partial  能用，但列出缺项
blocked  有冲突，先解决再继续
```

- ready 要有**显式条件**（如 `missingCore / missingSkills / originConflicts` 全空），不能是「命令没报错」。
- 环境版本不满足时明确提示缺什么，**不静默替换用户环境**。
- 安装返回非零不能宣称成功；CLI 成功而某组件失败要分别记录。
- **平台就绪 ≠ 业务验收**：工具装好、仓库克隆好，不代表需求做完。

这条和 `wskill` 的「安装必须验证」（`notes/lessons/L0008`）是同一件事，只是从单个工具放大到整个工作区。

## 3. 知识必须绑定源码基线

```markdown
| 仓库 | 分支 | commit | 日期 | 状态 |
|---|---|---|---|---|
| app-server | main | `a1b2c3d` | 2026-11-30 | source-reviewed |
```

- 每次开发前 fetch，记录最新 commit；有差异时以源码为准，先更新知识再用。
- 只登记、没读源码的，状态写 `registered`，不写 `source-reviewed`。
- 冲突处理：代码 > 文档；两路检索（工具召回 + 自己 grep）不一致时分别记录，不静默选一个。

## 4. 能力地图：把「有什么」写成机器可读的清单

```text
groups[]        分组
features[]      前置、操作、预期、涉及平台、开关 id、状态
repositories{}  每个仓库：分支 + 固定 commit + 标签
controls[]      开关名，用于核对代码里是否真的读了它
```

状态词表固定：`source-reviewed` / `registered` / `blocked` / `out-of-scope`。

三个检查点：

- **开关 id 必须能在代码里搜到**；搜不到就是文档过期。
- **能力覆盖 ≠ 部署覆盖**：登记了源码与知识，不等于这个环境能部署。
- **结构分区与证据分离**：哪些是入口、哪些是子状态、哪些只是引用，用字段区分，不靠正文暗示。

## 5. 外部平台是权威源

工作区只保存**入口、稳定结论、任务证据**，不复制外部平台的动态正文（文档正文、看板数字、提交记录）。动态信息每次实时取；取不到就写「取不到」，不猜。

## 6. 检索要诚实

检索类功能（企业知识搜索、RAG、代码索引）最容易犯的错，是把三种情况合并成「没有结果」：

| 情况 | 正确表达 | 错误表达 |
|---|---|---|
| 正常空结果 | 「没有检索到」，可继续查其他来源 | 「不存在」 |
| 鉴权 / 限流 / 超时 | 「检索本次不可用」 | 「没有资料」 |
| 部分结果（截断） | 「可能不完整」 | 当成完整结论 |

对应规则 `retrieval-honesty`。这条对内部知识库和公开搜索都成立。

## 和本仓其它部分的关系

| 主题 | 落在哪 |
|---|---|
| 包、选择、投影、软链 | `docs/harness-model.md` |
| 按任务选规则、门禁、证据 | `docs/methodology.md`、`docs/sdk.md` |
| 运行时契约与可回放 | `docs/agent-runtime.md`、`docs/runtime-sdk.md` |
| 工作区接入 Skill | `packages/harness-dev/skills/workspace-onboarding` |
| 检索诚实规则 | `packages/llm-agent/rules/retrieval-honesty.md` |
