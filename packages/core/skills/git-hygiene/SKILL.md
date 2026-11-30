---
name: git-hygiene
description: Git 现场卫生：开分支、用 worktree、commit、push、提 MR/PR、同步主线，或遇到冲突、锁、detached HEAD 时使用。保证不丢失、不覆盖任何人的工作，提交内容可审查、可回退、不泄密。
defaultVisibility: visible
metadata:
  activity: [submit, setup]
  platform: [any]
  stack: [any]
  concern: [any]
  env: [local]
  purpose: [general]
---

# git-hygiene：Git 操作的安全边界与默认做法

## 底线（任何时候都不做）

- 不自动 `stash`、`reset --hard`、`clean -fd`、`rebase`、`push --force`，也不 `checkout --` 丢弃改动
- 不删 `.git/*.lock` 锁文件；先分清是活跃进程、权限问题还是陈旧锁，报告给用户
- 不提交：凭证、token、`.env`、本机绝对路径、个人隐私数据、未公开的业务数据
- 不在没有授权时 push 到别人的分支、合并 MR、删远端分支

## 何时自己做，何时问

- 能用只读命令确认的事实（分支、远端、ahead/behind、文件归属）**自己确认**，不问用户
- 目标、权限、唯一安全动作都明确时**直接做**
- 只有在「任务归属不明 / 缺授权 / 多个合法做法会产生**不同的 Git 历史或远端结果**」时，在写操作前**问一次**
- 冲突解决、rebase、force、删除，必须用户明确决定

## 三个生命周期不变量

1. **开工**：先取远端基线，`git fetch origin <base>`，从 `origin/<base>` 拉分支；记 `BASE_REF`
2. **进行中**：确认当前 checkout 和 WIP 属于本任务后，远端后来的变化不影响本地继续编辑、验证、commit
3. **集成前**：push 或合入前重新 fetch 目标分支；只有唯一安全的动作才直接做

## 默认做法

**确认仓库**：`git rev-parse --show-toplevel`、`git remote -v`、`git status -sb`。detached HEAD、分支对不上、有来路不明的改动时，先问。

**分支名**：`<你的名字>/<type>/<slug>`，type 取 `feat | fix | refactor | chore | docs | test | perf`；同一件事在多个仓库用同一个 slug。仓库有自己的规则就按仓库的来。

**worktree**（并行做第二件事时用）：
```bash
git worktree add ../<repo>-<slug> -b <branch> origin/<base>
```
- worktree 只隔离工作目录、HEAD 和 index；refs、objects、config、hooks 是共享的
- 并行的 worktree 必须用不同分支；同一 ref 的更新要串行
- 只在改动已经进入远端目标分支后清理：`git worktree remove <path>`（不用 rm -rf，不加 --force）

**commit**：
- 一个 commit 一个可独立理解、审查和回退的逻辑单元；无关的重构、格式化单独提交
- 只 `git add <明确路径>`，不用 `git add -A` / `git add .`（除非确认工作区全是本任务的改动）
- 标题：`<type>(<scope>): <摘要>`，正文写原因、约束和没验证的边界；破坏性变更加 `BREAKING CHANGE:`
- 提交前：`git diff --cached --stat` 看范围，`wskill scan --staged` 扫敏感信息

**push 与 MR**：
- 首次推送用 `git push -u origin <branch>`
- MR 描述沿用 dev-loop 的四段：改了什么 / 怎么验证 / 没验证的 / 风险
- 不用 Draft 糊弄；没准备好就先不提

**同步主线**：先 `git fetch`，看 `git rev-list --left-right --count HEAD...origin/<base>`；需要合入主线时优先 `merge`（不改写已推送的历史），要 rebase 先问。

## 不做冗余回验

命令明确报告成功（退出码 0 + 清楚的输出）就不再追加 `git status`、`git log`、`fetch` 去确认同一件事。只在报错、冲突、拒绝、输出截断时做最小的只读诊断。

## 更多

- 浅克隆、大仓、子模块：`references/large-repos.md`
