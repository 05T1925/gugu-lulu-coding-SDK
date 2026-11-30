---
name: workspace-onboarding
description: 要给 Agent 接入一个多仓工作区（clone 多个仓库、装 Skill、跑 doctor），或设计工作区自检与就绪判定时使用：单一规则源 + 软链多宿主、ready/partial/blocked 三级结果、固定源码基线、能力地图、外部平台是权威源、不覆盖个人文件。
defaultVisibility: visible
metadata:
  activity: [setup, lookup, document]
  platform: [any]
  stack: [any]
  concern: [code-quality, stability]
  env: [local]
  purpose: [flow]
---

# workspace-onboarding：接入一个工作区，并说清「到底就绪没有」

## 形态

一个多仓工作区通常长这样：

```text
workspace/
├─ README.md            # 规则唯一源（AGENTS.md / CLAUDE.md 是指向它的软链）
├─ repo-register.json   # 仓库清单：名字、路径、业务域、用途
├─ docs/                # 知识层 + 活动层 + 资产索引
├─ skills/              # Skill 唯一实现目录
├─ agents/              # 子 Agent 定义
├─ repos/               # 业务源码（submodule 或并列 clone）
├─ setup.sh             # 幂等接入
└─ workspace doctor     # 自检
```

## 三条硬约定

1. **单一规则源**：`README.md` 写规则，`AGENTS.md`、`CLAUDE.md`、`.claude/`、`.codex/`、`.agents/` 只放软链，不放副本。副本一定会漂移。
2. **Skill 只有一个实现目录**：`skills/<名>/` 是真的，`.agents/skills/<名>` 是指向 `../../skills/<名>` 的相对软链；禁止写转发版 `SKILL.md`。
3. **不覆盖个人文件**：接入脚本只新增，遇到已存在的个人配置、软链冲突、被 Git 跟踪的文件就跳过并报告，不强行覆盖。

## 自检：三级结果

```text
ready    核心仓库、必要 Skill 都在，origin 无冲突
partial  能用，但列出缺项（missingCore / missingSkills / originConflicts）
blocked  有冲突，先解决再继续（不要清理业务目录来"修复"）
```

- **ready 要有显式条件**：例如「missingCore、missingSkills、originConflicts 全为空」；不写「没报错就是 ready」。
- 环境缺项单独说：Node / Python 版本不满足时明确提示缺什么，**不静默替换用户环境**。
- 安装返回非零不能宣称成功；部分成功（CLI 成功、某组件失败）分别记录。
- **平台就绪 ≠ 业务验收**：工具装好、仓库克隆好，不代表需求完成；业务验收单独走。

## 源码基线

知识页与能力地图记录它依据的版本：

```markdown
| 仓库 | 分支 | commit | 日期 | 状态 |
|---|---|---|---|---|
| app-server | main | `a1b2c3d` | 2026-11-30 | source-reviewed |
```

- 每次开发前 fetch，并记录最新 commit；有差异时以源码为准，先更新知识再用。
- 只有登记信息、没读源码的，状态写 `registered`，不写 `source-reviewed`。

## 能力地图

把「这个系统有哪些能力」写成机器可读清单，而不是散文：

```text
groups[]        分组（入口 / 输入 / 对话 / 历史 / 专项能力 …）
features[]      每个能力：前置、操作、预期、涉及平台、开关 id、当前状态
repositories{}  每个仓库：分支 + 固定 commit + 标签
controls[]      开关名（跨端统一命名），用于核对代码里是否真的读了这个开关
```

- 状态词表固定：`source-reviewed` / `registered` / `blocked` / `out-of-scope`。
- **能力覆盖 ≠ 部署覆盖**：登记了源码和知识，不等于这个环境能部署；部署能力单独核实。
- 开关 id 必须能在代码里搜到；搜不到就是文档过期。

## 外部平台是权威源

工作区只保存**入口、稳定结论、任务证据**，不复制外部平台的动态正文（文档正文、看板数字、提交记录）。动态信息每次实时取，取不到就写「取不到」，不猜。

## 验证

- 连续运行两次 setup：第二次不产生变更，不覆盖个人修改。
- 删掉一个核心仓库后跑 doctor：结果是 `partial` 且点名缺哪个，不是 `ready`。
- 把某个功能的源码 commit 改掉后，能力地图的基线表与真实 HEAD 不一致——应当能被脚本发现。
